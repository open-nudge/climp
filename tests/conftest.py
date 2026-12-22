# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Fixtures running the functions of a test module on every backend.

Each test module returns its functions from a module-scoped `functions` fixture,
or overrides `registry` to group them. `registry` and every fixture built on it
are module-scoped too, so each module gets its own CLIs and server. `runner`
runs a function by its command on each CLI with each `progress` handler, and
once on FastMCP. `context` creates the context of the same backend, to call the
function directly for the expected value.
"""

from __future__ import annotations

import argparse
import asyncio
import dataclasses
import functools
import itertools
import sys
import typing

import fastmcp
import fastmcp.client.elicitation
import typer

import hypothesis
import pytest

import climp
import climp._backend.fastmcp.result

if typing.TYPE_CHECKING:
    from collections.abc import Callable

    import mcp_types

# enq: fixtures are named after their backend, conftest.py is one module
# noqa-file: PYNUDGER43

# enq: the first FastMCP call of a run exceeds hypothesis's deadline
hypothesis.settings.register_profile("climp", deadline=None)
hypothesis.settings.load_profile("climp")

type Function = Callable[..., typing.Any]
"""Registered function."""

type Answer = climp.elicitation.Result[typing.Any]
"""Answer of the user to a request."""

type Returned = climp.Result[typing.Any]
"""Result of a registered function."""


@dataclasses.dataclass
class Capture(climp.cli.output.Handler):
    """Keep the results instead of rendering them.

    Attributes:
        results:
            Results no runner has taken yet.
    """

    results: list[Returned] = dataclasses.field(default_factory=list)

    @typing.override
    def __call__(self, result: Returned) -> None:
        """Keep the result.

        Args:
            result:
                Result of the command.
        """
        self.results.append(result)


@dataclasses.dataclass
class Elicitation(climp.cli.elicitation.Handler):
    """Answer each request by its key, as the user would.

    Attributes:
        answers:
            Answers of the running command by request key.
    """

    answers: dict[str, Answer] = dataclasses.field(default_factory=dict)

    @typing.override
    def form[Data](self, request: climp.elicitation.Form[Data]) -> climp.elicitation.Result[Data]:
        """Answer a form.

        Args:
            request:
                Form asking for a value.

        Returns:
            The answer under its key.
        """
        return self.answers[request.key]

    @typing.override
    def url(self, request: climp.elicitation.URL) -> climp.elicitation.Result[None]:
        """Answer a page to open.

        Args:
            request:
                Page the user should open.

        Returns:
            The answer under its key.
        """
        return self.answers[request.key]

    @typing.override
    def capabilities(self) -> climp.Capabilities:
        """Answer forms and URLs without a terminal.

        Returns:
            Both kinds of requests.
        """
        return climp.Capabilities(form=True, url=True)


# enq: only the Windows job runs it, each job has its own coverage gate
if sys.platform == "win32":  # pragma: no cover

    @pytest.hookimpl(tryfirst=True)
    def pytest_configure(config: pytest.Config) -> None:
        """Let `asyncio` start event loops while `pytest-socket` blocks sockets.

        Every event loop connects a pair of sockets. On Windows they are TCP
        sockets on localhost, which `--allow-unix-socket` does not cover.

        Note:
            Allowing a host also allows DNS and creating sockets. Linux and
            macOS run the same tests with all of it blocked.

        Args:
            config:
                Options of the run, read by `pytest-socket` after this hook.
        """
        # Open issue as of pytest-socket 0.8.1, remove this hook once fixed:
        # https://github.com/miketheman/pytest-socket/issues/568
        # This option measured on Windows:
        # https://github.com/miketheman/pytest-socket/pull/569
        # The event loop creating the pair, and the pair made of TCP sockets:
        # https://github.com/python/cpython/blob/v3.15.0/Lib/asyncio/proactor_events.py#L790
        # https://github.com/python/cpython/blob/v3.15.0/Lib/socket.py#L613
        config.option.allow_hosts = "127.0.0.1"


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    """Run each test that takes a runner on a matrix of backends.

    The CLIs run with each built-in progress handler, FastMCP once without one.
    A module with its own `backend` fixture picks the backends itself.

    Args:
        metafunc:
            Test to parametrize.
    """
    # enq: the built-in handlers are the subclasses, see open-nudge/pynudger#70
    handlers = climp.cli.progress.Handler.__subclasses__()  # noqa: PYNUDGER29
    commands = itertools.product((climp.Backend.ARGPARSE, climp.Backend.TYPER), handlers)
    # enq: a module defining its own backend fixture picks the backends itself
    if "runner" in metafunc.fixturenames and not hasattr(metafunc.module, "backend"):  # noqa: PYNUDGER28
        cases = (*commands, (climp.Backend.FASTMCP, None))
        metafunc.parametrize(("backend", "progress"), cases, scope="module")


@pytest.fixture(scope="module")
def registry(functions: tuple[Function, ...]) -> climp.Registry:
    """Registry of the functions the test module defines.

    Args:
        functions:
            Functions of the test module.

    Returns:
        The registry.
    """
    registry = climp.Registry()
    for function in functions:
        registry.function(function)
    return registry


@pytest.fixture(scope="module")
def capture() -> Capture:
    """Output handler of the CLIs, keeping the results.

    Returns:
        The handler.
    """
    return Capture()


@pytest.fixture(scope="module")
def elicitation() -> Elicitation:
    """Elicitation handler of the CLIs, answering from its `answers`.

    Returns:
        The handler.
    """
    return Elicitation()


@pytest.fixture(scope="module")
def exception() -> climp.cli.exception.Handler:
    """Exception handler of the CLIs.

    Returns:
        `Raise`, so the exception of a command reaches the test.
    """
    return climp.cli.exception.Raise()


@pytest.fixture(scope="module")
def rounds() -> int | None:
    """Rounds of input a command answers.

    Returns:
        `None`, no limit.
    """
    return None


@pytest.fixture(scope="module")
# enq: pytest passes every handler of the CLI as a parameter
def typer_app(  # noqa: PLR0913, PLR0917
    registry: climp.Registry,
    capture: Capture,
    elicitation: Elicitation,
    exception: climp.cli.exception.Handler,
    progress: type[climp.cli.progress.Handler] | None,
    rounds: int | None,
) -> typer.Typer:
    """Typer app of the registry, every function a command.

    Args:
        registry:
            Registry of the test module.
        capture:
            Output keeping the results.
        elicitation:
            Elicitation handler answering from its `answers`.
        exception:
            Exception handler of the commands.
        progress:
            Class of the progress handler, `None` for the backend's default.
        rounds:
            Rounds of input a command answers.

    Returns:
        The app. Its commands are always called by name.
    """
    # Without a callback Typer runs a lone command without its name
    app = typer.Typer(callback=lambda: None)
    handler = None if progress is None else progress()
    return registry.typer(
        app, output=capture, exception=exception, progress=handler, elicitation=elicitation, rounds=rounds
    )


@pytest.fixture(scope="module")
# enq: pytest passes every handler of the CLI as a parameter
def argparse_parser(  # noqa: PLR0913, PLR0917
    registry: climp.Registry,
    capture: Capture,
    elicitation: Elicitation,
    exception: climp.cli.exception.Handler,
    progress: type[climp.cli.progress.Handler] | None,
    rounds: int | None,
) -> argparse.ArgumentParser:
    """Parser of the registry, every function a subcommand.

    Args:
        registry:
            Registry of the test module.
        capture:
            Output keeping the results.
        elicitation:
            Elicitation handler answering from its `answers`.
        exception:
            Exception handler of the commands.
        progress:
            Class of the progress handler, `None` for the backend's default.
        rounds:
            Rounds of input a command answers.

    Returns:
        The parser.
    """
    parser = argparse.ArgumentParser()
    handler = None if progress is None else progress()
    return registry.argparse(
        parser, output=capture, exception=exception, progress=handler, elicitation=elicitation, rounds=rounds
    )


@pytest.fixture(scope="module")
def fastmcp_server(registry: climp.Registry) -> fastmcp.FastMCP:
    """Server of the registry, every function a tool.

    Args:
        registry:
            Registry of the test module.

    Returns:
        The server.
    """
    return registry.fastmcp(fastmcp.FastMCP())


@pytest.fixture(scope="module")
# enq: pytest passes the fixtures a runner needs as parameters
def runner(  # noqa: PLR0913, PLR0917
    backend: climp.Backend,
    argparse_parser: argparse.ArgumentParser,
    typer_app: typer.Typer,
    fastmcp_server: fastmcp.FastMCP,
    capture: Capture,
    elicitation: Elicitation,
) -> Callable[..., Returned]:
    """Runner of the backend, called with a function, its command and answers.

    Args:
        backend:
            Backend running the functions.
        argparse_parser:
            Parser of the registry.
        typer_app:
            Typer app of the registry.
        fastmcp_server:
            Server of the registry.
        capture:
            Output of the CLI backends.
        elicitation:
            Elicitation handler of the CLI backends.

    Returns:
        The runner, returning the function's result as `climp.Result`.
    """
    runners = {
        climp.Backend.ARGPARSE: functools.partial(_argparse, argparse_parser, capture, elicitation),
        climp.Backend.TYPER: functools.partial(_typer, typer_app, capture, elicitation),
        climp.Backend.FASTMCP: functools.partial(_fastmcp, fastmcp_server),
    }

    def inner(function: Function, *command: str, **answers: Answer) -> Returned:
        """Run a function by its command, answering its requests.

        Args:
            function:
                Registered function.
            *command:
                Names of the function's groups and its own, the function's name
                when empty. FastMCP joins them with `-` into the tool's name.
            **answers:
                Answers by request key.

        Returns:
            The function's result as `climp.Result`.
        """
        # enq: commands are named after functions, see open-nudge/pynudger#70
        return runners[backend](command or (function.__name__,), **answers)  # noqa: PYNUDGER29

    return inner


@pytest.fixture(scope="module")
def context(backend: climp.Backend, elicitation: Elicitation) -> Callable[..., climp.Context]:
    """Context the backend gives a function, for calling it directly.

    Args:
        backend:
            Backend running the functions.
        elicitation:
            Elicitation handler of the CLIs. The MCP client has the same
            capabilities.

    Returns:
        Function creating the context from a value and the answers.
    """

    def inner(value: str | None = None, **answers: Answer) -> climp.Context:
        """Create the context of a round.

        Args:
            value:
                Value of the last returned `Required`.
            **answers:
                Answers of the earlier rounds by request key.

        Returns:
            The context.
        """
        return climp.Context(backend, elicitation.capabilities(), state=climp.State(answers, value))

    return inner


def _argparse(
    parser: argparse.ArgumentParser,
    capture: Capture,
    elicitation: Elicitation,
    command: tuple[str, ...],
    **answers: Answer,
) -> Returned:
    """Run a command of the argparse parser.

    Args:
        parser:
            Parser of the registry.
        capture:
            Output keeping the results.
        elicitation:
            Elicitation handler answering the requests.
        command:
            Names of the function's groups and its own.
        **answers:
            Answers by request key.

    Returns:
        The captured result.
    """
    elicitation.answers = answers
    namespace = parser.parse_args(command)
    namespace.func(namespace)
    return capture.results.pop()


def _typer(
    app: typer.Typer,
    capture: Capture,
    elicitation: Elicitation,
    command: tuple[str, ...],
    **answers: Answer,
) -> Returned:
    """Run a command of the Typer app.

    Args:
        app:
            Typer app of the registry.
        capture:
            Output keeping the results.
        elicitation:
            Elicitation handler answering the requests.
        command:
            Names of the function's groups and its own.
        **answers:
            Answers by request key.

    Returns:
        The captured result.

    Raises:
        SystemExit:
            With the exit code of a failed command, as argparse does.
    """
    elicitation.answers = answers
    if code := app(command, standalone_mode=False):
        raise SystemExit(code)
    return capture.results.pop()


def _fastmcp(server: fastmcp.FastMCP, command: tuple[str, ...], **answers: Answer) -> Returned:
    """Call the tool of a command with a new in-memory client.

    Args:
        server:
            Server of the registry.
        command:
            Names of the function's groups and its own, joined by `-` into the
            tool's name.
        **answers:
            Answers by request key, given by the client.

    Returns:
        The tool's result, read back as `climp.Result`.
    """

    async def elicit(
        _message: str,
        _response_type: type | None,
        _params: mcp_types.ElicitRequestParams,
        context: typing.Any,
    ) -> fastmcp.client.elicitation.ElicitResult[typing.Any]:
        """Answer an elicitation as the user would.

        Args:
            _message:
                Message of the request.
            _response_type:
                Type of the answer.
            _params:
                Parameters of the request.
            context:
                Context of the request, with the request's key as its id.

        Returns:
            The answer under the request's key.
        """
        answer = answers[context.request_id]
        return fastmcp.client.elicitation.ElicitResult(action=answer.action, content=answer.data)

    async def call() -> Returned:
        """Call the tool once and answer every round.

        Returns:
            The tool's result, read back as `climp.Result`.
        """
        async with fastmcp.Client(server, elicitation_handler=elicit) as client:
            called = await client.call_tool("-".join(command))
        # enq: the FastMCP backend has the conversion back to climp's result
        return climp._backend.fastmcp.result.to_climp(called)  # noqa: SLF001

    return asyncio.run(call())

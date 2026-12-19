# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Handlers asking the user for input on the CLI.

When a function returns [`climp.elicitation.Required`][], the command passes
each request to its handler, then calls the function again with the answers. Set
the handler with `elicitation` of [`climp.Registry.typer`][] or
[`climp.Registry.argparse`][]. The default ([`climp.cli.elicitation.default`][])
is Typer's prompts with Typer, `Terminal` with argparse:

Example:
```python
import dataclasses

import typer

import climp


@dataclasses.dataclass
class Guest:
    name: str


class Guests(climp.cli.elicitation.Typer):
    '''Ask for each field of a dataclass, which `typer.prompt` cannot.'''

    def form(self, request: climp.elicitation.Form) -> climp.elicitation.Result:
        if not dataclasses.is_dataclass(request.response_type):
            return super().form(request)
        fields = dataclasses.fields(request.response_type)
        values = {field.name: typer.prompt(field.name) for field in fields}
        guest = request.response_type(**values)
        return climp.elicitation.Result(action="accept", data=guest)


registry = climp.Registry()
app = registry.typer(typer.Typer(), elicitation=Guests())
```

Tip:
    Subclass [`climp.cli.elicitation.Handler`][] (or a built-in) and define
    `form` and `url` to ask differently. Define `capabilities` too when the user
    can answer without a terminal.
"""

from __future__ import annotations

import abc
import sys
import typing
import webbrowser

import climp
import climp.available
import climp.elicitation
import climp.exception

if climp.available.TYPER:
    import typer


class Handler(abc.ABC):
    """Base class of elicitation handlers."""

    def __call__[Data](
        self, request: climp.elicitation.Input[Data]
    ) -> climp.elicitation.Result[Data] | climp.elicitation.Result[None]:
        """Pass the request to the method of its kind, `form` or `url`.

        Args:
            request:
                Request returned by the function.

        Returns:
            The answer of the user.

        Raises:
            climp.exception.UnsupportedRequestError:
                If only an MCP client can answer the request
                ([`climp.elicitation.FastMCP`][]).
        """
        if isinstance(request, climp.elicitation.URL):
            return self.url(request)
        if isinstance(request, climp.elicitation.Form):
            return self.form(request)
        raise climp.exception.UnsupportedRequestError(request.key)

    @abc.abstractmethod
    def form[Data](self, request: climp.elicitation.Form[Data]) -> climp.elicitation.Result[Data]:
        """Ask for a value.

        Args:
            request:
                Form asking for the value.

        Returns:
            The answer of the user.
        """
        raise NotImplementedError

    @abc.abstractmethod
    def url(self, request: climp.elicitation.URL) -> climp.elicitation.Result[None]:
        """Send the user to a page.

        Args:
            request:
                Page the user should open.

        Returns:
            The answer of the user, without data.
        """
        raise NotImplementedError

    def capabilities(self) -> climp.Capabilities:
        """Read the kinds of requests the user can answer.

        The function reads them as `capabilities` of [`climp.Context`][], as on
        MCP, where the client declares them.

        Returns:
            Both kinds when stdin is a terminal, otherwise none.
        """
        interactive = sys.stdin.isatty()
        return climp.Capabilities(form=interactive, url=interactive)


class Terminal(Handler):
    """Ask on stderr with the standard library, the default with argparse.

    The type converts the answer (`int("3")`, an `Enum` by its value) and raises
    if it cannot. `bool` takes `y`/`yes` or `n`/`no`, anything else declines.
    Ctrl-D (end of input) declines, Ctrl-C cancels.
    """

    @typing.override
    def form[Data](self, request: climp.elicitation.Form[Data]) -> climp.elicitation.Result[Data]:
        """Ask for the value and convert it to its type.

        Args:
            request:
                Form asking for the value.

        Returns:
            The converted answer, declined on Ctrl-D, canceled on Ctrl-C.
        """
        suffix = " [y/n]" if request.response_type is bool else ""
        answer = _ask(f"{request.message}{suffix}: ")
        if not isinstance(answer, str):
            # enq: tests type a line, never Ctrl-D or Ctrl-C
            return answer  # pragma: no cover
        return _convert(answer, request.response_type)

    @typing.override
    def url(self, request: climp.elicitation.URL) -> climp.elicitation.Result[None]:
        """Print the URL, open it and ask whether the user is done.

        Args:
            request:
                Page the user should open.

        Returns:
            Accepted when done (the default), declined when not or on Ctrl-D,
            canceled on Ctrl-C.
        """
        sys.stderr.write(f"{request.message}: {request.url}\n")
        webbrowser.open(request.url)
        output = _ask("Done? [Y/n]: ")
        if not isinstance(output, str):
            # enq: tests type a line, never Ctrl-D or Ctrl-C
            return output  # pragma: no cover
        done = output.strip().lower() in {"", "y", "yes"}
        return climp.elicitation.Result(action="accept" if done else "decline")


def default(backend: climp.Backend) -> Handler:
    """Pick the default handler of a backend.

    Args:
        backend:
            CLI backend running the command.

    Returns:
        `Typer()` with Typer, otherwise `Terminal()`.
    """
    return Typer() if backend is climp.Backend.TYPER else Terminal()


if climp.available.TYPER:

    class Typer(Handler):
        """Ask with Typer's prompts on stderr, the default with Typer.

        Ctrl-D (end of input) and Ctrl-C cancel the request.

        Info:
            Defined only when Typer is installed
            ([`climp.available.TYPER`][]).
        """

        @typing.override
        def form[Data](self, request: climp.elicitation.Form[Data]) -> climp.elicitation.Result[Data]:
            """Ask with `typer.prompt`, or `typer.confirm` for `bool`.

            Args:
                request:
                    Form asking for the value.

            Returns:
                The converted answer, canceled on Ctrl-D or Ctrl-C.
            """
            try:
                if request.response_type is bool:
                    confirmed = typer.confirm(request.message, err=True)
                    # enq: response_type is bool, so the answer is Data
                    return climp.elicitation.Result(action="accept", data=confirmed)  # pyrefly: ignore[bad-return]
                data = typer.prompt(request.message, type=request.response_type, err=True)
                return climp.elicitation.Result(action="accept", data=data)
            # enq: tests answer the prompt, never cancel it
            except typer.Abort:  # pragma: no cover
                return climp.elicitation.Result(action="cancel")

        @typing.override
        def url(self, request: climp.elicitation.URL) -> climp.elicitation.Result[None]:
            """Print the URL, open it and ask whether the user is done.

            Args:
                request:
                    Page the user should open.

            Returns:
                Accepted when done (the default), declined when not, canceled on
                Ctrl-D or Ctrl-C.
            """
            typer.echo(f"{request.message}: {request.url}", err=True)
            typer.launch(request.url)
            try:
                done = typer.confirm("Done?", default=True, err=True)
            # enq: tests answer the prompt, never cancel it
            except typer.Abort:  # pragma: no cover
                return climp.elicitation.Result(action="cancel")
            return climp.elicitation.Result(action="accept" if done else "decline")


def _ask(question: str) -> str | climp.elicitation.Result[typing.Any]:
    """Write a question to stderr and read a line of stdin.

    Args:
        question:
            Text of the question.

    Returns:
        The line, or a result without data: declined on Ctrl-D, canceled on
        Ctrl-C.
    """
    sys.stderr.write(question)
    sys.stderr.flush()
    try:
        return input()
    # enq: tests type a line, never Ctrl-D
    except EOFError:  # pragma: no cover
        return climp.elicitation.Result(action="decline")
    # enq: tests type a line, never Ctrl-C
    except KeyboardInterrupt:  # pragma: no cover
        return climp.elicitation.Result(action="cancel")


def _convert[Data](text: str, response_type: type[Data]) -> climp.elicitation.Result[Data]:
    """Convert an answer to the type the request asks for.

    Args:
        text:
            The answer.
        response_type:
            Type of the answer, called with the text. `bool` reads yes or no.

    Returns:
        The converted answer, declined when a `bool` answer is not `y`, `yes`,
        `n` or `no`.
    """
    if response_type is not bool:
        # enq: the type converts the text, as in typer.prompt
        return climp.elicitation.Result(action="accept", data=response_type(text))  # pyrefly: ignore[bad-argument-count]
    answer = text.strip().lower()
    if answer not in {"y", "yes", "n", "no"}:
        # enq: tests answer a bool with y or n
        return climp.elicitation.Result(action="decline")  # pragma: no cover
    # enq: response_type is bool, so the answer is Data
    return climp.elicitation.Result(action="accept", data=answer in {"y", "yes"})  # pyrefly: ignore[bad-return]

# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Context of a call, injected into registered functions.

climp passes it to the parameter annotated with [`climp.Context`][], on every
backend.

Example:
```python
import climp

registry = climp.Registry()


@registry.function
async def book(
    ctx: climp.Context,
) -> climp.Result[None] | climp.elicitation.Required:
    '''Book a hotel.'''
    confirm = climp.elicitation.Form(
        key="book",
        message="Book?",
        response_type=bool,
    )
    if ctx.state.response(confirm) is None:
        return climp.elicitation.Required(confirm, value="Paris")
    await ctx.report_progress(progress=1, total=1, message="Booked")
    return climp.Result(content=f"Booked {ctx.state.value}")
```

Warning:
    The function __runs once per round__, until it stops returning
    [`climp.elicitation.Required`][].

Tip:
    `ctx.fastmcp`, `ctx.typer` and `ctx.argparse` hold the backends' own
    contexts. Only the one of the running backend is set. To tell the backends
    apart, compare `ctx.mode` (for example with `climp.Mode.MCP`) or
    `ctx.backend` (for example with `climp.Backend.TYPER`).
"""

from __future__ import annotations

import dataclasses
import enum
import typing

if typing.TYPE_CHECKING:
    import argparse

    import fastmcp
    import typer

    import climp.cli.progress
    import climp.elicitation

type Response = climp.elicitation.Result[typing.Any]
"""Answer of the user to a request."""

type Responses = dict[str, Response]
"""Answers of the earlier rounds by request key."""


class Mode(enum.StrEnum):
    """Kind of backend running the function. Compare it with `is`."""

    CLI = "cli"
    """Called as a command, with Typer or argparse."""

    MCP = "mcp"
    """Called as an MCP tool, with FastMCP."""


class Backend(enum.StrEnum):
    """Backend running the function. Compare it with `is`."""

    TYPER = "typer"
    """Called as a Typer command ([`climp.Registry.typer`][])."""

    ARGPARSE = "argparse"
    """Called as an argparse subcommand ([`climp.Registry.argparse`][])."""

    FASTMCP = "fastmcp"
    """Called as a FastMCP tool ([`climp.Registry.fastmcp`][])."""


class State:
    """Answers and the function's own value, kept between rounds.

    On the CLI the command keeps them. On MCP the client sends them back as the
    request state (MCP's `InputResponseRequestParams`).

    Example:
    ```python
    import climp

    name = climp.elicitation.Form(key="name", message="What is your name?")
    answer = climp.elicitation.Result(action="accept", data="Ada")
    state = climp.State({"name": answer}, value="asked")
    print(state.response(name).data)  # prints Ada
    ```

    Attributes:
        value:
            `value` of the last returned [`climp.elicitation.Required`][],
            `None` in the first round. On MCP it travels through the client:
            __keep it small, never put secrets in it__.
    """

    def __init__(self, responses: Responses | None = None, value: str | None = None) -> None:
        """Store the answers and the value.

        Args:
            responses:
                Answers of the earlier rounds by request key, `None` before
                the first answer.
            value:
                `value` of the last returned `Required`, `None` in the
                first round.
        """
        self._responses = responses
        self.value = value

    def response[Data](self, request: climp.elicitation.Input[Data]) -> climp.elicitation.Result[Data] | None:
        """Read the answer to a request.

        Args:
            request:
                Request returned in an earlier round.

        Returns:
            The answer, or `None` until the user gives it.
        """
        return None if self._responses is None else self._responses.get(request.key)


@dataclasses.dataclass
class Context:
    """Context of a call, the same on every backend.

    Note:
        On MCP every round is a new call with a new context. On the CLI the
        command updates the context between rounds.

    Attributes:
        backend:
            Backend running the function.
        capabilities:
            Kinds of requests the user can answer. On the CLI the elicitation
            handler reports them
            ([`climp.cli.elicitation.Handler.capabilities`][]), on MCP the
            client does.
        state:
            Answers and the function's own value, empty in the first round.
        progress:
            Renders the reported progress on the CLI, `None` on MCP.
        fastmcp:
            FastMCP's context on MCP, otherwise `None`.
        typer:
            Typer's context, `None` on other backends and without a
            `climp.Context` parameter.
        argparse:
            The parsed arguments with argparse, otherwise `None`.
    """

    backend: Backend
    capabilities: Capabilities
    state: State = dataclasses.field(default_factory=State)
    progress: climp.cli.progress.Handler | None = None
    fastmcp: fastmcp.Context | None = None
    typer: typer.Context | None = None
    argparse: argparse.Namespace | None = None

    @property
    def mode(self) -> Mode:
        """Kind of the backend running the function.

        Returns:
            `Mode.MCP` with FastMCP, otherwise `Mode.CLI`.
        """
        # enq: no test reads the mode, which follows from the backend
        return Mode.MCP if self.backend is Backend.FASTMCP else Mode.CLI  # pragma: no cover

    async def report_progress(
        self, *, progress: float, total: float | None = None, message: str | None = None
    ) -> None:
        """Report the progress of the call (async functions only).

        On MCP the client gets it. On the CLI the `progress` handler of
        [`climp.Registry.typer`][] or [`climp.Registry.argparse`][] renders it.

        Args:
            progress:
                Work done so far.
            total:
                Total work, `None` when unknown.
            message:
                What is being done.
        """
        # The CLI sets progress, MCP sets fastmcp
        if self.progress is not None:
            self.progress(progress, total, message)
        if self.fastmcp is not None:
            await self.fastmcp.report_progress(progress, total, message)


@dataclasses.dataclass(frozen=True)
class Capabilities:
    """Kinds of requests the user can answer.

    Attributes:
        form:
            Whether [`climp.elicitation.Form`][] can be answered.
        url:
            Whether [`climp.elicitation.URL`][] can be answered.
    """

    form: bool
    url: bool

# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Input a registered function asks the user for, round by round.

Return [`climp.elicitation.Required`][] with the requests. climp calls the
function again with the answers, which `ctx.state` reads
([`climp.State.response`][]):

Example:
```python
import climp

registry = climp.Registry()


@registry.function
def greet(ctx: climp.Context) -> str | climp.elicitation.Required:
    '''Greet the user by name.'''
    name = climp.elicitation.Form(key="name", message="What is your name?")
    match ctx.state.response(name):
        case None:
            return climp.elicitation.Required(name)
        case climp.elicitation.Result(action="accept", data=text):
            return f"Hello, {text}!"
        case _:
            return "Hello!"
```

Answers stay readable in later rounds, so a function can ask step by step:

Example:
```python
import climp

registry = climp.Registry()


@registry.function
def trip(ctx: climp.Context) -> str | climp.elicitation.Required:
    '''Plan a trip, asking for the city, then for the nights.'''
    city = climp.elicitation.Form(key="city", message="Which city?")
    nights = climp.elicitation.Form(
        key="nights",
        message="How many nights?",
        response_type=int,
    )
    match ctx.state.response(city), ctx.state.response(nights):
        case None, _:
            return climp.elicitation.Required(city)
        case climp.elicitation.Result(action="accept"), None:
            return climp.elicitation.Required(nights)
        # The third round still reads the city answered in the first one
        case (
            climp.elicitation.Result(action="accept", data=where),
            climp.elicitation.Result(action="accept", data=count),
        ):
            return f"{count} nights in {where}"
        case _:
            return "No trip"
```

Info:
    This is MCP's elicitation: `Required` is its `InputRequiredResult`, `Form`
    and `URL` are its two modes, `Result` is its answer. On MCP the client
    answers and calls the tool again. On the CLI the user answers at the
    terminal ([`climp.cli.elicitation`][]) and the command calls the function
    again.

Tip:
    [`climp.elicitation.FastMCP`][] passes MCP's other input requests through:
    sampling and roots (MCP only).
"""

from __future__ import annotations

import dataclasses
import typing

if typing.TYPE_CHECKING:
    import mcp_types

type Action = typing.Literal["accept", "decline", "cancel"]
"""What the user did with a request, as in MCP's `ElicitResult.action`."""

type Input[Data] = Form[Data] | URL | FastMCP
"""Any request a function can return.

`Data` is the answer type of a form. Answers to other requests carry no data.
"""


class Required:
    """Ask the user for input, then run the function again with the answers.

    Works like MCP's `InputRequiredResult`: each round, the function returns the
    requests it still needs, based on the answers so far.

    Example:
    ```python
    import climp

    registry = climp.Registry()


    @registry.function
    def book(ctx: climp.Context) -> str | climp.elicitation.Required:
        '''Book a room after the user confirms.'''
        confirm = climp.elicitation.Form(
            key="confirm",
            message="Book the room?",
            response_type=bool,
        )
        if (answer := ctx.state.response(confirm)) is None:
            # The next round reads the room as ctx.state.value
            return climp.elicitation.Required(confirm, value="room 12")
        return f"Booked {ctx.state.value}" if answer.data else "Not booked"
    ```

    Tip:
        Read the answers and the value from `ctx.state`
        ([`climp.State`][]).

    Attributes:
        requests:
            Requests the user should answer.
        value:
            Text passed to the next round as `value` of [`climp.State`][].
    """

    def __init__(self, *requests: Input[typing.Any], value: str | None = None) -> None:
        """Store the requests and the value.

        Args:
            *requests:
                Requests the user should answer.
            value:
                Text passed to the next round as `value` of `climp.State`.
        """
        self.requests = requests
        self.value = value


@dataclasses.dataclass(kw_only=True)
class Request:
    """Base class of requests, each an MCP input request.

    Attributes:
        key:
            Key of the request and of its answer (in MCP's `input_requests` and
            `input_responses`). Unique within the tool, the same in every round.
    """

    key: str


@dataclasses.dataclass(kw_only=True)
class Form[Data](Request):
    """Ask for a value.

    Example: `Form(key="nights", message="How many?", response_type=int)`.

    Attributes:
        message:
            Question shown to the user.
        response_type:
            Type of the answer, as in FastMCP's elicitation: a scalar,
            `Literal`, `Enum`, a `list` of them (several choices), dataclass or
            pydantic model. Text by default. `bool` is a confirmation on the
            CLI. [`climp.State.response`][] returns the answer in this type
            (`Result[int]` for `int`).
    """

    message: str
    # enq: the str default of a Data type needs PEP 696 (semgrep fails)
    response_type: type[Data] = str  # pyrefly: ignore[bad-assignment]


@dataclasses.dataclass(kw_only=True)
class URL(Request):
    """Send the user to a page, for example to pay or to sign in.

    Example: `URL(key="pay", message="Pay for the booking", url="https://pay.example")`.

    Attributes:
        message:
            Why the user should open the page.
        url:
            The page.
    """

    message: str
    url: str


@dataclasses.dataclass(kw_only=True)
class FastMCP(Request):
    """Pass an MCP input request through unchanged, for example sampling.

    MCP can ask the client for a completion of its LLM
    (`mcp_types.CreateMessageRequest`) or the roots it shares
    (`mcp_types.ListRootsRequest`). `fastmcp` of [`climp.elicitation.Result`][]
    holds the client's own result.

    Example:
    ```python
    import mcp_types

    import climp

    registry = climp.Registry()


    @registry.function
    def folders(ctx: climp.Context) -> list[str] | climp.elicitation.Required:
        '''List the folders the client shares.'''
        if ctx.mode is climp.Mode.CLI:
            return ["."]
        request = mcp_types.ListRootsRequest()
        roots = climp.elicitation.FastMCP(key="roots", request=request)
        if (answer := ctx.state.response(roots)) is None:
            return climp.elicitation.Required(roots)
        return [f"{root.uri}" for root in answer.fastmcp.roots]
    ```

    Warning:
        __MCP only__: check `ctx.mode` before returning it. On the CLI the
        elicitation handler raises
        [`climp.exception.UnsupportedRequestError`][].

    Attributes:
        request:
            The MCP request, sent to the client unchanged.
    """

    request: mcp_types.InputRequest


@dataclasses.dataclass(frozen=True)
class Result[Data]:
    """Answer of the user to a request, as MCP's `ElicitResult`.

    Example: `Result(action="accept", data=3)`. The examples of
    [`climp.elicitation`][] match on it.

    Attributes:
        action:
            What the user did: `"accept"` (answered), `"decline"` (refused) or
            `"cancel"` (dismissed without choosing). On the CLI, Ctrl-C cancels.
            Ctrl-D declines with [`climp.cli.elicitation.Terminal`][] and
            cancels with Typer's prompts.
        data:
            The answer in the type the request asked for, `None` unless
            accepted. Always `None` for `URL` and `FastMCP`.
        fastmcp:
            The client's own result on MCP (`mcp_types.ElicitResult`,
            `CreateMessageResult` or `ListRootsResult`), `None` on the CLI.
    """

    action: Action
    data: Data | None = None
    fastmcp: mcp_types.InputResponse | None = None

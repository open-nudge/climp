# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Convert results to FastMCP's and read them back."""

from __future__ import annotations

import typing

import fastmcp.tools
import mcp_types

import climp
import climp.elicitation

from climp._backend.fastmcp import elicitation, media

if typing.TYPE_CHECKING:
    from fastmcp.client.client import CallToolResult

    from climp._backend.fastmcp.context import State

# enq: from_climp and to_climp are the two directions of one conversion
# noqa-file: PYNUDGER43

type Returned = fastmcp.tools.ToolResult | mcp_types.InputRequiredResult | typing.Any
"""Value of a wrapper, with climp's values converted."""


def from_climp(value: typing.Any, state: State) -> Returned:
    """Convert a value of the function to FastMCP's.

    The client sends back only the answers of the last round. The request state
    carries the earlier ones and the `value`, as MCP's
    `InputResponseRequestParams`.

    Args:
        value:
            Value returned by the function.
        state:
            State of the call, with the answers to keep for the next round.

    Returns:
        `InputRequiredResult` for `Required`, `ToolResult` for `Result`, others
        unchanged.
    """
    match value:
        case climp.elicitation.Required():
            earlier = mcp_types.InputResponseRequestParams(
                input_responses=state.results, request_state=value.value
            )
            return mcp_types.InputRequiredResult(
                input_requests={request.key: elicitation.from_climp(request) for request in value.requests}
                if value.requests
                else None,
                request_state=earlier.model_dump_json(by_alias=True, exclude_none=True),
            )
        case climp.Result():
            return fastmcp.tools.ToolResult(
                content=_content(value),
                structured_content=value.structured_content,
                meta=value.meta,
                is_error=value.is_error,
            )
        case _:
            return value


def to_climp(called: CallToolResult) -> climp.Result[typing.Any]:
    """Read the result of a tool call back as climp's.

    Args:
        called:
            Result the client got from the tool.

    Returns:
        The result, with each content block read back as text or a medium.
    """
    return climp.Result(
        content=[media.to_climp(block) for block in called.content],
        structured_content=called.structured_content,
        meta=called.meta,
        is_error=called.is_error,
    )


def _content(result: climp.Result[typing.Any]) -> typing.Any:
    """Convert the content of a result for `ToolResult`.

    Args:
        result:
            Result of the function.

    Returns:
        The content with each medium converted. Without content, `None` makes
        FastMCP serialize the structured content. Without either, an empty list.
    """
    if result.content is None:
        return [] if result.structured_content is None else None
    if isinstance(result.content, list | tuple):
        return [media.from_climp(block) for block in result.content]
    # enq: tests return the content as a list, or none
    return media.from_climp(result.content)  # pragma: no cover

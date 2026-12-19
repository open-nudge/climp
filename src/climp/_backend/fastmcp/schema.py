# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Convert return annotations for FastMCP's output schema."""

from __future__ import annotations

import typing

import fastmcp.tools
import mcp_types

import climp
import climp.elicitation

# enq: an output schema is only written, never read back as climp's
# noqa-file: PYNUDGER46


def from_climp(member: typing.Any) -> typing.Any:
    """Convert a returned type for FastMCP's output schema.

    Args:
        member:
            Returned type, a member of the return annotation.

    Returns:
        `InputRequiredResult` for `Required`, `T` for `Result[T]`, `ToolResult`
        for `Result`, others unchanged.
    """
    if member is climp.elicitation.Required:
        return mcp_types.InputRequiredResult
    if member is climp.Result:
        return fastmcp.tools.ToolResult
    return typing.get_args(member)[0] if typing.get_origin(member) is climp.Result else member

# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Register functions as tools of a FastMCP server."""

from __future__ import annotations

import typing

import fastmcp
import fastmcp.tools

from climp import _registry
from climp._backend.fastmcp import function

if typing.TYPE_CHECKING:
    from climp._registry import Group

# enq: register is the backend's one entry point, as in the other backends
# noqa-file: PYNUDGER46


def register(group: Group, server: fastmcp.FastMCP, path: tuple[str, ...] = ()) -> fastmcp.FastMCP:
    """Add each function to `server` as a tool described by the docstring.

    Args:
        group:
            Registered functions and their groups, whose tools are added too.
        server:
            FastMCP server.
        path:
            Names of the groups around `group`, which start its tools' names.

    Returns:
        `server`.
    """
    for f in group.functions:
        own = {"name": "-".join((*path, f.command)), "description": f.description}
        settings = _registry.merge(own, f.fastmcp)
        server.add_tool(fastmcp.tools.FunctionTool.from_function(function.wrap(f), **settings))
    for child in group.groups:
        register(child, server, (*path, child.name))
    return server

# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""FastMCP backend: each registered function becomes a tool.

The only code that knows MCP. `from_climp` converts a value to its FastMCP or
MCP type, `to_climp` reads it back:

- `function` - wrapping a function as a tool
- `context` - the client's capabilities and answers
- `result` - results of the functions
- `media` - media of the content
- `elicitation` - requests of the functions and the client's answers
- `schema` - return annotations for the output schema
"""

from __future__ import annotations

from climp._backend.fastmcp._fastmcp import register

__all__: list[str] = [
    "register",
]

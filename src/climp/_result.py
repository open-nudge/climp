# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Result of a registered function, rendered by each backend."""

from __future__ import annotations

import dataclasses
import typing


@dataclasses.dataclass(frozen=True)
class Result[Structured]:
    """Value of a registered function, rendered by each backend.

    It has the fields of FastMCP's `ToolResult` and converts to it 1:1. On the
    CLI the output handler renders it ([`climp.cli.output`][]) and passes its
    media to the media handler ([`climp.cli.media`][]).

    Example:
    ```python
    import dataclasses

    import climp

    registry = climp.Registry()


    @dataclasses.dataclass
    class Sum:
        value: float


    @registry.function
    def add() -> climp.Result[Sum]:
        '''Add one and two.'''
        return climp.Result(content="1 + 2 = 3", structured_content=Sum(3.0))
    ```

    Info:
        __Only a list or a tuple__ holds several blocks, any other value is one
        block. The CLI prints a line per block. On MCP each item becomes a
        content block, but FastMCP sends a list without media as a single JSON
        text block.

    Attributes:
        content:
            Human-readable content, one value or a list. [`climp.media.Media`][]
            in it becomes a content block on MCP.
        structured_content:
            Machine-readable value, described by the tool's output schema.
        meta:
            Metadata for MCP clients.
        is_error:
            Whether the result reports an error (exit code 1 on the CLI).
    """

    content: typing.Any = None
    structured_content: Structured | None = None
    meta: dict[str, typing.Any] | None = None
    is_error: bool = False

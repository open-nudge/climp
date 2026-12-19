# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Backends attaching the registered functions to their frameworks.

`climp.Registry` calls the one entry point of each, `register`:

- `argparse` - a subcommand per function
- `typer` - a command per function (with Typer installed)
- `fastmcp` - a tool per function (with FastMCP installed)
- `_cli` - running a function as a command, for argparse and Typer
"""

from __future__ import annotations

import climp.available

from climp._backend import argparse

if climp.available.TYPER:
    from climp._backend import typer

if climp.available.FASTMCP:
    from climp._backend import fastmcp

__all__: list[str] = [
    "argparse",
    "fastmcp",
    "typer",
]

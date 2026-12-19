# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Optional libraries installed alongside `climp`.

Install them as extras, for example `pip install "climp[typer,fastmcp,rich]"`.
[`climp.Registry.typer`][], [`climp.Registry.fastmcp`][] and
[`climp.cli.progress.Rich`][] exist only when their library is installed.
[`climp.Registry.argparse`][] needs no extra.
"""

from __future__ import annotations

import importlib.util

TYPER: bool = importlib.util.find_spec("typer") is not None
"""Whether [Typer](https://typer.tiangolo.com) is installed (`climp[typer]`)."""

FASTMCP: bool = importlib.util.find_spec("fastmcp") is not None
"""Whether [FastMCP](https://gofastmcp.com) is installed (`climp[fastmcp]`)."""

RICH: bool = importlib.util.find_spec("rich") is not None
"""Whether [Rich](https://rich.readthedocs.io) is installed.

`climp[rich]` installs it, and so does Typer.
"""

# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Everything that only matters to a command line.

Registered functions never touch it. The CLI backends
([`climp.Registry.typer`][], [`climp.Registry.argparse`][]) take the handlers,
and the markers of [`climp.cli.parameter`][] set how parameters are parsed.

- [`climp.cli.parameter`][] - options and arguments of the commands
- [`climp.cli.output`][] - rendering results
- [`climp.cli.media`][] - handling the media of results, saved by default
- [`climp.cli.exception`][] - handling exceptions
- [`climp.cli.progress`][] - rendering progress
- [`climp.cli.elicitation`][] - asking the user for input

Tip:
    Every module except `parameter` has a `Handler` base to subclass, and
    `default(backend)`, which picks the built-in handler.
"""

from __future__ import annotations

from climp.cli import elicitation, exception, media, output, parameter, progress

__all__: list[str] = [
    "elicitation",
    "exception",
    "media",
    "output",
    "parameter",
    "progress",
]

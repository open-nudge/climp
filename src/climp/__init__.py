# SPDX-FileCopyrightText: © 2025, 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Register functions once, expose them as CLI commands and FastMCP tools.

Write a typed function with a docstring (Google, NumPy or Sphinx style) and
register it with [`climp.Registry.function`][]. Then attach the registry to
Typer ([`climp.Registry.typer`][]), argparse ([`climp.Registry.argparse`][]) or
FastMCP ([`climp.Registry.fastmcp`][]).

Example:
```python
import argparse

import fastmcp
import typer

import climp

registry = climp.Registry()


@registry.function
def greet() -> str:
    '''Greet the user.'''
    return "Hello"


app = registry.typer(typer.Typer())
parser = registry.argparse(argparse.ArgumentParser())
server = registry.fastmcp(fastmcp.FastMCP())
```

Warning:
    __Use only climp types__ inside a registered function. Return
    [`climp.Result`][] for text and structured content. Take a
    [`climp.Context`][] parameter for the state, answers and progress of the
    call.

Tip:
    Most functions need nothing but these:

    - [`climp.Registry`][] - registers functions, attaches them to backends
    - [`climp.Result`][] - text and structured content of a function
    - [`climp.Context`][] - state, answers and progress of a call

    Less common features have their own modules:

    - [`climp.elicitation`][] - input from the user, round by round
    - [`climp.media`][] - images, audio, files and links in the content
    - [`climp.cli`][] - command-line parameter flags, and handlers of results,
        media, exceptions, progress and requests
"""

from __future__ import annotations

from importlib.metadata import version as _version

from climp import available, cli, elicitation, exception, media
from climp._context import Backend, Capabilities, Context, Mode, State
from climp._registry import Registry
from climp._result import Result

__version__ = _version("climp")
"""Current climp version."""

__all__: list[str] = [
    "Backend",
    "Capabilities",
    "Context",
    "Mode",
    "Registry",
    "Result",
    "State",
    "__version__",
    "available",
    "cli",
    "elicitation",
    "exception",
    "media",
]

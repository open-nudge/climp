# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

# enq: examples run as tests need Args, misread by ruff (astral-sh/ruff#15417)
# ruff: disable[D214]
"""Backend-neutral CLI markers of parameters, used in `typing.Annotated`.

Markers name the flags of an option and pass settings to Typer or argparse. The
help always comes from the docstring:

Example:
```python
from typing import Annotated

import climp

registry = climp.Registry()


@registry.function
def scale(
    value: float,
    factor: Annotated[
        float,
        climp.cli.parameter.Option(
            "--factor",
            "-f",
            typer={"envvar": "FACTOR"},
        ),
    ] = 2.0,
) -> float:
    '''Scale a value.

    Args:
        value:
            Value to scale.
        factor:
            Multiplier, also read from `FACTOR` with Typer.
    '''
    return value * factor
```

Warning:
    `help` in the settings raises [`climp.exception.DuplicateHelpError`][]:
    __the docstring entry is the help__. `prompt` raises
    [`climp.exception.UnsupportedPromptError`][]: ask the user with
    [`climp.elicitation`][].

Info:
    Without a marker, a parameter with a default value is an option, any other
    an argument.
"""
# ruff: enable[D214]

from __future__ import annotations

import typing

import climp
import climp.exception

type Settings = dict[str, typing.Any]
"""Keyword arguments passed through to a CLI backend."""


class Parameter:
    """Base class of the markers, with the settings of each CLI backend.

    Attributes:
        typer:
            Keyword arguments of `typer.Option` or `typer.Argument`, or `None`.
        argparse:
            Keyword arguments of `ArgumentParser.add_argument`, or `None`.
    """

    def __init__(self, typer: Settings | None = None, argparse: Settings | None = None) -> None:
        """Store the backend settings.

        Args:
            typer:
                Keyword arguments of `typer.Option` or `typer.Argument`,
                for example `{"envvar": "ALPHA"}`.
            argparse:
                Keyword arguments of `ArgumentParser.add_argument`, for
                example `{"metavar": "ALPHA"}`.

        Raises:
            climp.exception.DuplicateHelpError:
                If the settings of a backend give `help`.
            climp.exception.UnsupportedPromptError:
                If the settings of a backend give `prompt`.
        """
        _check(typer, climp.Backend.TYPER)
        _check(argparse, climp.Backend.ARGPARSE)
        self.typer = typer
        self.argparse = argparse


class Option(Parameter):
    """Mark a parameter as a CLI option, for example `Option("--alpha", "-a")`.

    Attributes:
        flags:
            Flag names. Without any, the backend picks the name.
    """

    def __init__(self, *flags: str, typer: Settings | None = None, argparse: Settings | None = None) -> None:
        """Store the flag names and the backend settings.

        Args:
            *flags:
                Flag names, for example `"--alpha", "-a"`.
            typer:
                Keyword arguments of `typer.Option`.
            argparse:
                Keyword arguments of `ArgumentParser.add_argument`.
        """
        # enq: the base validates the settings, see open-nudge/pynudger#70
        super().__init__(typer, argparse)  # noqa: PYNUDGER29
        self.flags = flags


class Argument(Parameter):
    """Mark a parameter as a positional CLI argument."""


def _check(settings: Settings | None, backend: climp.Backend) -> None:
    """Check that the settings of a backend omit `help` and `prompt`.

    The docstring gives the help, `climp.elicitation` asks the user.

    Args:
        settings:
            Keyword arguments of the backend, or `None`.
        backend:
            Backend taking the settings.

    Raises:
        climp.exception.DuplicateHelpError:
            If the settings give `help`.
        climp.exception.UnsupportedPromptError:
            If the settings give `prompt`.
    """
    if settings is None:
        return
    if "help" in settings:
        raise climp.exception.DuplicateHelpError(settings["help"], backend)
    if "prompt" in settings:
        raise climp.exception.UnsupportedPromptError(backend)

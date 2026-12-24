# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Handlers of exceptions raised by CLI commands.

Set one with `exception` of [`climp.Registry.typer`][] or
[`climp.Registry.argparse`][]. The default is `Print`
([`climp.cli.exception.default`][]). After the handler ran, __the command exits
with code 1__:

Example:
```python
import typer

import climp

registry = climp.Registry()


@registry.function
def divide() -> float:
    '''Divide one by zero.'''
    return 1 / 0


app = registry.typer(typer.Typer(), exception=climp.cli.exception.Message())
```

Note:
    Handlers apply to the CLI only. On MCP, FastMCP itself reports exceptions to
    the client.
"""

from __future__ import annotations

import abc
import sys
import traceback
import typing

if typing.TYPE_CHECKING:
    import climp


class Handler(abc.ABC):
    """Base class of exception handlers.

    Tip:
        Subclass it and define `__call__` to handle exceptions differently.
    """

    @abc.abstractmethod
    def __call__(self, exception: Exception) -> None:
        """Handle the exception of a command.

        Args:
            exception:
                Exception raised by the command.
        """
        raise NotImplementedError


class Print(Handler):
    """Print the traceback to stderr, the default.

    Example:
    ```python
    import climp

    try:
        1 / 0
    except ZeroDivisionError as exception:
        climp.cli.exception.Print()(exception)
    ```

    prints:

    ```text
    Traceback (most recent call last):
      …
    ZeroDivisionError: division by zero
    ```
    """

    @typing.override
    def __call__(self, exception: Exception) -> None:
        """Print the traceback with `traceback.print_exception`.

        Args:
            exception:
                Exception raised by the command.
        """
        traceback.print_exception(exception)


class Message(Handler):
    """Print the message of the error alone, as any command-line tool."""

    @typing.override
    def __call__(self, exception: Exception) -> None:
        """Print the message to stderr.

        Args:
            exception:
                Exception raised by the command.
        """
        sys.stderr.write(f"{exception}\n")


class Raise(Handler):
    """Raise the exception again, out of the command.

    The caller handles it instead, for example a test that expects it. The
    command never exits with code 1.

    Example:
    ```python
    import argparse

    import climp

    registry = climp.Registry()


    @registry.function
    def divide() -> float:
        '''Divide one by zero.'''
        return 1 / 0


    exception = climp.cli.exception.Raise()
    parser = registry.argparse(argparse.ArgumentParser(), exception=exception)
    arguments = parser.parse_args(["divide"])
    try:
        arguments.func(arguments)
    except ZeroDivisionError:
        print("Raised again")
    ```
    """

    @typing.override
    def __call__(self, exception: Exception) -> None:
        """Raise the exception again.

        Args:
            exception:
                Exception raised by the command.

        Raises:
            Exception:
                The exception itself.
        """
        raise exception


def default(_: climp.Backend) -> Handler:
    """Pick the default handler of a backend.

    Args:
        _:
            CLI backend running the command. Every one gets `Print`.

    Returns:
        `Print()`.
    """
    return Print()

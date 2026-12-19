# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Handlers rendering the results of commands on the CLI.

Set one with `output` of [`climp.Registry.typer`][] or
[`climp.Registry.argparse`][]. The default is `Print`
([`climp.cli.output.default`][]):

Example:
```python
import json

import typer

import climp


class JSON(climp.cli.output.Handler):
    '''Print the structured content as JSON.'''

    def __call__(self, result: climp.Result) -> None:
        print(json.dumps(result.structured_content))


registry = climp.Registry()
app = registry.typer(typer.Typer(), output=JSON())
```

Info:
    The command exits with code 1 on `is_error` of [`climp.Result`][], whatever
    the handler does.

Tip:
    Subclass [`climp.cli.output.Handler`][] and define `__call__` to
    render results differently.
"""

from __future__ import annotations

import abc
import dataclasses
import sys
import typing

import climp.cli.media
import climp.media


class Handler(abc.ABC):
    """Base class of output handlers.

    Tip:
        Subclass it and define `__call__` to render results differently.
    """

    @abc.abstractmethod
    def __call__(self, result: climp.Result[typing.Any]) -> None:
        """Render the result of a command.

        Args:
            result:
                Result of the command.
        """
        raise NotImplementedError


@dataclasses.dataclass
class Print(Handler):
    """Print the content, otherwise the structured content, the default.

    Each block of a list or a tuple gets its own line. Media goes to the media
    handler, which by default saves it and prints the path. A result without
    either content prints nothing.

    Example:
    ```python
    import climp

    result = climp.Result(content=["Sum", 3], structured_content={"value": 3})
    climp.cli.output.Print(climp.cli.media.Save())(result)
    ```

    prints:

    ```text
    Sum
    3
    ```

    Attributes:
        media:
            Handles the media of the content.
    """

    media: climp.cli.media.Handler

    @typing.override
    def __call__(self, result: climp.Result[typing.Any]) -> None:
        """Print each block of the content on its own line to stdout.

        Args:
            result:
                Result of the command.
        """
        value = result.structured_content if result.content is None else result.content
        # enq: tests never print an empty result
        if value is None:  # pragma: no cover
            return
        for block in value if isinstance(value, list | tuple) else [value]:
            # enq: tests call the media handler directly
            if isinstance(block, climp.media.Media):  # pragma: no cover
                self.media(block)
            else:
                sys.stdout.write(f"{block}\n")


def default(backend: climp.Backend) -> Handler:
    """Pick the default handler of a backend.

    Args:
        backend:
            CLI backend running the command.

    Returns:
        `Print` with the backend's default media handler
        ([`climp.cli.media.default`][]).
    """
    return Print(climp.cli.media.default(backend))

# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Handlers of media in results on the CLI.

[`climp.cli.output.Print`][] passes each medium of the content to its media
handler. The default is `Save` ([`climp.cli.media.default`][]), which writes
bytes to files and prints their paths:

Example:
```python
import typer

import climp

registry = climp.Registry()


@registry.function
def plot() -> climp.Result:
    '''Plot the data.'''
    return climp.Result(content=climp.media.Image(data=b"PNG"))


# Saved as plots/<YYYY-MM-DD-HH-MM-SS>-<uuid>/1.png, its path printed
output = climp.cli.output.Print(climp.cli.media.Save("plots"))
app = registry.typer(typer.Typer(), output=output)
```

Tip:
    Subclass [`climp.cli.media.Handler`][] and define `__call__` to
    handle media differently, for example to upload it.
"""

from __future__ import annotations

import abc
import datetime as dt
import pathlib
import sys
import typing
import uuid

import climp.media


class Handler(abc.ABC):
    """Base class of media handlers.

    Tip:
        Subclass it and define `__call__` to handle media differently.
    """

    @abc.abstractmethod
    def __call__(self, medium: climp.media.Media) -> None:
        """Handle a medium of the content.

        Args:
            medium:
                Medium of the content.
        """
        raise NotImplementedError


class Save(Handler):
    """Save media given as bytes to files and print their paths, the default.

    A medium with a path prints the path, a link its URI. The first save creates
    a folder in `directory`, named by the local time and a random UUID
    (`YYYY-MM-DD-HH-MM-SS-<UUID>`, as Weights & Biases names its runs). Its
    files are numbered in order (`1.png`, `2.wav`).

    Info:
        __Commands never share a folder__: the UUID separates those that save
        within the same second.

    Attributes:
        directory:
            Parent of the folder each `Save` creates.
        folder:
            Folder of this `Save`, `None` before the first save.
        saved:
            Number of files saved so far.
    """

    def __init__(self, directory: str | pathlib.Path | None = None) -> None:
        """Store the parent folder, without creating it.

        Args:
            directory:
                Parent of the folder each `Save` creates, `media` in the working
                directory by default.
        """
        self.directory = pathlib.Path("media" if directory is None else directory)
        self.folder: pathlib.Path | None = None
        self.saved = 0

    @typing.override
    def __call__(self, medium: climp.media.Media) -> None:
        """Save bytes to the next file and print its path, or print the medium.

        Args:
            medium:
                Medium of the content.
        """
        # enq: tests save bytes, never print a path or a link
        if not isinstance(medium, climp.media.Binary) or medium.data is None:  # pragma: no cover
            sys.stdout.write(f"{medium}\n")
            return
        # enq: each test saves once, into a new folder
        if self.folder is None:  # pragma: no branch
            now = dt.datetime.now().astimezone()
            self.folder = self.directory / f"{now:%Y-%m-%d-%H-%M-%S}-{uuid.uuid4()}"
            self.folder.mkdir(parents=True)
        self.saved += 1
        path = self.folder / f"{self.saved}.{medium.format}"
        path.write_bytes(medium.data)
        sys.stdout.write(f"{path}\n")


def default(_: climp.Backend) -> Handler:
    """Pick the default handler of a backend.

    Args:
        _:
            CLI backend running the command. Every one gets `Save`.

    Returns:
        `Save()`, saving to `media` in the working directory.
    """
    return Save()

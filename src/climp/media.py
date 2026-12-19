# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Media returned in the content of a [`climp.Result`][].

Images, audio and files come from a path or from bytes, links from a URI.

Example:
```python
import climp

registry = climp.Registry()


@registry.function
def plot() -> climp.Result:
    '''Plot the data, return the image and a link to the data.'''
    image = climp.media.Image(data=b"PNG", format="png")
    link = climp.media.Link("file:///plot.csv", "data")
    return climp.Result(content=["A plot", image, link])
```

Info:
    On MCP each medium becomes a content block. On the CLI the output passes it
    to the media handler ([`climp.cli.media`][]), which by default saves bytes
    to a file and prints its path. A medium with a path prints the path, a link
    its URI.
"""

from __future__ import annotations

import dataclasses
import typing

import climp.exception

if typing.TYPE_CHECKING:
    import pathlib


class Media:
    """Base class of media, a content block on MCP."""


@dataclasses.dataclass
class Binary(Media):
    """Base class of media read from a path or given as bytes.

    Attributes:
        path:
            File holding the medium.
        data:
            The medium's bytes.
        format:
            Format of the medium, for example `png`: the MIME subtype on MCP,
            the suffix of the saved file on the CLI. Without it, bytes get
            `default_format` and a path its own suffix.
    """

    default_format: typing.ClassVar[str | None] = None
    """Format of bytes given without one, `None` if the kind has no default."""

    path: pathlib.Path | None = None
    data: bytes | None = None
    format: str | None = None

    def __post_init__(self) -> None:
        """Check for exactly one source, then fill the format of bytes.

        Raises:
            climp.exception.MediaSourceMissingError:
                If neither `path` nor `data` is given.
            climp.exception.MediaSourceConflictingError:
                If both `path` and `data` are given.
            climp.exception.MissingFormatError:
                If bytes come without a format and the kind has no default.
        """
        # enq: the error message names the class, see open-nudge/pynudger#70
        kind = type(self).__name__  # noqa: PYNUDGER29
        if self.path is None and self.data is None:
            raise climp.exception.MediaSourceMissingError(kind)
        if self.path is not None and self.data is not None:
            raise climp.exception.MediaSourceConflictingError(kind)
        if self.data is not None and self.format is None:
            if self.default_format is None:
                raise climp.exception.MissingFormatError(kind)
            self.format = self.default_format

    @typing.override
    # enq: tests compare and save media, never print them
    def __str__(self) -> str:  # pragma: no cover
        """Render as text, as the CLI prints it.

        Returns:
            The path, or the format and size of the bytes.
        """
        if self.data is None:
            return f"{self.path}"
        return f"<{self.format}, {len(self.data)} bytes>"


class Image(Binary):
    """Image: a content block on MCP, a saved file on the CLI.

    Bytes default to `png` (as in FastMCP), a path to its suffix.

    Example:
    ```python
    import pathlib

    import climp

    # Stand-in bytes, a plotting library gives the real ones
    plot = climp.media.Image(data=b"PNG")
    photo = climp.media.Image(path=pathlib.Path("photo.jpg"))
    result = climp.Result(content=["Plot and photo", plot, photo])
    ```
    """

    default_format = "png"
    """Format of bytes given without one."""


class Audio(Binary):
    """Audio: a content block on MCP, a saved file on the CLI.

    Bytes default to `wav` (as in FastMCP), a path to its suffix.

    Example:
    ```python
    import pathlib

    import climp

    song = climp.media.Audio(path=pathlib.Path("song.mp3"))
    # Bytes of other formats name them, for example an Ogg recording
    voice = climp.media.Audio(data=b"OggS", format="ogg")
    result = climp.Result(content=[song, voice])
    ```
    """

    default_format = "wav"
    """Format of bytes given without one."""


@dataclasses.dataclass
class File(Binary):
    """File of any kind: an embedded resource on MCP, a saved file on the CLI.

    Bytes need a `format`, as files have no default one
    ([`climp.exception.MissingFormatError`][]).

    Example:
    ```python
    import pathlib

    import climp

    table = climp.media.File(data=b"a,b", format="csv", name="table.csv")
    report = climp.media.File(path=pathlib.Path("report.pdf"))
    result = climp.Result(content=["Table and report", table, report])
    ```

    Info:
        As in FastMCP, text formats (for example `txt`, `csv`, `md` and `html`)
        are embedded as text, others as base64-encoded bytes.

    Attributes:
        name:
            Name of the file in the URI of the resource on MCP.
    """

    name: str | None = None


@dataclasses.dataclass
class Link(Media):
    """Link to a resource, its URI printed on the CLI.

    Unlike other media, it sends no content: the client reads the resource when
    it needs it (MCP's `ResourceLink`).

    Example:
    ```python
    import climp

    link = climp.media.Link(
        uri="https://example.com/report.pdf",
        name="report",
        mime_type="application/pdf",
    )
    result = climp.Result(content=["The full report", link])
    ```

    Attributes:
        uri:
            URI of the resource.
        name:
            Name of the resource.
        mime_type:
            MIME type of the resource.
    """

    uri: str
    name: str
    mime_type: str | None = None

    @typing.override
    # enq: tests compare links, never print them
    def __str__(self) -> str:  # pragma: no cover
        """Render as text, as the CLI prints it.

        Returns:
            The URI.
        """
        return self.uri

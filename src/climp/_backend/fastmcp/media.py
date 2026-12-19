# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Convert media to FastMCP's and MCP's and read them back."""

from __future__ import annotations

import base64
import mimetypes
import typing
import urllib.parse

import fastmcp.utilities.types
import mcp_types

import climp.media

# enq: from_climp and to_climp are the two directions of one conversion
# noqa-file: PYNUDGER43


def from_climp(block: typing.Any) -> typing.Any:
    """Convert a medium to its FastMCP or MCP counterpart.

    Args:
        block:
            Block of the content.

    Returns:
        The counterpart, which `ToolResult` turns into a content block. Other
        blocks stay unchanged.
    """
    match block:
        case climp.media.Image():
            return fastmcp.utilities.types.Image(path=block.path, data=block.data, format=block.format)
        case climp.media.Audio():
            return fastmcp.utilities.types.Audio(path=block.path, data=block.data, format=block.format)
        case climp.media.File():
            return fastmcp.utilities.types.File(
                path=block.path, data=block.data, format=block.format, name=block.name
            )
        case climp.media.Link():
            return mcp_types.ResourceLink(uri=block.uri, name=block.name, mime_type=block.mime_type)
        # enq: every block in the tests is a medium
        case _:  # pragma: no cover
            return block


def to_climp(block: mcp_types.ContentBlock) -> str | climp.media.Media:
    """Read a content block back as text or a medium.

    Args:
        block:
            Content block of a tool's result.

    Returns:
        The text or the medium. Bytes get the format of their MIME type, a file
        the name in its URI.
    """
    match block:
        case mcp_types.TextContent():
            return block.text
        case mcp_types.ImageContent():
            return climp.media.Image(data=base64.b64decode(block.data), format=_format(block.mime_type))
        case mcp_types.AudioContent():
            return climp.media.Audio(data=base64.b64decode(block.data), format=_format(block.mime_type))
        case mcp_types.EmbeddedResource():
            return _file(block.resource)
        case mcp_types.ResourceLink():
            return climp.media.Link(uri=block.uri, name=block.name, mime_type=block.mime_type)
        # enq: MCP's ContentBlock has these five kinds, a new one raises
        case _:  # pragma: no cover
            typing.assert_never(block)


def _file(resource: mcp_types.TextResourceContents | mcp_types.BlobResourceContents) -> climp.media.File:
    """Read an embedded resource back as a file named after its URI.

    Args:
        resource:
            Embedded resource, text or base64-encoded bytes.

    Returns:
        The file, in the format of its MIME type.
    """
    data = (
        resource.text.encode()
        if isinstance(resource, mcp_types.TextResourceContents)
        else base64.b64decode(resource.blob)
    )
    name = urllib.parse.unquote(resource.uri.rpartition("/")[2])
    # enq: optional in MCP, but FastMCP's File always sets it
    file_format = _format(resource.mime_type)  # pyrefly: ignore[bad-argument-type]
    return climp.media.File(data=data, format=file_format, name=name)


def _format(mime_type: str) -> str:
    """Read the format of a medium from its MIME type.

    Args:
        mime_type:
            MIME type of the medium.

    Returns:
        The usual extension (`jpg` for `image/jpeg`), otherwise the subtype
        (`wav` for `audio/wav`).
    """
    extension = mimetypes.guess_extension(mime_type)
    return mime_type.partition("/")[2] if extension is None else extension.removeprefix(".")

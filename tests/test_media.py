# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Media in the content of a result reaches the user of every backend."""

from __future__ import annotations

import typing

import pytest

import climp

if typing.TYPE_CHECKING:
    import pathlib

    from collections.abc import Callable

# enq: pytest requires the test_ prefix, which pynudger counts as a shared word
# noqa-file: PYNUDGER43

type Function = Callable[[], climp.Result]
"""Registered function returning a medium."""


def image() -> climp.Result:
    """Return a PNG image given as bytes.

    Returns:
        The image as the content.
    """
    return climp.Result(content=[climp.media.Image(data=b"PNG")])


def audio() -> climp.Result:
    """Return a WAV recording given as bytes.

    Returns:
        The recording as the content.
    """
    return climp.Result(content=[climp.media.Audio(data=b"RIFF")])


def table() -> climp.Result:
    """Return a CSV file given as bytes.

    Returns:
        The file as the content.
    """
    return climp.Result(content=[climp.media.File(data=b"a,b", format="csv", name="table.csv")])


def link() -> climp.Result:
    """Return a link to a report.

    Returns:
        The link as the content.
    """
    report = climp.media.Link(
        uri="https://example.com/report.pdf", name="report", mime_type="application/pdf"
    )
    return climp.Result(content=[report])


FUNCTIONS = (image, audio, table, link)
"""Functions of the module, one per kind of medium."""


@pytest.fixture(scope="module")
def functions() -> tuple[Function, ...]:
    """Functions registered in the registry of the module.

    Returns:
        One function per kind of medium.
    """
    return FUNCTIONS


@pytest.mark.parametrize("function", FUNCTIONS)
def test_media(function: Function, runner: typing.Any) -> None:
    """Every backend delivers each medium as the function returned it.

    Args:
        function:
            Registered function returning the medium.
        runner:
            Runs the function on a backend.
    """
    assert runner(function).content == function().content


@pytest.mark.parametrize("directory", (None, "plots"))
@pytest.mark.parametrize("function", (image, audio, table))
def test_save(
    function: Function, directory: str | None, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """`Save` writes the bytes of a medium to a file in its own folder.

    Args:
        function:
            Registered function returning the medium given as bytes.
        directory:
            Parent of the folder `Save` creates, `None` for the default.
        tmp_path:
            Working directory of the test.
        monkeypatch:
            Switches the working directory to `tmp_path`.
    """
    monkeypatch.chdir(tmp_path)
    [medium] = function().content
    climp.cli.media.Save(directory)(medium)
    [path] = tmp_path.rglob(f"*.{medium.format}")

    assert medium.data == path.read_bytes()

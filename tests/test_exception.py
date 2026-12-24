# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Mistakes in a function or in its use raise climp's errors."""

from __future__ import annotations

import functools
import pathlib
import re
import typing

import mcp_types

import pytest

import climp

# enq: pytest requires the test_ prefix, which pynudger counts as a shared word
# noqa-file: PYNUDGER43


def roots() -> climp.elicitation.Required:
    """Ask for the client's roots, which only an MCP client can give.

    Returns:
        The request.
    """
    request = mcp_types.ListRootsRequest()
    return climp.elicitation.Required(climp.elicitation.FastMCP(key="roots", request=request))


def forever() -> climp.elicitation.Required:
    """Ask for input again, round after round.

    Returns:
        A request without questions.
    """
    return climp.elicitation.Required()


# enq: the parameter is missing from the docstring on purpose
def missing_parameter(name: str) -> None:  # noqa: PYNUDGER34
    """Greet someone."""


def unknown_parameter() -> None:
    """Greet someone.

    Args:
        name:
            Not a parameter, on purpose.
    """


@pytest.fixture(scope="module")
def functions() -> tuple[typing.Any, ...]:
    """Functions registered in the registry of the module.

    Returns:
        The requests no CLI answers.
    """
    return (roots, forever)


@pytest.fixture(scope="module", params=(climp.Backend.ARGPARSE, climp.Backend.TYPER))
def backend(request: pytest.FixtureRequest) -> climp.Backend:
    """Each CLI backend in turn, since MCP passes the requests on.

    Args:
        request:
            Carries the backend.

    Returns:
        The backend.
    """
    return request.param


@pytest.fixture(scope="module")
def progress() -> None:
    """No progress handler, the commands report none.

    Returns:
        `None`, the default of the backend.
    """


@pytest.fixture(scope="module")
def rounds() -> int:
    """Rounds of input a command answers before raising.

    Returns:
        One round.
    """
    return 1


@pytest.mark.parametrize(
    ("error", "definition"),
    (
        (climp.exception.MissingDescriptionError, functools.partial(climp.Registry().function, lambda: None)),
        (
            climp.exception.DuplicateDescriptionError,
            functools.partial(climp.Registry().function(typer={"help": "Ask for the roots."}), roots),
        ),
        (
            climp.exception.DuplicateNameError,
            functools.partial(climp.Registry().function(fastmcp={"name": "drop"}), roots),
        ),
        (
            climp.exception.UndocumentedParameterError,
            functools.partial(climp.Registry().function, missing_parameter),
        ),
        (
            climp.exception.UnknownParameterError,
            functools.partial(climp.Registry().function, unknown_parameter),
        ),
        (
            climp.exception.DuplicateHelpError,
            functools.partial(climp.cli.parameter.Option, "--name", typer={"help": "Dummy help."}),
        ),
        (
            climp.exception.UnsupportedPromptError,
            functools.partial(climp.cli.parameter.Option, typer={"prompt": True}),
        ),
        (climp.exception.MediaSourceMissingError, climp.media.Image),
        (
            climp.exception.MediaSourceConflictingError,
            functools.partial(climp.media.Image, path=pathlib.Path("plot.png"), data=b"PNG"),
        ),
        (climp.exception.MissingFormatError, functools.partial(climp.media.File, data=b"a,b")),
    ),
)
def test_definition(error: type[climp.exception.ClimpError], definition: typing.Any) -> None:
    """Defining a function, a marker or a medium wrongly raises its error.

    Args:
        error:
            Error of the mistake.
        definition:
            Defines the function, the marker or the medium.
    """
    with pytest.raises(error):
        definition()


@pytest.mark.parametrize(
    ("exception", "expected"),
    (
        (climp.cli.exception.Print(), r"Traceback .*Error: {error}\nSystemExit: 1"),
        (climp.cli.exception.Message(), r"{error}\nSystemExit: 1"),
        (climp.cli.exception.Raise(), r"\w+Error: {error}"),
    ),
    scope="module",
)
@pytest.mark.parametrize(
    ("function", "error"),
    (
        (roots, climp.exception.UnsupportedRequestError("roots")),
        (forever, climp.exception.RoundsExceededError("forever", 1)),
    ),
)
def test_command(
    function: typing.Any,
    error: climp.exception.ClimpError,
    expected: str,
    runner: typing.Any,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Each handler reports a request no CLI answers and too many rounds.

    Args:
        function:
            Registered function making the mistake.
        error:
            Error the command raises.
        expected:
            Pattern of stderr, followed by the exception leaving the command.
        runner:
            Runs the function on a CLI backend.
        capsys:
            Captures stderr of the command.
    """
    with pytest.raises((type(error), SystemExit)) as raised:
        runner(function)

    outcome = f"{capsys.readouterr().err}{raised.typename}: {raised.value}"
    pattern = expected.format(error=re.escape(f"{error}"))
    assert re.fullmatch(pattern, outcome, re.DOTALL)

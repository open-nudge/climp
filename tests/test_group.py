# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Groups name the commands and the tools of their functions."""

from __future__ import annotations

import argparse
import typing

import typer
import typer.testing

import pytest

import climp

# enq: pytest requires the test_ prefix, which pynudger counts as a shared word
# noqa-file: PYNUDGER43


def list_all() -> climp.Result:
    """List everything, outside any group.

    Returns:
        What was listed.
    """
    return climp.Result(structured_content={"listed": "all"})


def user() -> climp.Result:
    """Add a user.

    Returns:
        What was added.
    """
    return climp.Result(structured_content={"added": "user"})


def remove_user() -> climp.Result:
    """Remove a user.

    Returns:
        What was removed.
    """
    return climp.Result(structured_content={"removed": "user"})


@pytest.fixture(scope="module")
def registry() -> climp.Registry:
    """Registry with functions outside a group, in a group and in a nested one.

    Returns:
        The registry.
    """
    registry = climp.Registry()
    registry.function(list_all)
    add = registry.group("add", "Add 100% of a thing.")
    add.function(user)
    add.group("deep", "Add deeper.").function(user)
    registry.group("remove", "Remove a thing.").function(remove_user)
    return registry


@pytest.mark.parametrize(
    ("function", "command"),
    (
        (list_all, ("list-all",)),
        (user, ("add", "user")),
        (user, ("add", "deep", "user")),
        # Named after its group too, and the only command of the group, which
        # Typer must not run without its name
        (remove_user, ("remove", "remove-user")),
    ),
)
def test_command_path(function: typing.Any, command: tuple[str, ...], runner: typing.Any) -> None:
    """Each function runs by the names of its groups and its own.

    The CLIs take the names as arguments, FastMCP joins them with `-` into the
    tool's name.

    Args:
        function:
            Registered function.
        command:
            Names of the function's groups and its own.
        runner:
            Runs the function on a backend.
    """
    assert function().structured_content == runner(function, *command).structured_content


def test_missing_command(registry: climp.Registry, capsys: pytest.CaptureFixture[str]) -> None:
    """A group without a command is a usage error on both CLIs.

    Args:
        registry:
            Registry with groups.
        capsys:
            Captures the usage error.
    """
    with pytest.raises(SystemExit) as exit_:
        registry.argparse(argparse.ArgumentParser()).parse_args(["add"])
    result = typer.testing.CliRunner().invoke(registry.typer(typer.Typer()), ["add"])

    assert (exit_.value.code, result.exit_code, "COMMAND" in capsys.readouterr().err) == (2, 2, True)

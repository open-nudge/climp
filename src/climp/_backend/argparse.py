# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""argparse backend: each registered function becomes a subcommand.

Each group becomes a subcommand with its own subcommands.
"""

from __future__ import annotations

import argparse
import enum
import sys
import typing

import climp.cli

from climp import _registry
from climp._backend import _cli

if typing.TYPE_CHECKING:
    import inspect

    from collections.abc import Callable

    from climp._registry import Function, Group, Settings
    from climp.cli._configuration import Configuration

# enq: register is the backend's one entry point, its helpers are private
# noqa-file: PYNUDGER46

type Flags = list[str]
"""Flags of an option, or the name of a positional argument."""

type Command = Callable[[argparse.Namespace], None]
"""Function of a subcommand, called with the parsed arguments."""


# enq: the settings of the subcommands are given one by one, not as an object
def register(  # noqa: PLR0913, PLR0917
    group: Group,
    parser: argparse.ArgumentParser,
    configuration: Configuration,
    function_name: str = "func",
    metavar: str | None = "COMMAND",
    # enq: a setting of add_subparsers, always passed by keyword
    required: bool = True,  # noqa: FBT001, FBT002
    **argparse_kwargs: typing.Any,
) -> argparse.ArgumentParser:
    """Add each function and group to `parser` as a subcommand.

    Args:
        group:
            Registered functions and their groups.
        parser:
            argparse parser.
        configuration:
            Handlers and rounds shared by every subcommand.
        function_name:
            Name of the parsed default holding the function to run.
        metavar:
            Name of the subcommand in the usage. `None` lists the names of all
            subcommands, as argparse does by default.
        required:
            Whether a missing subcommand is a usage error. With `False`
            (argparse's default), it leaves no function to run.
        **argparse_kwargs:
            Other keyword arguments of `add_subparsers`, for every group too.

    Returns:
        `parser`.
    """
    subparsers = parser.add_subparsers(metavar=metavar, required=required, **argparse_kwargs)
    for function in group.functions:
        # argparse formats help with %, but not the description
        command = {"help": function.description.replace("%", "%%"), "description": function.description}
        subparser = subparsers.add_parser(function.command, **_registry.merge(command, function.argparse))
        for parameter in function.parameters.values():
            flags, settings = _argument(function, parameter)
            subparser.add_argument(*flags, **settings)
        subparser.set_defaults(**{function_name: _command(function, configuration)})
    for child in group.groups:
        subparser = subparsers.add_parser(
            child.name, help=child.description.replace("%", "%%"), description=child.description
        )
        # A given prog would hide the group's name in the usage, None adds it
        settings = argparse_kwargs | {"prog": None}
        register(child, subparser, configuration, function_name, metavar, required, **settings)
    return parser


def _command(function: Function, configuration: Configuration) -> Command:
    """Wrap a registered function as the function of a subcommand.

    Args:
        function:
            Registered function, left untouched.
        configuration:
            Handlers and rounds shared by every subcommand.

    Returns:
        The function, which runs the registered one round by round
        (`climp._backend._cli.run`).
    """

    def inner(namespace: argparse.Namespace) -> None:
        """Run the function, then render its value or handle its exception.

        Args:
            namespace:
                The parsed arguments.

        Raises:
            SystemExit:
                With code 1 when the command fails.
        """
        # enq: argparse's docs read the parsed namespace as a dict with vars
        parsed = vars(namespace)  # noqa: PYNUDGER28
        # argparse turns an omitted positional list into [], so restore its
        # None default
        arguments = {
            name: None if parsed[name] == [] and parameter.default is None else parsed[name]
            for name, parameter in function.parameters.items()
        }
        # enq: tests raise exceptions again, so no command exits with 1
        if _cli.run(function, arguments, configuration, argparse=namespace):  # pragma: no cover
            sys.exit(1)

    return inner


def _argument(function: Function, parameter: inspect.Parameter) -> tuple[Flags, Settings]:
    """Read the flags and the settings of `add_argument` for a parameter.

    An option without flags gets `--name`. The marker's `argparse` settings
    override climp's.

    Args:
        function:
            Registered function, with the help and the marker of the parameter.
        parameter:
            Parameter of the registered function.

    Returns:
        The flags (or the name of an argument) and the settings.
    """
    marker = function.markers[parameter.name]
    empty = parameter.default is parameter.empty
    positional = not isinstance(marker, climp.cli.parameter.Option)
    kind = _registry.kind(parameter.annotation)

    settings = {"help": function.documentation[parameter.name].replace("%", "%%")} | _conversion(
        kind, positional
    )

    if positional:
        flags = [parameter.name]
        settings = settings if empty else {"nargs": "?"} | settings | {"default": parameter.default}
    else:
        flags = list(marker.flags) or [f"--{parameter.name.replace('_', '-')}"]
        settings |= {"dest": parameter.name} | (
            {"required": True} if empty else {"default": parameter.default}
        )
    return flags, _registry.merge(settings, marker.argparse)


# enq: whether the parameter is positional decides how bool and list are parsed
def _conversion(kind: typing.Any, positional: bool) -> Settings:  # noqa: FBT001
    """Pick the settings that convert text to a type.

    Args:
        kind:
            Type of the parameter's values.
        positional:
            Whether the parameter is a positional argument.

    Returns:
        Choices for `Literal` and `Enum`, `--name/--no-name` for a `bool`
        option. A `list` takes a repeated option or any number of arguments.
        Other types convert the text themselves.
    """
    if typing.get_origin(kind) is list:
        [element] = typing.get_args(kind)
        return _conversion(element, positional=True) | (
            {"nargs": "*"} if positional else {"action": "append"}
        )
    if kind is bool and not positional:
        return {"action": argparse.BooleanOptionalAction}
    if typing.get_origin(kind) is typing.Literal:
        choices = typing.get_args(kind)
        return {"type": type(choices[0]), "choices": choices}
    if isinstance(kind, enum.EnumType):
        # argparse would show the members, for example {Color.RED}
        values = ",".join(f"{member.value}" for member in kind)
        return {"type": kind, "choices": list(kind), "metavar": f"{{{values}}}"}
    return {"type": kind}

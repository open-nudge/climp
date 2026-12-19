# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Typer backend: each registered function becomes a command.

Each group becomes an app of its own, added with `add_typer`.
"""

from __future__ import annotations

import functools
import typing

import typer

import climp
import climp.cli

from climp import _registry
from climp._backend import _cli

if typing.TYPE_CHECKING:
    from collections.abc import Callable

    from climp._registry import Function, Group
    from climp.cli._configuration import Configuration

# enq: register is the backend's one entry point, its helpers are private
# noqa-file: PYNUDGER46


def register(
    group: Group, app: typer.Typer, configuration: Configuration, **typer_kwargs: typing.Any
) -> typer.Typer:
    """Add each function to `app` as a command, and each group as an app.

    Args:
        group:
            Registered functions and their groups.
        app:
            Typer application.
        configuration:
            Handlers and rounds shared by every command.
        **typer_kwargs:
            Keyword arguments of `Typer.command` for every command, in every
            group. The settings of a function override them.

    Returns:
        `app`.
    """
    for function in group.functions:
        own = {"name": function.command, "help": function.description}
        app.command(**_registry.merge(typer_kwargs | own, function.typer))(_command(function, configuration))
    for child in group.groups:
        commands = register(child, typer.Typer(), configuration, **typer_kwargs)
        app.add_typer(commands, name=child.name, help=child.description)
    return app


def _command[**Params](function: Function, configuration: Configuration) -> Callable[Params, None]:
    """Wrap a registered function as a Typer callback.

    The callback runs the function round by round (`climp._backend._cli.run`).
    It keeps the function's signature and adds the help to each parameter. The
    `climp.Context` parameter becomes a `typer.Context`, which Typer fills and
    climp replaces with its own in the call.

    Args:
        function:
            Registered function, left untouched.
        configuration:
            Handlers and rounds shared by every command.

    Returns:
        The callback.
    """

    @functools.wraps(function.callback)
    def inner(*_: Params.args, **arguments: Params.kwargs) -> None:
        """Run the function, then render its value or handle its exception.

        Args:
            *_:
                Positional arguments, unused: Typer passes keywords.
            **arguments:
                Parsed command-line parameters, with Typer's context.

        Raises:
            typer.Exit:
                With code 1 when the command fails.
        """
        native = None if function.context is None else arguments[function.context]
        if _cli.run(function, arguments, configuration, typer.Exit, typer.Abort, typer=native):
            # enq: tests raise exceptions again, so no command exits with 1
            raise typer.Exit(1)  # pragma: no cover

    parameters = [
        parameter.replace(annotation=typer.Context)
        if parameter.name == function.context
        else parameter.replace(
            annotation=typing.Annotated[parameter.annotation, _info(function, parameter.name)]
        )
        for parameter in function.signature.parameters.values()
    ]
    return _registry.annotate(inner, function.signature.replace(parameters=parameters))


def _info(function: Function, name: str) -> typer.models.ParameterInfo:
    """Create the Typer info of a parameter from its marker.

    Args:
        function:
            Registered function, with the help and the marker of the parameter.
        name:
            Name of the parameter.

    Returns:
        `typer.Option` with the flags, or `typer.Argument`.
    """
    marker = function.markers[name]
    settings = _registry.merge({"help": function.documentation[name]}, marker.typer)
    if not isinstance(marker, climp.cli.parameter.Option):
        return typer.Argument(**settings)
    return typer.Option(*marker.flags, **settings)

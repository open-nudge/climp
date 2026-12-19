# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Run a registered function as a command, for Typer and argparse."""

from __future__ import annotations

import asyncio
import inspect
import typing

import climp
import climp.elicitation
import climp.exception

if typing.TYPE_CHECKING:
    from climp._context import Responses
    from climp._registry import Function
    from climp.cli._configuration import Configuration

# enq: run is the CLI backends' one entry point, its helpers are private
# noqa-file: PYNUDGER46


def run(
    function: Function,
    arguments: dict[str, typing.Any],
    configuration: Configuration,
    *passthrough: type[Exception],
    **native: typing.Any,
) -> bool:
    """Run the function, then render its result or handle its exception.

    Args:
        function:
            Registered function.
        arguments:
            Parsed command-line arguments by parameter name.
        configuration:
            Handlers and rounds shared by every command.
        *passthrough:
            Exceptions of the backend's own control flow, raised again
            (for example `typer.Exit`).
        **native:
            The backend's own context, as the `typer` or `argparse` field of
            `climp.Context`.

    Returns:
        Whether the command should exit with code 1: on `is_error` of the
        result, or after an exception.
    """
    capabilities = configuration.elicitation.capabilities()
    context = climp.Context(configuration.backend, capabilities, progress=configuration.progress, **native)
    function.prepare(arguments, context)
    try:
        with configuration.progress:
            result = _call(function, arguments, context, configuration)
        configuration.output(result)
    except Exception as exception:
        # The backend handles its own control flow, for example typer.Exit
        # enq: no test raises Typer's exits inside a command
        if isinstance(exception, passthrough):  # pragma: no cover
            raise
        configuration.exception(exception)
        # enq: tests raise exceptions again, so no command exits with 1
        return True  # pragma: no cover
    return result.is_error


def _call(
    function: Function,
    arguments: dict[str, typing.Any],
    context: climp.Context,
    configuration: Configuration,
) -> climp.Result[typing.Any]:
    """Call the function until it returns a result instead of requests.

    Each round updates the context with the answers and the value
    (`climp.State`).

    Args:
        function:
            Registered function.
        arguments:
            Parsed command-line arguments by parameter name.
        context:
            Context of the command, updated every round.
        configuration:
            Holds the elicitation handler and the limit of rounds.

    Returns:
        The result. A plain value becomes its content.

    Raises:
        climp.exception.RoundsExceededError:
            If the function still requests input after `rounds` rounds.
    """
    answered = 0
    responses: Responses = {}
    while True:
        # Commands run outside an event loop, asyncio.run starts one
        returned = function.callback(**arguments)
        value = asyncio.run(returned) if inspect.iscoroutine(returned) else returned
        if not isinstance(value, climp.elicitation.Required):
            return value if isinstance(value, climp.Result) else climp.Result(content=value)
        # enq: only a function asking without end gets here
        if answered >= configuration.rounds:  # pragma: no cover
            raise climp.exception.RoundsExceededError(function.name, answered)
        responses = responses | {
            request.key: configuration.elicitation(request) for request in value.requests
        }
        context.state = climp.State(responses, value.value)
        answered += 1

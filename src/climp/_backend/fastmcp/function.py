# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Wrap a function as a tool: pass its context, convert its value."""

from __future__ import annotations

import functools
import inspect
import operator
import typing

import fastmcp.server.dependencies
import mcp_types
import pydantic

import climp

from climp import _registry
from climp._backend.fastmcp import context, result, schema

if typing.TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from climp._registry import Function

# enq: wrap is the one entry point, its runner and preparation are private
# noqa-file: PYNUDGER46

type Pending = Awaitable[result.Returned]
"""Value of the async wrapper, before it is awaited."""


def wrap(function: Function) -> Callable[..., typing.Any]:
    """Wrap a function to pass the context and convert climp's values.

    Each parameter carries its help as pydantic's `Field`, instead of FastMCP's
    own docstring parsing, which keeps the line break before an indented entry.

    FastMCP infers the output schema from the return annotation, so the wrapper
    converts it:

    - `Result[T]` to `T`, the type of the structured content
    - a bare `Result` to `ToolResult`, which has no schema
    - `Required` to `InputRequiredResult`, which FastMCP omits

    Args:
        function:
            Registered function, left untouched.

    Returns:
        The wrapper, without the `climp.Context` parameter.
    """
    # Result[T] | Required -> T | InputRequiredResult, member by member
    returned = functools.reduce(
        operator.or_, map(schema.from_climp, _registry.union(function.signature.return_annotation))
    )
    parameters = [
        parameter.replace(
            annotation=typing.Annotated[
                parameter.annotation, pydantic.Field(description=function.documentation[name])
            ]
        )
        for name, parameter in function.parameters.items()
    ]
    signature = function.signature.replace(parameters=parameters, return_annotation=returned)
    return _registry.annotate(_runner(function), signature)


def _runner[**Params](function: Function) -> Callable[Params, result.Returned | Pending]:
    """Wrap a function to pass the context and convert its value.

    FastMCP awaits async tools and runs sync ones in a thread, so an async
    function gets an async wrapper.

    Args:
        function:
            Registered function, left untouched.

    Returns:
        The wrapper, async for an async function.
    """

    @functools.wraps(function.callback)
    def synchronous(*_: Params.args, **arguments: Params.kwargs) -> result.Returned:
        """Call the function and convert its value.

        Args:
            *_:
                Positional arguments, unused: FastMCP passes keywords.
            **arguments:
                Keyword arguments.

        Returns:
            The converted value.
        """
        state = _prepare(function, arguments)
        return result.from_climp(function.callback(**arguments), state)

    @functools.wraps(function.callback)
    async def asynchronous(*_: Params.args, **arguments: Params.kwargs) -> result.Returned:
        """Await the function and convert its value.

        Args:
            *_:
                Positional arguments, unused: FastMCP passes keywords.
            **arguments:
                Keyword arguments.

        Returns:
            The converted value.
        """
        state = _prepare(function, arguments)
        return result.from_climp(await function.callback(**arguments), state)

    return asynchronous if inspect.iscoroutinefunction(function.callback) else synchronous


def _prepare(function: Function, arguments: dict[str, typing.Any]) -> context.State:
    """Create the context of the call and add it to the arguments.

    Args:
        function:
            Registered function.
        arguments:
            Keyword arguments of the call, updated in place.

    Returns:
        The state of the call: the client's results and the value.
    """
    fastmcp_context = fastmcp.server.dependencies.get_context()
    earlier = (
        mcp_types.InputResponseRequestParams()
        if fastmcp_context.request_state is None
        else mcp_types.InputResponseRequestParams.model_validate_json(fastmcp_context.request_state)
    )
    results = {
        key: response
        for answers in (earlier.input_responses, fastmcp_context.input_responses)
        if answers is not None
        for key, response in answers.items()
    }
    state = context.State(results, earlier.request_state)
    climp_context = climp.Context(
        backend=climp.Backend.FASTMCP,
        capabilities=context.capabilities(fastmcp_context.session.client_capabilities),
        state=state,
        fastmcp=fastmcp_context,
    )
    function.prepare(arguments, climp_context)
    return state

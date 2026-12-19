# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Convert requests to MCP's and read the client's answers back."""

from __future__ import annotations

import typing

import fastmcp.server.elicitation
import mcp_types

import climp.elicitation

# enq: from_climp and to_climp are the two directions of one conversion
# noqa-file: PYNUDGER43


def from_climp(request: climp.elicitation.Input[typing.Any]) -> mcp_types.InputRequest:
    """Create the MCP request sent to the client.

    Args:
        request:
            Request returned by the function.

    Returns:
        An elicitation for a form (with the schema of its type) or a URL. Any
        other request is already MCP's and stays unchanged.
    """
    match request:
        case climp.elicitation.Form():
            schema = fastmcp.server.elicitation.parse_elicit_response_type(request.response_type).schema
            parameters = mcp_types.ElicitRequestFormParams(message=request.message, requested_schema=schema)
            return mcp_types.ElicitRequest(params=parameters)
        case climp.elicitation.URL():
            return mcp_types.ElicitRequest(
                params=mcp_types.ElicitRequestURLParams(message=request.message, url=request.url)
            )
        # enq: tests send the MCP-only requests to the CLIs, which reject them
        case _:  # pragma: no cover
            return request.request


def to_climp[Data](
    request: climp.elicitation.Input[Data], response: mcp_types.InputResponse
) -> climp.elicitation.Result[Data]:
    """Read the client's answer to a request.

    Args:
        request:
            Request of an earlier round.
        response:
            The client's result.

    Returns:
        The answer. Only an accepted form has data, validated by its type.
        Results of sampling and roots count as accepted.
    """
    # enq: tests answer forms and URLs, never sampling or roots
    if not isinstance(response, mcp_types.ElicitResult):  # pragma: no cover
        return climp.elicitation.Result("accept", fastmcp=response)
    if response.action != "accept" or not isinstance(request, climp.elicitation.Form):
        return climp.elicitation.Result(response.action, fastmcp=response)
    config = fastmcp.server.elicitation.parse_elicit_response_type(request.response_type)
    data = fastmcp.server.elicitation.handle_elicit_accept(config, response.content).data
    return climp.elicitation.Result("accept", data, response)

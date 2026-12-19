# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Read the client's capabilities and answers into the context of a call."""

from __future__ import annotations

import typing

import climp
import climp.elicitation

from climp._backend.fastmcp import elicitation

if typing.TYPE_CHECKING:
    import mcp_types


def capabilities(client: mcp_types.ClientCapabilities | None) -> climp.Capabilities:
    """Read the kinds of elicitation the client supports.

    The SDK's `check_client_capability` ignores the modes of elicitation, so
    climp reads them itself.

    Args:
        client:
            Capabilities the client declared, `None` before initialization.

    Returns:
        The capabilities. As the specification says, an empty elicitation
        capability means forms.
    """
    capability = None if client is None else client.elicitation
    if capability is None:
        return climp.Capabilities(form=False, url=False)
    return climp.Capabilities(
        form=capability.form is not None or capability.url is None, url=capability.url is not None
    )


class State(climp.State):
    """State of a tool call, holding the client's own results.

    A result gets its type from the request, so it stays unconverted until the
    function passes the request to `response`.

    Attributes:
        results:
            The client's results of the earlier rounds by request key.
    """

    def __init__(self, results: mcp_types.InputResponses, value: str | None) -> None:
        """Store the client's results and the value.

        Args:
            results:
                The client's results of the earlier rounds by request key.
            value:
                `value` of the last returned `Required`, `None` in the
                first round.
        """
        # enq: the base stores the value, see open-nudge/pynudger#70
        super().__init__(value=value)  # noqa: PYNUDGER29
        self.results = results

    @typing.override
    def response[Data](self, request: climp.elicitation.Input[Data]) -> climp.elicitation.Result[Data] | None:
        """Read the client's answer to a request.

        Args:
            request:
                Request returned in an earlier round.

        Returns:
            The answer, or `None` until the client gives it.
        """
        result = self.results.get(request.key)
        return None if result is None else elicitation.to_climp(request, result)

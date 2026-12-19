# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Settings shared by every command of a CLI."""

from __future__ import annotations

import math

import climp.cli.elicitation
import climp.cli.exception
import climp.cli.output
import climp.cli.progress


class Configuration:
    """Settings shared by every command of a CLI.

    [`climp.Registry.typer`][] and [`climp.Registry.argparse`][] create it from
    their arguments. `default` of a handler's module replaces `None`.

    Example:
    ```python
    import argparse

    import climp

    # Save the media of every command to plots/ instead of media/
    output = climp.cli.output.Print(climp.cli.media.Save("plots"))
    parser = argparse.ArgumentParser()
    climp.Registry().argparse(parser, output=output, rounds=3)
    ```

    Attributes:
        backend:
            Backend running the commands.
        output:
            Renders the result of a command.
        exception:
            Handles an exception of a command.
        progress:
            Renders reported progress.
        elicitation:
            Asks the user for the input a command requests.
        rounds:
            Rounds of input a command answers before raising
            `climp.exception.RoundsExceededError`, `math.inf` for no limit.
    """

    # enq: the settings of a CLI are given one by one, not as an object
    def __init__(  # noqa: PLR0913, PLR0917
        self,
        backend: climp.Backend,
        output: climp.cli.output.Handler | None = None,
        exception: climp.cli.exception.Handler | None = None,
        progress: climp.cli.progress.Handler | None = None,
        elicitation: climp.cli.elicitation.Handler | None = None,
        rounds: int | None = None,
    ) -> None:
        """Store the settings, with default handlers in place of `None`.

        Args:
            backend:
                Backend running the commands.
            output:
                Renders the result of a command
                ([`climp.cli.output.default`][] when `None`).
            exception:
                Handles an exception of a command
                ([`climp.cli.exception.default`][] when `None`).
            progress:
                Renders reported progress
                ([`climp.cli.progress.default`][] when `None`).
            elicitation:
                Asks the user for the input a command requests
                ([`climp.cli.elicitation.default`][] when `None`).
            rounds:
                Rounds of input a command answers before raising
                `climp.exception.RoundsExceededError`, `None` for no limit.
        """
        self.backend = backend
        self.output = climp.cli.output.default(backend) if output is None else output
        self.exception = climp.cli.exception.default(backend) if exception is None else exception
        self.progress = climp.cli.progress.default(backend) if progress is None else progress
        self.elicitation = climp.cli.elicitation.default(backend) if elicitation is None else elicitation
        self.rounds = math.inf if rounds is None else rounds

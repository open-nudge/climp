# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Handlers rendering the progress reported on the CLI.

[`climp.Context.report_progress`][] reports to the client on MCP and to a
handler on the CLI. Set the handler with `progress` of
[`climp.Registry.typer`][] or [`climp.Registry.argparse`][]. The default
([`climp.cli.progress.default`][]) is Typer's bar with Typer, and Rich's bar
with argparse (an ASCII bar without Rich):

Example:
```python
import typer

import climp

registry = climp.Registry()


@registry.function
async def count(ctx: climp.Context) -> None:
    '''Count to three.'''
    for number in range(1, 4):
        message = f"Counted {number}"
        await ctx.report_progress(progress=number, total=3, message=message)


app = registry.typer(typer.Typer(), progress=climp.cli.progress.Ascii())
```

Info:
    __Only async functions__ can report progress, as on MCP.

Tip:
    Subclass [`climp.cli.progress.Handler`][] and define `__call__` to render
    progress differently. `start` and `stop` run around each command.
"""

from __future__ import annotations

import abc
import contextlib
import dataclasses
import math
import shutil
import sys
import typing

import climp
import climp.available

if climp.available.RICH:
    import rich.console
    import rich.progress

if climp.available.TYPER:
    import typer

if typing.TYPE_CHECKING:
    import types

    # enq: Typer exports progressbar, not the class it returns
    from typer._click._termui_impl import ProgressBar


class Handler(abc.ABC):
    """Base class of progress handlers, a context manager around a command.

    Tip:
        Override `start` and `stop` to set up and tear down the rendering.
    """

    def __enter__(self) -> typing.Self:
        """Call `start` before the command runs.

        Returns:
            The handler.
        """
        self.start()
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: types.TracebackType | None,
    ) -> None:
        """Call `stop` after the command ran or raised.

        Args:
            exception_type:
                Type of the raised exception, or `None`.
            exception:
                The raised exception, or `None`.
            traceback:
                Traceback of the exception, or `None`.
        """
        self.stop()

    # enq: a no-op default, handlers needing setup override it
    def start(self) -> None:  # noqa: B027
        """Start rendering, before the command runs."""

    # enq: a no-op default, handlers needing cleanup override it
    def stop(self) -> None:  # noqa: B027
        """Stop rendering, after the command ran or raised."""

    @abc.abstractmethod
    def __call__(self, progress: float, total: float | None, message: str | None) -> None:
        """Render a report.

        Args:
            progress:
                Work done so far.
            total:
                Total work, `None` when unknown.
            message:
                What is being done.
        """
        raise NotImplementedError


@dataclasses.dataclass
class Ascii(Handler):
    """Redraw an ASCII bar of `#` on stderr, the default without Typer and Rich.

    The percentage and the message follow the bar. Without a total, the line
    shows the progress itself. It needs only the standard library.

    Example:
    ```python
    import climp

    with climp.cli.progress.Ascii(width=20) as progress:
        progress(1, 2, "Half")
    ```

    It leaves on stderr:

    ```text
    [####----]  50% Half
    ```

    Attributes:
        width:
            Characters in the line: the bar, the percentage and the message. The
            terminal's columns by default (`shutil.get_terminal_size`).
        length:
            Length of the longest line drawn for the command.
    """

    width: int = dataclasses.field(default_factory=lambda: shutil.get_terminal_size().columns)

    @typing.override
    def start(self) -> None:
        """Start with an empty line, before the command runs."""
        self.length = 0

    @typing.override
    def stop(self) -> None:
        """End the line, after the command ran or raised."""
        if self.length:
            sys.stderr.write("\n")

    @typing.override
    def __call__(self, progress: float, total: float | None, message: str | None) -> None:
        """Redraw the line, padded to cover a longer one before.

        Args:
            progress:
                Work done so far.
            total:
                Total work, `None` when unknown.
            message:
                What is being done, shown after the bar.
        """
        suffix = f" {message}" if message else ""
        if total:
            done = min(progress / total, 1)
            after = f"] {done:4.0%}{suffix}"
            # The bar fills the width left by "[" and the text after it
            bar = max(self.width - len(after) - 1, 0)
            filled = round(done * bar)
            line = f"[{'#' * filled}{'-' * (bar - filled)}{after}"
        # enq: tests report progress with a total
        else:  # pragma: no cover
            line = f"{progress:g}{suffix}"
        sys.stderr.write(f"\r{line.ljust(self.length)}")
        self.length = max(self.length, len(line))


def default(backend: climp.Backend) -> Handler:
    """Pick the default handler of a backend.

    Args:
        backend:
            CLI backend running the command.

    Returns:
        `Typer()` with Typer. With argparse `Rich()` when Rich is installed
        ([`climp.available.RICH`][]), otherwise `Ascii()`.
    """
    if backend is climp.Backend.TYPER:
        return Typer()
    return Rich() if climp.available.RICH else Ascii()


if climp.available.TYPER:

    class Typer(Handler):
        """Draw `typer.progressbar` on stderr, the default with Typer.

        The bar opens on the first report with a total and moves in whole steps,
        both limits of `typer.progressbar`. The message is its label.

        Info:
            Defined only when Typer is installed
            ([`climp.available.TYPER`][]).

        Attributes:
            stack:
                Closes the bar of the command.
            bar:
                Typer's bar, `None` until the first report with a total.
        """

        @typing.override
        def start(self) -> None:
            """Start without a bar, before the command runs."""
            self.stack = contextlib.ExitStack()
            self.bar: ProgressBar[int] | None = None

        @typing.override
        def stop(self) -> None:
            """Close the bar, after the command ran or raised."""
            self.stack.close()

        @typing.override
        def __call__(self, progress: float, total: float | None, message: str | None) -> None:
            """Open the bar on the first total, then move it to `progress`.

            Args:
                progress:
                    Work done so far.
                total:
                    Total work, `None` when unknown.
                message:
                    What is being done, shown as the label of the bar.
            """
            # enq: the bar opens once, on the first report with a total
            if self.bar is None and total is not None:  # pragma: no cover
                bar = typer.progressbar(length=math.ceil(total), label=message, file=sys.stderr)
                self.bar = self.stack.enter_context(bar)
            # enq: tests report a total, so the bar is always open here
            if self.bar is not None:  # pragma: no branch
                # enq: tests give every report a message
                if message is not None:  # pragma: no branch
                    self.bar.label = message
                self.bar.update(round(progress) - self.bar.pos)


if climp.available.RICH:

    class Rich(Handler):
        """Draw Rich's progress bar on stderr, the default with argparse.

        The bar opens on the first report and pulses until a total is known.
        Unlike Typer's bar, it moves in fractions of a step. The message is its
        description.

        Info:
            Defined only when Rich is installed
            ([`climp.available.RICH`][]).

        Attributes:
            display:
                Rich's display of the command, shown from the first report.
            task:
                The bar on the display, `None` before the first report.
        """

        @typing.override
        def start(self) -> None:
            """Prepare Rich's display, before the command runs."""
            self.display = rich.progress.Progress(console=rich.console.Console(stderr=True))
            self.task: rich.progress.TaskID | None = None

        @typing.override
        def stop(self) -> None:
            """Stop the display if shown, after the command ran or raised."""
            # Rich ends even a display never shown with a new line off terminals
            if self.task is not None:
                self.display.stop()

        @typing.override
        def __call__(self, progress: float, total: float | None, message: str | None) -> None:
            """Open the bar on the first report, then move it to `progress`.

            Args:
                progress:
                    Work done so far.
                total:
                    Total work, `None` when unknown.
                message:
                    What is being done, shown as the description of the bar.
            """
            if self.task is None:
                self.display.start()
                self.task = self.display.add_task("", total=total)
            self.display.update(self.task, completed=progress, total=total, description=message)

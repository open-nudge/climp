# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Exceptions raised by `climp`.

Registration ([`climp.Registry.function`][]) raises
[`climp.exception.DocumentationError`][]s, so documentation problems surface
__as soon as the module defining the functions is imported__. CLI commands and
parameter markers raise [`climp.exception.InputError`][]s, media raises
[`climp.exception.MediaError`][]s.

Example:
```python
import climp

try:
    climp.Registry().function(lambda: None)
except climp.exception.DocumentationError as error:
    print(error)  # <lambda>: the docstring has no description
```
"""

from __future__ import annotations

import typing

if typing.TYPE_CHECKING:
    from collections.abc import Iterable

    import climp

# enq: classes share Error (N818) and problem words, see pynudger#66
# noqa-file: PYNUDGER43
# enq: errors pass their message to Exception.__init__, see pynudger#70
# noqa-file: PYNUDGER29


class ClimpError(Exception):
    """Base class of all `climp` errors."""


class DocumentationError(ClimpError):
    """Base class of errors about the documentation of a function."""


@typing.final
class MissingDescriptionError(DocumentationError):
    """Raised when the docstring has no description.

    Attributes:
        name:
            Qualified name of the registered function.

    Tip:
        Raised by [`climp.Registry.function`][] on registration,
        no need for explicit raising.

    The following would be an offending call:

    ```{.python notest}
    import climp

    # No docstring, so no description
    climp.Registry().function(lambda: None)
    ```
    """

    def __init__(self, name: str) -> None:
        """Initialize the error.

        Args:
            name:
                Qualified name of the registered function.
        """
        self.name = name
        self.message = f"{name}: the docstring has no description"
        super().__init__(self.message)


@typing.final
class DuplicateDescriptionError(DocumentationError):
    """Raised when the settings of a backend describe the function.

    Attributes:
        name:
            Qualified name of the registered function.
        backend:
            The backend whose settings describe it.
        setting:
            The setting duplicating the docstring: `help` of `typer`,
            `description` of `fastmcp`, either of `argparse`.

    Tip:
        Raised by [`climp.Registry.function`][] on registration,
        no need for explicit raising.

    The following would be an offending call:

    ```{.python notest}
    import climp


    # The docstring is the help of the command
    @climp.Registry().function(typer={"help": "Greet someone."})
    def greet() -> None:
        '''Greet someone.'''
    ```
    """

    def __init__(self, name: str, backend: climp.Backend, setting: str) -> None:
        """Initialize the error.

        Args:
            name:
                Qualified name of the registered function.
            backend:
                The backend whose settings describe it.
            setting:
                The setting duplicating the docstring.
        """
        self.name = name
        self.backend = backend
        self.setting = setting
        self.message = f"{name}: {backend}['{setting}'] duplicates the docstring"
        super().__init__(self.message)


@typing.final
class DuplicateNameError(DocumentationError):
    """Raised when the settings of a backend name the function.

    Attributes:
        name:
            Qualified name of the registered function.
        backend:
            The backend whose settings name it.

    Tip:
        Raised by [`climp.Registry.function`][] on registration,
        no need for explicit raising.

    The following would be an offending call:

    ```{.python notest}
    import climp


    # name of climp.Registry.function names the command and the tool
    @climp.Registry().function(fastmcp={"name": "hello"})
    def greet() -> None:
        '''Greet someone.'''
    ```
    """

    def __init__(self, name: str, backend: climp.Backend) -> None:
        """Initialize the error.

        Args:
            name:
                Qualified name of the registered function.
            backend:
                The backend whose settings name it.
        """
        self.name = name
        self.backend = backend
        self.message = f"{name}: {backend}['name'] belongs in name of climp.Registry.function"
        super().__init__(self.message)


@typing.final
class UndocumentedParameterError(DocumentationError):
    """Raised when parameters have no entry in the docstring.

    Attributes:
        name:
            Qualified name of the registered function.
        parameters:
            Names of the undocumented parameters.

    Tip:
        Raised by [`climp.Registry.function`][] on registration,
        no need for explicit raising.

    The following would be an offending call:

    ```{.python notest}
    import climp


    @climp.Registry().function
    def greet(name: str) -> None:  # name is undocumented
        '''Greet someone.'''
    ```
    """

    def __init__(self, name: str, parameters: Iterable[str]) -> None:
        """Initialize the error.

        Args:
            name:
                Qualified name of the registered function.
            parameters:
                Names of the undocumented parameters.
        """
        self.name = name
        self.parameters = tuple(parameters)
        self.message = f"{name}: undocumented parameters: {', '.join(self.parameters)}"
        super().__init__(self.message)


@typing.final
class UnknownParameterError(DocumentationError):
    """Raised when the docstring documents names that are not parameters.

    Attributes:
        name:
            Qualified name of the registered function.
        parameters:
            Documented names without a parameter.

    Tip:
        Raised by [`climp.Registry.function`][] on registration,
        no need for explicit raising.

    The following would be an offending call:

    ```{.python notest}
    import climp


    @climp.Registry().function
    def greet() -> None:
        '''Greet someone.

        :param name: Not a parameter.
        '''
    ```
    """

    def __init__(self, name: str, parameters: Iterable[str]) -> None:
        """Initialize the error.

        Args:
            name:
                Qualified name of the registered function.
            parameters:
                Documented names without a parameter.
        """
        self.name = name
        self.parameters = tuple(parameters)
        self.message = f"{name}: documented names that are not parameters: {', '.join(self.parameters)}"
        super().__init__(self.message)


@typing.final
# enq: "help" is the parameter help, pynudger reads it as "helper"
class DuplicateHelpError(DocumentationError):  # noqa: PYNUDGER9
    """Raised when `help` is in the settings of a `climp.cli.parameter` marker.

    Attributes:
        text:
            Help text found in the marker's settings.
        backend:
            The backend whose settings give it.

    Tip:
        Raised by [`climp.cli.parameter.Option`][] and
        [`climp.cli.parameter.Argument`][],
        no need for explicit raising.

    The following would be an offending call:

    ```{.python notest}
    import climp

    # The docstring entry of the parameter is its help
    climp.cli.parameter.Option("--name", typer={"help": "Who to greet."})
    ```
    """

    def __init__(self, text: str, backend: climp.Backend) -> None:
        """Initialize the error.

        Args:
            text:
                Help text found in the marker's settings.
            backend:
                The backend whose settings give it.
        """
        self.text = text
        self.backend = backend
        self.message = f"help '{text}' of {backend} belongs in the docstring entry of the parameter"
        super().__init__(self.message)


class InputError(ClimpError):
    """Base class of errors about input requested from the user."""


@typing.final
class RoundsExceededError(InputError):
    """Raised when a CLI command keeps asking for input.

    Attributes:
        name:
            Qualified name of the registered function.
        rounds:
            Number of rounds answered before giving up.

    Tip:
        Raised by the commands of [`climp.Registry.typer`][] and
        [`climp.Registry.argparse`][] given `rounds`, no need for
        explicit raising.

    The following would be an offending call:

    ```{.python notest}
    import climp


    @climp.Registry().function
    def forever() -> climp.elicitation.Required:
        '''Ask for input forever.'''
        # Answered or not, the function asks again
        return climp.elicitation.Required()
    ```

    attached with `registry.typer(app, rounds=10)`.
    """

    def __init__(self, name: str, rounds: int) -> None:
        """Initialize the error.

        Args:
            name:
                Qualified name of the registered function.
            rounds:
                Number of rounds answered before giving up.
        """
        self.name = name
        self.rounds = rounds
        self.message = f"{name}: still asking for input after {rounds} rounds"
        super().__init__(self.message)


@typing.final
class UnsupportedRequestError(InputError):
    """Raised when only an MCP client can answer the request of a CLI command.

    Attributes:
        key:
            Key of the request.

    Tip:
        Raised by [`climp.cli.elicitation.Handler`][] for
        [`climp.elicitation.FastMCP`][] requests (sampling, roots), no need
        for explicit raising. Return them only when
        `ctx.mode is climp.Mode.MCP`.

    The following would be an offending call, on the CLI:

    ```{.python notest}
    import mcp_types

    import climp

    request = mcp_types.ListRootsRequest()
    roots = climp.elicitation.FastMCP(key="roots", request=request)
    climp.cli.elicitation.Terminal()(roots)
    ```
    """

    def __init__(self, key: str) -> None:
        """Initialize the error.

        Args:
            key:
                Key of the request.
        """
        self.key = key
        self.message = f"request '{key}' can only be answered by an MCP client"
        super().__init__(self.message)


@typing.final
class UnsupportedPromptError(InputError):
    """Raised when the settings of a `climp.cli.parameter` marker give `prompt`.

    Attributes:
        backend:
            The backend whose settings give it.

    Tip:
        Raised by [`climp.cli.parameter.Option`][] and
        [`climp.cli.parameter.Argument`][],
        no need for explicit raising.

    The following would be an offending call:

    ```{.python notest}
    import climp

    # A missing value is asked for with climp.elicitation.Required
    climp.cli.parameter.Option("--nights", typer={"prompt": True})
    ```
    """

    def __init__(self, backend: climp.Backend) -> None:
        """Initialize the error.

        Args:
            backend:
                The backend whose settings give it.
        """
        self.backend = backend
        self.message = (
            f"prompt of {backend} is not supported, return climp.elicitation.Required to ask the user"
        )
        super().__init__(self.message)


class MediaError(ClimpError):
    """Base class of errors about media in the content of a result."""


class MediaSourceError(MediaError):
    """Base class of errors about the sources of media, `path` and `data`.

    Info:
        climp checks the sources at construction, so every backend fails at the
        same place. FastMCP's media needs exactly one source too.
    """


@typing.final
# enq: the name is the base's name plus the problem
class MediaSourceMissingError(MediaSourceError):  # noqa: PYNUDGER18
    """Raised when media gets neither `path` nor `data`.

    Attributes:
        kind:
            Name of the media class, for example `Image`.

    Tip:
        Raised by [`climp.media.Image`][], [`climp.media.Audio`][] and
        [`climp.media.File`][], no need for explicit raising.

    The following would be an offending call:

    ```{.python notest}
    import climp

    # An image needs one of path or data
    climp.media.Image()
    ```
    """

    def __init__(self, kind: str) -> None:
        """Initialize the error.

        Args:
            kind:
                Name of the media class, for example `Image`.
        """
        self.kind = kind
        self.message = f"{kind} needs one of path or data"
        super().__init__(self.message)


@typing.final
# enq: the name is the base's name plus the problem
class MediaSourceConflictingError(MediaSourceError):  # noqa: PYNUDGER18
    """Raised when media gets both `path` and `data`.

    Attributes:
        kind:
            Name of the media class, for example `Image`.

    Tip:
        Raised by [`climp.media.Image`][], [`climp.media.Audio`][] and
        [`climp.media.File`][], no need for explicit raising.

    The following would be an offending call:

    ```{.python notest}
    import pathlib

    import climp

    # An image comes from a path or from bytes, not both
    climp.media.Image(path=pathlib.Path("plot.png"), data=b"PNG")
    ```
    """

    def __init__(self, kind: str) -> None:
        """Initialize the error.

        Args:
            kind:
                Name of the media class, for example `Image`.
        """
        self.kind = kind
        self.message = f"{kind} needs only one of path or data, got both"
        super().__init__(self.message)


@typing.final
class MissingFormatError(MediaError):
    """Raised when media given as bytes has no format and no default.

    Attributes:
        kind:
            Name of the media class, for example `File`.

    Info:
        The format is the MIME subtype on MCP and the suffix of the saved file
        on the CLI. A path tells it with its suffix, bytes cannot. `Image` and
        `Audio` default to `png` and `wav`.

    Tip:
        Raised by [`climp.media.File`][], no need for explicit raising. Other
        kinds fill the format from [`climp.media.Binary.default_format`][].

    The following would be an offending call:

    ```{.python notest}
    import climp

    # A file of any kind needs its format, for example format="csv"
    climp.media.File(data=b"a,b")
    ```
    """

    def __init__(self, kind: str) -> None:
        """Initialize the error.

        Args:
            kind:
                Name of the media class, for example `File`.
        """
        self.kind = kind
        self.message = f"{kind} given as data needs its format"
        super().__init__(self.message)

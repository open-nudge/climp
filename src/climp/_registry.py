# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Registry of documented functions for Typer, argparse, and FastMCP."""

from __future__ import annotations

import dataclasses
import inspect
import types
import typing

import griffe

import climp.available
import climp.cli
import climp.exception

from climp import _backend, _context
from climp.cli._configuration import Configuration

if typing.TYPE_CHECKING:
    import argparse

    from collections.abc import Callable

    import fastmcp
    import typer

# enq: most lines are docstrings, with an example of each public method
# noqa-file: PYNUDGER32

type Settings = dict[str, typing.Any]
"""Keyword arguments passed through to a backend."""

type Documentation = dict[str, str]
"""Help of the documented parameters by name."""


class Registry:
    """Functions registered once, attached to CLIs and FastMCP servers.

    Each registry keeps its own functions and groups
    ([`climp.Registry.group`][]). Nothing is global.

    Example:
    ```python
    import climp

    registry = climp.Registry()


    # Without settings, no parentheses
    @registry.function
    def greet() -> str:
        '''Greet the user.'''
        return "Hello"


    # Called only to pass settings to the backends
    @registry.function(
        typer={"rich_help_panel": "Polite"},
        fastmcp={"annotations": {"readOnlyHint": True}},
    )
    def leave() -> str:
        '''Say goodbye.'''
        return "Bye"
    ```

    Tip:
        `@registry.function()` without settings is the same as
        `@registry.function`.
    """

    def __init__(self) -> None:
        """Create an empty registry."""
        self._group = Group()

    def group(self, name: str, description: str) -> Registry:
        """Create a group of commands and tools, attached with this registry.

        A function of the group runs as `name command` on the command line and
        is the tool `name-command` on FastMCP. Groups can nest:

        ```python
        import argparse

        import climp

        registry = climp.Registry()
        add = registry.group("add", "Add things.")


        @add.function
        def user() -> str:
            '''Add a user.'''
            return "Added"


        parser = registry.argparse(argparse.ArgumentParser(prog="admin"))
        arguments = parser.parse_args(["add", "user"])
        arguments.func(arguments)  # prints Added
        ```

        Tip:
            Without `name` of [`climp.Registry.function`][], a function has
            a default which is `<group>-<function-name>`, e.g. `add-user`
            above.

        Args:
            name:
                Name of the group's command, and the first part of its tools'
                names. Can be used in case of naming conflicts, but we advise
                to limit its usage and to rely on defaults.
            description:
                Help of the group's command.

        Returns:
            A new registry for the functions and groups of the group.
        """
        registry = Registry()
        registry._group = Group(name, description)
        self._group.groups.append(registry._group)
        return registry

    @typing.overload
    def function[Decorated: Callable[..., typing.Any]](self, function: Decorated) -> Decorated:
        """Register `function` (bare decorator).

        Args:
            function:
                Function to register.

        Returns:
            `function` unchanged.
        """

    @typing.overload
    def function[Decorated: Callable[..., typing.Any]](
        self,
        function: None = None,
        *,
        name: str | None = None,
        fastmcp: Settings | None = None,
        typer: Settings | None = None,
        argparse: Settings | None = None,
    ) -> Callable[[Decorated], Decorated]:
        """Register a function with a name or settings (called decorator).

        Args:
            function:
                Always `None` in this form.
            name:
                Name of the command and the tool, `None` for the function's.
            fastmcp:
                Keyword arguments of `fastmcp.tools.FunctionTool.from_function`.
            typer:
                Keyword arguments of `Typer.command`.
            argparse:
                Keyword arguments of `add_parser` of the subcommand.

        Returns:
            Decorator registering the function.
        """

    def function[Decorated: Callable[..., typing.Any]](
        self,
        function: Decorated | None = None,
        *,
        name: str | None = None,
        fastmcp: Settings | None = None,
        typer: Settings | None = None,
        argparse: Settings | None = None,
    ) -> Decorated | Callable[[Decorated], Decorated]:
        """Register a function, as a bare or a called decorator.

        The docstring is the only documentation. The text before the first
        section describes the command and the tool, the parameter entries
        describe the parameters. An entry for the `climp.Context` parameter is
        optional and never shown.

        The command is named after the function: `list_all` runs as `list-all`.
        The tool has the same name, after the names of its groups
        ([`climp.Registry.group`][]) joined by `-`.

        Args:
            function:
                Function to register (bare decorator).
            name:
                Name of the command and the tool, `None` for the function's.
                For example `"user"` for `add_user` in the group `add`. The
                only way to rename: `name` in the settings of a backend raises
                [`climp.exception.DuplicateNameError`][].
            fastmcp:
                Keyword arguments of `fastmcp.tools.FunctionTool.from_function`,
                for example `{"annotations": {"readOnlyHint": True}}`.
            typer:
                Keyword arguments of `Typer.command`, for example
                `{"rich_help_panel": "Math"}`.
            argparse:
                Keyword arguments of `add_parser` of the subcommand, for example
                `{"aliases": ["plus"]}`.

        Returns:
            `function` unchanged, or a decorator when `function` is `None`.

        Raises:
            climp.exception.DocumentationError:
                If the docstring or the settings break the documentation rules.
                Each rule has its own subclass.
        """

        def register(target: Decorated) -> Decorated:
            """Check the documentation of `target` and store it.

            Args:
                target:
                    Function to register.

            Returns:
                `target` unchanged.
            """
            self._group.functions.append(Function(target, name, fastmcp, typer, argparse))
            return target

        return register if function is None else register(function)

    # enq: the settings of a CLI are given one by one, not as an object
    def argparse(  # noqa: PLR0913, PLR0917
        self,
        parser: argparse.ArgumentParser,
        output: climp.cli.output.Handler | None = None,
        exception: climp.cli.exception.Handler | None = None,
        progress: climp.cli.progress.Handler | None = None,
        elicitation: climp.cli.elicitation.Handler | None = None,
        rounds: int | None = None,
        **argparse_kwargs: typing.Any,
    ) -> argparse.ArgumentParser:
        """Add every registered function to `parser` as a subcommand.

        Run the parsed subcommand through its `func` default, as in argparse's
        documentation. An error exits with code 1:

        ```python
        import argparse

        import climp

        registry = climp.Registry()


        @registry.function
        def greet() -> str:
            '''Greet the user.'''
            return "Hello"


        parser = registry.argparse(argparse.ArgumentParser(prog="hello"))
        arguments = parser.parse_args(["greet"])
        arguments.func(arguments)  # prints Hello
        ```

        Warning:
            __climp adds the subcommands__, and argparse allows one set per
            parser. No registered function can have a parameter with the name
            `function_name` sets (`func`).

        Each group gets a subcommand with its own subcommands, added with the
        same keyword arguments, except `prog`.

        Tip:
            Pass `parser_class` to configure every subcommand. For example
            `functools.partial(argparse.ArgumentParser,
            formatter_class=argparse.ArgumentDefaultsHelpFormatter)` shows
            the default values in the help.

        Args:
            parser:
                argparse parser.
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
            **argparse_kwargs:
                Keyword arguments of `add_subparsers`, for example `title`.
                climp sets two of them: `metavar="COMMAND"` (`None` lists
                the names of the subcommands) and `required=True` (with
                `False`, a missing subcommand leaves no function to run).
                `function_name` renames the parsed default holding the
                function to run (`func`, as in argparse's documentation).

        Returns:
            `parser`.
        """
        configuration = Configuration(
            _context.Backend.ARGPARSE, output, exception, progress, elicitation, rounds
        )
        return _backend.argparse.register(self._group, parser, configuration, **argparse_kwargs)

    if climp.available.TYPER:
        # enq: the settings of a CLI are given one by one, not as an object
        def typer(  # noqa: PLR0913, PLR0917
            self,
            app: typer.Typer,
            output: climp.cli.output.Handler | None = None,
            exception: climp.cli.exception.Handler | None = None,
            progress: climp.cli.progress.Handler | None = None,
            elicitation: climp.cli.elicitation.Handler | None = None,
            rounds: int | None = None,
            **typer_kwargs: typing.Any,
        ) -> typer.Typer:
            """Add every registered function to `app` as a command.

            For example `hello.py`:

            ```python
            import typer

            import climp

            registry = climp.Registry()


            @registry.function
            def greet() -> str:
                '''Greet the user.'''
                return "Hello"


            app = registry.typer(typer.Typer())

            if __name__ == "__main__":
                app()
            ```

            run from the terminal:

            ```sh
            > python hello.py
            Hello
            ```

            Info:
                Defined only when Typer is installed
                ([`climp.available.TYPER`][]).

            Tip:
                Typer runs a lone command without its name. With more commands,
                name one: `python hello.py greet`.

            Each group gets an app of its own, added with `app.add_typer`.

            Args:
                app:
                    Typer application.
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
                **typer_kwargs:
                    Keyword arguments of `Typer.command` for every command, for
                    example `no_args_is_help`. The `typer` settings of a
                    function override them. The help always comes from the
                    docstring.

            Returns:
                `app`.
            """
            configuration = Configuration(
                _context.Backend.TYPER, output, exception, progress, elicitation, rounds
            )
            return _backend.typer.register(self._group, app, configuration, **typer_kwargs)

    if climp.available.FASTMCP:

        def fastmcp(self, server: fastmcp.FastMCP) -> fastmcp.FastMCP:
            """Add every registered function to `server` as a tool.

            A tool is named after its command, with the names of its groups
            before it, joined by `-`. Here an in-memory client calls the tool.
            `server.run()` serves it to other clients:

            ```python
            import asyncio

            import fastmcp

            import climp

            registry = climp.Registry()


            @registry.function
            def greet() -> str:
                '''Greet the user.'''
                return "Hello"


            server = registry.fastmcp(fastmcp.FastMCP("hello"))


            async def main() -> None:
                async with fastmcp.Client(server) as client:
                    result = await client.call_tool("greet")
                    print(result.data)  # prints Hello


            asyncio.run(main())
            ```

            Info:
                Defined only when FastMCP is installed
                ([`climp.available.FASTMCP`][]).

            Args:
                server:
                    FastMCP server.

            Returns:
                `server`.
            """
            return _backend.fastmcp.register(self._group, server)


@dataclasses.dataclass
class Group:
    """Functions and the groups nested under them.

    Info:
        Implementation detail: filled by [`climp.Registry`][], read by the
        backends.

    Attributes:
        name:
            Name of the group's command, empty for a registry's own group.
        description:
            Help of the group's command, empty for a registry's own group.
        functions:
            Functions of the group.
        groups:
            Groups nested in the group.
    """

    name: str = ""
    description: str = ""
    functions: list[Function] = dataclasses.field(default_factory=list)
    groups: list[Group] = dataclasses.field(default_factory=list)


class Function:
    """Registered function with its documentation and backend settings.

    Info:
        Implementation detail: created by [`climp.Registry.function`][], read by
        the backends.

    Attributes:
        callback:
            The registered function, unchanged.
        fastmcp:
            Keyword arguments of `fastmcp.tools.FunctionTool.from_function`, or
            `None`.
        typer:
            Keyword arguments of `Typer.command`, or `None`.
        argparse:
            Keyword arguments of `add_parser` of the subcommand, or `None`.
        name:
            Qualified name of the function.
        command:
            Name of the command: the given name, otherwise the function's
            name in lowercase, with `-` for `_`.
        description:
            Docstring text before the first section.
        signature:
            Signature of the function, with evaluated annotations.
        context:
            Name of the parameter annotated `climp.Context`, or `None`.
        parameters:
            Parameters of the function by name, without the context.
        documentation:
            Help of each documented parameter, by name.
        markers:
            [`climp.cli.parameter`][] marker of each parameter, by name. Without
            a marker, a parameter with a default value is an option, any other
            an argument (as in Typer).
    """

    def __init__(
        self,
        function: Callable[..., typing.Any],
        command: str | None,
        fastmcp: Settings | None,
        typer: Settings | None,
        argparse: Settings | None,
    ) -> None:
        """Read and check the documentation, its style inferred by griffe.

        Evaluates the annotations, so the names they use must exist at
        registration.

        Args:
            function:
                Function to register.
            command:
                Name of the command, `None` for the function's name.
            fastmcp:
                Keyword arguments of `fastmcp.tools.FunctionTool.from_function`,
                or `None`.
            typer:
                Keyword arguments of `Typer.command`, or `None`.
            argparse:
                Keyword arguments of `add_parser` of the subcommand, or `None`.
        """
        # enq: names the function, see open-nudge/pynudger#70
        self.name = function.__qualname__  # noqa: PYNUDGER29
        _check(self.name, _context.Backend.FASTMCP, fastmcp, "description")
        _check(self.name, _context.Backend.TYPER, typer, "help")
        _check(self.name, _context.Backend.ARGPARSE, argparse, "help", "description")
        self.callback = function
        # enq: named after the function as with Typer, see pynudger#70
        self.command = command or function.__name__.lower().replace("_", "-")  # noqa: PYNUDGER29
        self.fastmcp = fastmcp
        self.typer = typer
        self.argparse = argparse

        # from __future__ import annotations turns annotations into strings,
        # eval_str evaluates them
        self.signature = inspect.signature(function, eval_str=True)
        # enq: the first parameter annotated climp.Context, None without one
        self.context = next(  # noqa: PYNUDGER27
            (key for key, value in self.signature.parameters.items() if value.annotation is climp.Context),
            None,
        )
        self.parameters = {
            key: value for key, value in self.signature.parameters.items() if key != self.context
        }
        self.description, self.documentation = _docstring(function)
        _verify(self)
        self.markers = {key: _marker(value) for key, value in self.parameters.items()}

    def prepare(self, arguments: dict[str, typing.Any], context: climp.Context) -> None:
        """Pass the context to the parameter annotated with it.

        Every backend calls this before the function.

        Args:
            arguments:
                Keyword arguments of the call, updated in place.
            context:
                Context of the call.
        """
        if self.context is not None:
            arguments[self.context] = context


def union(annotation: typing.Any) -> tuple[typing.Any, ...]:
    """Split a union into its members, with `type` aliases resolved.

    Args:
        annotation:
            Evaluated annotation.

    Returns:
        Members of the union, or the annotation alone.
    """
    # enq: tests annotate parameters with plain types, never aliases
    if isinstance(annotation, typing.TypeAliasType):  # pragma: no cover
        # enq: the aliased type, see open-nudge/pynudger#70
        return union(annotation.__value__)  # noqa: PYNUDGER29
    if typing.get_origin(annotation) in {typing.Union, types.UnionType}:
        return tuple(member for argument in typing.get_args(annotation) for member in union(argument))
    return (annotation,)


def kind(annotation: typing.Any) -> typing.Any:
    """Read the type of a parameter's values.

    Args:
        annotation:
            Evaluated annotation of the parameter.

    Returns:
        First member of the union that is not `None`, without `Annotated`
        metadata.
    """
    # enq: tests annotate with plain types, only the README has a marker
    if typing.get_origin(annotation) is typing.Annotated:  # pragma: no cover
        return kind(typing.get_args(annotation)[0])
    [first, *_] = [member for member in union(annotation) if member is not types.NoneType]
    return first


def annotate[Wrapper: Callable[..., typing.Any]](function: Wrapper, signature: inspect.Signature) -> Wrapper:
    """Give a wrapper the signature its framework should read.

    Typer and FastMCP read the signature and the evaluated annotations
    (`typing.get_type_hints`). `functools.wraps` copies the annotations of the
    wrapped function, so this replaces both.

    Args:
        function:
            Wrapper of a registered function.
        signature:
            Signature the framework should see.

    Returns:
        `function` with its signature and annotations replaced.
    """
    # enq: frameworks read the signature (typeshed lacks it), see pynudger#70
    function.__signature__ = signature  # noqa: PYNUDGER29  # pyrefly: ignore[missing-attribute]
    annotations = {parameter.name: parameter.annotation for parameter in signature.parameters.values()}
    # enq: the frameworks read the annotations too, see pynudger#70
    function.__annotations__ = annotations | {"return": signature.return_annotation}  # noqa: PYNUDGER29
    return function


def merge(own: Settings, given: Settings | None) -> Settings:
    """Merge the user's keyword arguments of a backend over climp's.

    Args:
        own:
            Keyword arguments of climp, for example the docstring's help.
        given:
            Keyword arguments of the user, or `None`.

    Returns:
        `own` updated with `given`.
    """
    return own if given is None else own | given


def _check(name: str, backend: climp.Backend, settings: Settings | None, *keys: str) -> None:
    """Check that no setting of a backend names or describes the function.

    Args:
        name:
            Qualified name of the registered function.
        backend:
            Backend taking the settings.
        settings:
            Keyword arguments of the backend, or `None`.
        *keys:
            Settings that would describe the function.

    Raises:
        climp.exception.DuplicateNameError:
            If the settings contain `name`.
        climp.exception.DuplicateDescriptionError:
            If the settings contain any of `keys`.
    """
    if settings is not None and "name" in settings:
        raise climp.exception.DuplicateNameError(name, backend)
    for key in keys:
        if settings is not None and key in settings:
            raise climp.exception.DuplicateDescriptionError(name, backend, key)


def _docstring(function: Callable[..., typing.Any]) -> tuple[str, Documentation]:
    """Parse the docstring of a function, its style inferred by griffe.

    Args:
        function:
            Function to register.

    Returns:
        The description (empty without one) and the help of the parameters.
    """
    # griffe warns on stderr about types the docstring leaves to annotations
    with griffe.logger.disable():
        parsed = griffe.Docstring(inspect.getdoc(function) or "", parser="auto").parsed
    # Reversed, so the first section of each kind wins
    sections = {section.kind: section.value for section in reversed(parsed)}
    description = sections.get(griffe.DocstringSectionKind.text, "")
    parameters = sections.get(griffe.DocstringSectionKind.parameters, ())
    return description, {entry.name: entry.description.strip() for entry in parameters}


def _verify(function: Function) -> None:
    """Check the docstring against the signature.

    Args:
        function:
            Function to register.

    Raises:
        climp.exception.MissingDescriptionError:
            If the docstring has no description.
        climp.exception.UndocumentedParameterError:
            If parameters other than the context have no docstring entry.
        climp.exception.UnknownParameterError:
            If the docstring documents names that are not parameters.
    """
    if not function.description:
        raise climp.exception.MissingDescriptionError(function.name)
    if undocumented := function.parameters.keys() - function.documentation.keys():
        raise climp.exception.UndocumentedParameterError(function.name, sorted(undocumented))
    if unknown := function.documentation.keys() - function.signature.parameters.keys():
        raise climp.exception.UnknownParameterError(function.name, sorted(unknown))


def _marker(parameter: inspect.Parameter) -> climp.cli.parameter.Parameter:
    """Read the marker of a parameter, or pick one as Typer does.

    Args:
        parameter:
            Parameter of the registered function.

    Returns:
        First `climp.cli.parameter` marker of the `Annotated` metadata. Without
        one, an option for a parameter with a default value, otherwise an
        argument.
    """
    annotated = typing.get_origin(parameter.annotation) is typing.Annotated
    metadata = typing.get_args(parameter.annotation)[1:] if annotated else ()
    empty = parameter.default is parameter.empty
    default = climp.cli.parameter.Argument() if empty else climp.cli.parameter.Option()
    # enq: the first marker of the metadata, the default without one
    return next((marker for marker in metadata if isinstance(marker, climp.cli.parameter.Parameter)), default)  # noqa: PYNUDGER27

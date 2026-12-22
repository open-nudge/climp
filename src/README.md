<!--
SPDX-FileCopyrightText: © 2025, 2026 open-nudge <https://github.com/open-nudge>
SPDX-FileContributor: szymonmaszke <github@maszke.co>

SPDX-License-Identifier: Apache-2.0
-->

# Developer documentation

## General

For the public-facing documentation, see the
[project's documentation](https://open-nudge.github.io/climp).

Read on for developer-specific documentation.

## Internal documentation

`available.py` holds a flag per optional dependency. A definition that needs
an extra sits behind its flag, and `tests/test_available.py` runs the modules
with each flag off.

Core types are plain data, and each backend translates them to its framework.
Typer and argparse share the `_backend/_cli` runner, which calls the
`climp/cli/` handlers. `_backend/fastmcp/` alone knows the Model Context
Protocol (MCP).

Every module starts with its entry points and public classes. Definitions
behind an `available` flag come next, helpers last. Private bases stay before
their subclasses.

- `climp/available.py` - `TYPER`, `FASTMCP` and `RICH`, the flags of the extras
- `climp/exception.py` - `ClimpError` with three families:
    `DocumentationError`, `InputError` and `MediaError`
- `climp/_registry.py` - `Registry`, `Group` (the functions and nested groups
    a registry attaches) and `Function`, a registered function with its parsed
    docstring:
    - evaluates the annotations and checks the docstring at registration, so
        mistakes surface on import
    - `annotate` sets `__signature__` __and__ `__annotations__` of a wrapper,
        since the frameworks read both
    - `Function.command` names the command. A tool's name is the command
        after its groups' names, joined by `-`
- `climp/_result.py` - `Result`, with the fields of FastMCP's `ToolResult`
- `climp/_context.py` - `Context`, `State` and `Capabilities`:
    - `Context` is mutable, the CLI updates it between rounds
    - `State` keeps the answers private, `response(request)` reads them
- `climp/elicitation.py` - requests and answers, modeled on MCP:
    - `Form` and `URL` work on every backend
    - `FastMCP` passes MCP-only requests (sampling, roots) through
- `climp/media.py` - `Image`, `Audio` and `File` (a path or bytes), `Link`
- `climp/cli/_configuration.py` - `Configuration`, the arguments of
    `Registry.typer` and `Registry.argparse` with the defaults filled in
- `climp/cli/parameter.py` - `Option` and `Argument` markers. They reject two
    settings:
    - `help`, which the docstring gives
    - `prompt`, which `climp.elicitation` replaces
- `climp/cli/` handlers - a module per kind, with a `Handler` base, built-in
    classes and `default(backend)`:
    - `output.py` - `Print`
    - `media.py` - `Save` writes bytes to numbered files. Each `Save` has its
        own folder, so commands never overwrite each other
    - `exception.py` - `Print` (the default), `Message` and `Raise`
    - `progress.py` - `Typer` (the Typer default), `Rich` (the argparse
        default) and `Ascii` (argparse without Rich)
    - `elicitation.py` - `Typer` (the Typer default) and `Terminal` (the
        argparse default)
- `climp/_backend/__init__.py` - imports the installed backends, each with one
    entry point, `register`
- `climp/_backend/_cli.py` - runs a function as a command:
    - calls it round by round, until it returns no `Required`
    - tells the backend to exit with code 1 on `is_error` or an exception
    - lets the backend's own exceptions through (Typer's exits)
- `climp/_backend/typer.py` - a command per function:
    - annotates the `climp.Context` parameter as `typer.Context` and
        replaces Typer's context with its own in the call
    - the settings of a function override those of `Registry.typer`
    - a group becomes an app of its own, added with `add_typer`
- `climp/_backend/argparse.py` - a subcommand per function:
    - stores the function to run as `func` (`function_name`)
    - maps `bool`, `Literal`, `Enum` and `list` to settings of argparse, which
        the markers override
    - a group becomes a subcommand with its own subcommands, added with the
        same settings except `prog`, which argparse recomputes
- `climp/_backend/fastmcp/` - a tool per function. `from_climp` converts a
    value to its FastMCP or MCP type, `to_climp` reads it back:
    - `_fastmcp` - `register`
    - `function` - wraps a function. A sync function gets a sync wrapper, which
        FastMCP runs in a thread
    - `schema` - reads `Result[T]` as `T` for the output schema
    - `context` - the client's capabilities and answers. Earlier answers and
        the `value` travel through the client as request state
    - `result`, `media` and `elicitation` - one kind of value each

No wrapper adds a parameter. FastMCP gives its context through
`get_context()`, Typer through the function's own `climp.Context` parameter.

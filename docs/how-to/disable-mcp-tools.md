<!--
SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
SPDX-FileContributor: szymonmaszke <github@maszke.co>

SPDX-License-Identifier: Apache-2.0
-->

# Disable MCP tools from the command line

Let the person who starts your Model Context Protocol (MCP) server select the
functions it exposes. `climp` needs no setting for it: `climp.Registry.fastmcp`
returns FastMCP's own server. Its `disable` method hides tools from clients and
rejects calls to them.

## With argparse

Save the program as `my_program.py`:

```python
import argparse
import asyncio

import fastmcp

import climp

registry = climp.Registry()


@registry.function
def add(a: int, b: int) -> int:
    """Add two numbers.

    Args:
        a: First number.
        b: Second number.
    """
    return a + b


@registry.function
def sub(a: int, b: int) -> int:
    """Subtract two numbers.

    Args:
        a: First number.
        b: Second number.
    """
    return a - b


server = registry.fastmcp(fastmcp.FastMCP("calculator"))


def mcp(arguments: argparse.Namespace) -> None:
    """Serve the tools left enabled."""
    server.disable(names=set(arguments.disable)).run()


def main() -> None:
    """Run a function or serve all of them."""
    parser = argparse.ArgumentParser()
    modes = parser.add_subparsers(required=True)
    registry.argparse(modes.add_parser("cli", help="Run a function"))

    serve = modes.add_parser("mcp", help="Serve the functions as MCP tools")
    tools = [tool.name for tool in asyncio.run(server.list_tools())]
    serve.add_argument(
        "--disable", nargs="+", choices=tools, default=[], help="Tools to disable"
    )
    serve.set_defaults(func=mcp)

    arguments = parser.parse_args()
    arguments.func(arguments)


if __name__ == "__main__":
    main()
```

Serve only `add`, or run a function as a command:

```sh
> python my_program.py mcp --disable sub
> python my_program.py cli sub 3 2
1
```

To disable more tools, list them after the flag: `--disable add sub`.

> [!WARNING]
> Keep `choices`. FastMCP ignores unknown names, so a misspelled one leaves
> its tool exposed.

> [!NOTE]
> argparse allows one set of subcommands per parser, and `climp` adds its own.
> That is why the functions need a separate `cli` subcommand.

## With Typer

The functions stay at the top level, next to the `mcp` command:

```python
import asyncio
from typing import Annotated

import fastmcp
import typer

import climp

registry = climp.Registry()


@registry.function
def add(a: int, b: int) -> int:
    """Add two numbers.

    Args:
        a: First number.
        b: Second number.
    """
    return a + b


@registry.function
def sub(a: int, b: int) -> int:
    """Subtract two numbers.

    Args:
        a: First number.
        b: Second number.
    """
    return a - b


server = registry.fastmcp(fastmcp.FastMCP("calculator"))
app = registry.typer(typer.Typer())


@app.command()
def mcp(
    disable: Annotated[list[str], typer.Option(help="Tool to disable")] = [],
) -> None:
    """Serve the functions as MCP tools."""
    tools = {tool.name for tool in asyncio.run(server.list_tools())}
    if unknown := set(disable) - tools:
        raise typer.BadParameter(f"Unknown tools: {', '.join(sorted(unknown))}")
    server.disable(names=set(disable)).run()


if __name__ == "__main__":
    app()
```

```sh
> python my_program.py mcp --disable sub
> python my_program.py sub 3 2
1
```

To disable more tools, repeat the flag: `--disable add --disable sub`. The
command checks the names itself, as `choices` does in argparse.

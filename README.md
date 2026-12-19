<!--
SPDX-FileCopyrightText: © 2025, 2026 open-nudge <https://github.com/open-nudge>
SPDX-FileContributor: szymonmaszke <github@maszke.co>

SPDX-License-Identifier: Apache-2.0
-->

# climp

<!-- mkdocs remove start -->

<!-- enq: concise banner copy and link labels intentionally bypass prose rules -->

<!-- vale off -->

<!-- enq: badge markup contains generated URLs that cannot fit the line limit -->

<!-- pyml disable-num-lines 30 line-length-->

<p align="center">
    <em>Create Python CLI subcommands and MCP tools from a single function.</em>
</p>

<div align="center">

<a href="https://pypi.org/project/climp">![PyPI - Python Version](https://img.shields.io/pypi/v/climp?style=for-the-badge&label=release&labelColor=grey&color=blue)
</a>
<a href="https://pypi.org/project/climp">![Python Version from PEP 621 TOML](https://img.shields.io/python/required-version-toml?tomlFilePath=https%3A%2F%2Fraw.githubusercontent.com%2Fopen-nudge%2Fclimp%2Fmain%2Fpyproject.toml&style=for-the-badge&label=python&labelColor=grey&color=blue)
</a>
<a href="https://opensource.org/licenses/Apache-2.0">![License](https://img.shields.io/badge/License-Apache_2.0-blue?style=for-the-badge)
</a>
<a>![Coverage Hardcoded](https://img.shields.io/badge/coverage-100%25-green?style=for-the-badge)
</a>
<a href="https://scorecard.dev/viewer/?uri=github.com/open-nudge/climp">![OSSF-Scorecard Score](https://img.shields.io/ossf-scorecard/github.com/open-nudge/climp?style=for-the-badge&label=OSSF)
</a>

</div>

<p align="center">
✨ <a href="#features">Features</a>
🚀 <a href="#quick-start">Quick start</a>
📚 <a href="https://open-nudge.github.io/climp">Documentation</a>
🤝 <a href="#contribute">Contribute</a>
👍 <a href="https://github.com/open-nudge/climp/blob/main/ADOPTERS.md">Adopters</a>
📜 <a href="#legal">Legal</a>
</p>
<!-- enq: prose checking resumes after the intentionally concise banner -->
<!-- vale on -->

______________________________________________________________________

<!-- mkdocs remove end -->

## Features

__climp__ turns one typed, documented Python function into a CLI command and
a Model Context Protocol (MCP) tool:

- __Write one function__: get a [Typer](https://typer.tiangolo.com) command,
    an [argparse](https://docs.python.org/3/library/argparse.html) subcommand
    and a [FastMCP](https://gofastmcp.com) tool.
- __Attach in one line__: `registry.fastmcp(fastmcp.FastMCP("server"))` adds
    every function as a tool. `registry.argparse(argparse.ArgumentParser())`
    adds every function as a subcommand.
- __Group commands__: `registry.group("add", "Add things.")` gives the
    command `add user` and the tool `add-user`.
- __Document in one place__: the docstring (Google, NumPy or Sphinx style)
    provides every description and parameter help.
- __Go beyond text__: return images, audio, files and links, or ask the
    user for input, through one interface.
- __Install what you use__: `typer`, `fastmcp` and `rich` are optional
    extras. __climp works without them__.

## Quick start

### Installation

> [!TIP]
> You can use your favorite package manager
> (such as [`uv`](https://github.com/astral-sh/uv),
> [`hatch`](https://github.com/pypa/hatch)
> or [`pdm`](https://github.com/pdm-project/pdm))
> instead of `pip`.

```sh
> pip install "climp[all]" # or choose subset like fastmcp
```

### Usage

Register functions in a `climp.Registry`, then attach it to an argparse
parser, a Typer app or a FastMCP server. Save this as `my_program.py`:

```python
import argparse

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


server = registry.fastmcp(fastmcp.FastMCP("calculator"))


# Registered after the server got its tools, so only the CLI has it
@registry.function
def mcp() -> None:
    """Start the MCP server."""
    server.run()


parser = registry.argparse(argparse.ArgumentParser())

if __name__ == "__main__":
    args = parser.parse_args()
    args.func(args)
```

Run the function as a command, or serve it as an MCP tool:

```sh
> python my_program.py add 1 2
3
> python my_program.py mcp # starts the MCP server with the tool add
```

### Examples

<details>
  <summary><b><big>Short</big></b> (click me)</summary>
&nbsp;

Name the flags with `climp.cli.parameter.Option`, and pass settings straight
to Typer or argparse:

```python
import argparse
from typing import Annotated

import typer

import climp

registry = climp.Registry()


@registry.function(typer={"rich_help_panel": "Math"}, argparse={"epilog": "Math"})
def scale(
    value: float,
    factor: Annotated[float, climp.cli.parameter.Option("--factor", "-f")] = 2.0,
) -> float:
    """Multiply a value.

    Args:
        value: Value to multiply.
        factor: Multiplier.
    """
    return value * factor


app = registry.typer(typer.Typer())
parser = registry.argparse(argparse.ArgumentParser())
args = parser.parse_args(["scale", "3", "-f", "4"])
args.func(args)  # Prints 12.0
```

</details>

<details>
  <summary><b><big>Groups</big></b> (click me)</summary>
&nbsp;

Group commands with `registry.group`. The function `user` in the group `add`
runs as `add user` on the command line and is the tool `add-user` on MCP:

```python
import argparse

import fastmcp

import climp

registry = climp.Registry()
add = registry.group("add", "Add things.")
remove = registry.group("remove", "Remove things.")


@add.function
def user(name: str) -> str:
    """Add a user.

    Args:
        name: Name of the user.
    """
    return f"Added {name}"


# user is taken by the function of add user, name= names this command
@remove.function(name="user")
def remove_user(name: str) -> str:
    """Remove a user.

    Args:
        name: Name of the user.
    """
    return f"Removed {name}"


server = registry.fastmcp(fastmcp.FastMCP("users"))  # add-user, remove-user
parser = registry.argparse(argparse.ArgumentParser())
args = parser.parse_args(["remove", "user", "Ada"])
args.func(args)  # Prints Removed Ada
```

Pass `name` only for a naming conflict, as here: the function of `add user`
already has the name `user`. Without `name`, `remove_user` would run as
`remove remove-user` and be the tool `remove-remove-user`. Otherwise rely on
the default names.

</details>

<details>
  <summary><b><big>Common</big></b> (click me)</summary>
&nbsp;

Return `climp.Result` with text and structured content. The CLI prints the
text, MCP clients get both and the output schema of `Sum`:

```python
import dataclasses

import fastmcp
import typer

import climp


@dataclasses.dataclass
class Sum:
    value: int


registry = climp.Registry()


@registry.function(fastmcp={"annotations": {"readOnlyHint": True}})
def add(a: int, b: int) -> climp.Result[Sum]:
    """Add two non-negative numbers.

    Args:
        a: First number.
        b: Second number.
    """
    if min(a, b) < 0:
        return climp.Result(content="Negative input", is_error=True)
    return climp.Result(content=f"{a + b}", structured_content=Sum(a + b))


app = registry.typer(typer.Typer())
server = registry.fastmcp(fastmcp.FastMCP("calculator"))
```

</details>

<details>
  <summary><b><big>Interactive</big></b> (click me)</summary>
&nbsp;

Annotate a parameter with `climp.Context` to ask the user for input. The CLI
prompts, an MCP client answers an elicitation. Then the function runs again
with the answers:

```python
import typer

import climp

registry = climp.Registry()


@registry.function
def book(
    ctx: climp.Context,
    city: str,
    nights: int,
) -> climp.Result[None] | climp.elicitation.Required:
    """Book a hotel.

    Args:
        city: City to book in.
        nights: How many nights to stay.
    """
    confirm = climp.elicitation.Form(
        key="confirm", message=f"Book {nights} nights in {city}?", response_type=bool
    )
    match ctx.state.response(confirm):
        case None:
            return climp.elicitation.Required(confirm)
        case climp.elicitation.Result(action="accept", data=True):
            return climp.Result(content=f"Booked {nights} nights in {city}")
        case _:
            return climp.Result(content="Cancelled", is_error=True)


app = registry.typer(typer.Typer())

if __name__ == "__main__":
    app()
```

```sh
> python my_program.py Paris 2
Book 2 nights in Paris? [y/N]: y
Booked 2 nights in Paris
```

</details>

<details>
  <summary><b><big>Advanced</big></b> (click me)</summary>
&nbsp;

Handle CLI exceptions your way, and attach only the installed backends:

```python
import typer

import climp


class Oops(climp.cli.exception.Handler):
    """Print a short message instead of the traceback."""

    def __call__(self, _: Exception) -> None:
        print("Oops, an error happened :(")


registry = climp.Registry()


@registry.function
def divide(a: float, b: float) -> float:
    """Divide two numbers.

    Args:
        a: Dividend.
        b: Divisor.
    """
    return a / b


if climp.available.FASTMCP:
    import fastmcp

    server = registry.fastmcp(fastmcp.FastMCP("calculator"))

app = registry.typer(typer.Typer(), exception=Oops())

if __name__ == "__main__":
    app()
```

```sh
> python my_program.py 1 0
Oops, an error happened :(
```

</details>

<!-- mkdocs remove start -->

## Contribute

We welcome your contributions. Start here:

- [Code of Conduct](/CODE_OF_CONDUCT.md)
- [Contributing Guide](/CONTRIBUTING.md)
- [Roadmap](/ROADMAP.md)
- [Changelog](/CHANGELOG.md)
- [Report security vulnerabilities](/SECURITY.md)
- [Open an Issue](https://github.com/open-nudge/climp/issues)

## Legal

- _open-nudge_ licenses this project under the _Apache 2.0 License_ - see
    the [LICENSE](/LICENSE) file for details.
- _open-nudge_ holds the copyright of this project - each file
    includes its copyright notice.

<!-- mkdocs remove end -->

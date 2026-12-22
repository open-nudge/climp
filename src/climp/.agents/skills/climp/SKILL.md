---
# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

name: "climp"
description: >-
    Use when writing code that imports or depends on the climp package.
    Create Python CLI subcommands and MCP tools from a single function.
license: "Apache-2.0"
metadata:
    author: "open-nudge"
    documentation: "https://open-nudge.github.io/climp"
    repository: "https://github.com/open-nudge/climp"
---

# climp

Write one typed, documented function. `climp` turns it into a Typer
command, an argparse subcommand and a FastMCP tool for the Model Context
Protocol (MCP).

## Core usage

Register functions in a `climp.Registry`, then attach it to the
frameworks' own objects:

```python
import argparse

import fastmcp
import typer

import climp

registry = climp.Registry()


@registry.function
def add(a: int, b: int = 2) -> int:
    """Add two numbers.

    Args:
        a: First number.
        b: Second number.
    """
    return a + b


app = registry.typer(typer.Typer())
parser = registry.argparse(argparse.ArgumentParser())
server = registry.fastmcp(fastmcp.FastMCP("calculator"))
```

- Run `app()` or `server.run()`. For argparse run `args.func(args)` with
    `args = parser.parse_args()`.
- A parameter without a default becomes an argument, one with a default an
    option (`--b`).
- A command and its tool share a name, with `-` for `_`: `list_all` runs
    as `list-all`. Only `name=` of `registry.function` renames both, a
    `name` in settings raises `climp.exception.DuplicateNameError`.
- The docstring is the only help. Document every parameter except
    `climp.Context` and never pass `help` or `description` in settings.
    Otherwise climp raises `climp.exception.DocumentationError`.
- `add` stays a plain function: `add(1)` returns `3`.
- Install the frameworks as extras: `climp[typer,fastmcp]`. argparse needs
    none.

## Write functions for every backend

### Keep functions framework-free

Use only `climp` types inside a registered function. An MCP client never sees
printed text and cannot answer a terminal prompt.

| Instead of | Use |
| --- | --- |
| `print`, `typer.echo` | return a value or `climp.Result` |
| `sys.exit`, `typer.Exit` | `climp.Result(content="Why", is_error=True)` |
| `input`, `typer.prompt`, `typer.confirm` | return `climp.elicitation.Required` |
| `typer.Option`, `typer.Argument` | `climp.cli.parameter.Option`, `Argument` |
| `typer.progressbar`, `rich.progress` | `await ctx.report_progress(...)` |
| `typer.Context`, `fastmcp.Context` | `climp.Context` |

### Separate functions from entry points

```text
calculator/
├── functions.py  # registry and functions, imports only climp
├── cli.py        # app = registry.typer(typer.Typer())
└── server.py     # server = registry.fastmcp(fastmcp.FastMCP("calculator"))
```

- Point `[project.scripts]` at `calculator.cli:app` and
    `calculator.server:server.run`.
- __Attach last__: `registry.typer` and the others add the functions
    registered so far.
- Group commands with `add = registry.group("add", "Add things.")`.
    `@add.function` on `user` gives the command `add user` and the
    tool `add-user`.
- `@add.function(name="foo")` gives `add foo`. **Use `name` in case of
    name conflicts, but try to convey meaning through modules**
- Give functions for the CLI alone, or for MCP alone, their own registry.
- Typer runs a lone command without its name. Create the app with
    `typer.Typer(callback=lambda: None)` to keep the name.

### Choose parameters every backend parses

```python continuation
from typing import Annotated, Literal


@registry.function
def order(
    item: str,
    size: Annotated[
        Literal["S", "L"], climp.cli.parameter.Option("--size", "-s")
    ] = "S",
    gift: bool = False,
) -> str:
    """Order an item.

    Args:
        item: Item to order.
        size: Size of the item.
        gift: Wrap the item as a gift.
    """
    return f"Ordered {item} in {size}"
```

- Use `str`, `int`, `float`, `bool`, `pathlib.Path`, `Enum`, `Literal` and
    lists of them. Typer and argparse cannot parse a `dict`, a dataclass or a
    model.
- List every flag: `Option("-s")` alone drops `--size`.
- Write the marker in the signature: a `type` alias hides it.
- Give every `bool` a default, which makes it a `--gift/--no-gift` flag.
    Without a default, argparse reads the text `False` as `True`.
- Import annotated types at run time, not under `TYPE_CHECKING`.
    Registration evaluates the annotations.

### Return text for people, data for programs

```python continuation
import dataclasses


@dataclasses.dataclass
class Quotient:
    value: float


@registry.function(fastmcp={"annotations": {"readOnlyHint": True}})
def divide(a: float, b: float) -> climp.Result[Quotient]:
    """Divide two numbers.

    Args:
        a: Dividend.
        b: Divisor.
    """
    if b == 0:
        return climp.Result(content="Cannot divide by zero", is_error=True)
    value = a / b
    return climp.Result(content=f"{value:.2f}", structured_content=Quotient(value))
```

- The CLI prints `content`. MCP clients get both and the output schema of
    `Quotient`.
- Make `structured_content` an object: a dataclass, a `TypedDict` or a
    pydantic model. `Result[float]` fails on MCP: return a plain `float`.
- Return `is_error=True` for expected errors (exit code 1 on the CLI).
- Raise for bugs. The CLI prints the traceback, MCP clients get the message.

### Ask the user, act last

The function runs again __from the top__ with the answers, so put side
effects after every guard:

```python continuation
@registry.function(fastmcp={"annotations": {"destructiveHint": True}})
def delete(
    ctx: climp.Context, project: str, yes: bool = False
) -> climp.Result[None] | climp.elicitation.Required:
    """Delete a project.

    Args:
        project: Project to delete.
        yes: Delete without asking.
    """
    if not yes:
        if not ctx.capabilities.form:
            return climp.Result(content="Pass yes to confirm", is_error=True)
        confirm = climp.elicitation.Form(
            key="confirm", message=f"Delete {project}?", response_type=bool
        )
        if (answer := ctx.state.response(confirm)) is None:
            return climp.elicitation.Required(confirm)
        if not answer.data:  # Answered no, declined or canceled
            return climp.Result(content="Canceled", is_error=True)
    # Delete the project here
    return climp.Result(content=f"Deleted {project}")
```

- Offer a parameter such as `yes`: scripts and some MCP clients cannot
    answer. Check `ctx.capabilities`.
- Keep each `key` unique and the same in every round.
- Ask for `str`, `int`, `float`, `bool` or an `Enum`. Ask two questions in one
    round with `Required(city, nights)`.
- Carry short text to the next round with `Required(confirm, value="v1")`,
    read as `ctx.state.value`. It travels through the MCP client, so keep
    secrets out.
- Send the user to a page with `climp.elicitation.URL` to sign in or pay.
    Never ask for passwords in a `Form`.

### Report progress, return media

```python continuation
@registry.function
async def plot(ctx: climp.Context, months: int = 12) -> climp.Result:
    """Plot the sales.

    Args:
        months: How many months to plot.
    """
    for month in range(1, months + 1):
        await ctx.report_progress(progress=month, total=months, message="Reading")
    image = climp.media.Image(data=b"PNG")  # Bytes of a plotting library
    return climp.Result(content=["Monthly sales", image])
```

- Only `async` functions can report progress.
- `Image`, `Audio` and `File` take `path` or `data`, never both. `File` also
    needs a `format` with `data`. `Link` takes a `uri` and a `name`.
- The CLI saves `data` in `media/` and prints the path.

### Customize where you attach

Handlers change how the CLI behaves, without changes to the functions:

```python continuation
class Message(climp.cli.exception.Handler):
    """Print the message instead of the traceback."""

    def __call__(self, exception: Exception) -> None:
        typer.echo(f"Error: {exception}", err=True)


app = registry.typer(typer.Typer(), exception=Message())
```

- Pass the built-in `climp.cli.exception.Message()` to print the message
    alone.
- `output`, `progress` and `elicitation` work the same way: subclass the
    `Handler` of the `climp.cli` module with that name.
- Name a command and its tool with `name=` of `registry.function`, for
    example `name="rm"`. Pass other settings of one function through
    `typer=`, `argparse=` and `fastmcp=`.

### Test the function, then the wiring

```python continuation
from typer.testing import CliRunner

# The function itself, round by round
ctx = climp.Context(climp.Backend.TYPER, climp.Capabilities(form=True, url=True))
assert isinstance(delete(ctx, "demo"), climp.elicitation.Required)
answer = climp.elicitation.Result(action="accept", data=True)
ctx.state = climp.State({"confirm": answer})
assert delete(ctx, "demo").content == "Deleted demo"

# The command
result = CliRunner().invoke(app, ["delete", "demo", "--yes"])
assert (result.exit_code, result.output) == (0, "Deleted demo\n")
```

- Call a tool in memory with `await client.call_tool("add", {"a": 1})`
    inside `async with fastmcp.Client(server) as client`.
- Attach with `exception=climp.cli.exception.Raise()` to let exceptions
    reach the test.

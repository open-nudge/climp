<!--
SPDX-FileCopyrightText: © 2025, 2026 open-nudge <https://github.com/open-nudge>
SPDX-FileContributor: szymonmaszke <github@maszke.co>

SPDX-License-Identifier: Apache-2.0
-->

# Tests of climp

Each test module registers its own small functions with its module-scoped
`functions` fixture, or builds its own `registry`. The `runner` of
`conftest.py` runs them on each CLI with each built-in progress handler, and
once on FastMCP. The expected value comes from the same function called
directly, so every assertion also checks feature parity:

- `conftest.py` - the fixtures:
    - `registry` - the module's functions
    - `argparse_parser`, `typer_app` and `fastmcp_server` - the backends
        built on it
    - `backend` and `progress` - the matrix. A module with its own
        `backend` fixture picks the backends itself
    - `exception` - exception handler of the CLIs, `Raise` unless a test
        parametrizes it
    - `rounds` - rounds of input a command answers
    - `runner` - runs a function by its command (the function's name unless
        given) with answers by key and returns its `climp.Result`. FastMCP
        calls the tool named by the command joined with `-`. A command that
        fails raises its exception again, or `SystemExit` if the exception
        handler reports it
    - `context` - the context the backend gives a function
- `test_media.py` - each kind of medium in a result, and the files `Save`
    writes
- `test_elicitation.py` - how the answers reach a function:
    - `trip` asks for a sign-in, a city and the nights, round by round
    - `form` and `url` of `Terminal` and `Typer`, with the typed line patched
- `test_parameter.py` - the kinds of parameters the CLIs convert
- `test_group.py` - groups on each backend. Each function runs by the names
    of its groups and its own. A group without a command is a usage error
- `test_exception.py` - mistakes that raise climp's errors, in a definition or
    in a CLI command, and what each exception handler reports for the latter
- `test_available.py` - definitions missing without their optional
    library
- `test_smoke.py` - whether the package imports and ships `py.typed`

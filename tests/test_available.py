# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Definitions needing an optional library are missing without it."""

from __future__ import annotations

import functools
import importlib
import inspect
import runpy
import types

import pytest

import climp

# enq: pytest requires the test_ prefix, which pynudger counts as a shared word
# noqa-file: PYNUDGER43
# enq: one parametrized test covers every optional definition
# noqa-file: PYNUDGER46


@pytest.mark.parametrize(
    ("flag", "module", "path"),
    (
        ("TYPER", "climp._registry", "Registry.typer"),
        ("FASTMCP", "climp._registry", "Registry.fastmcp"),
        ("TYPER", "climp._backend", "typer"),
        ("FASTMCP", "climp._backend", "fastmcp"),
        ("RICH", "climp.cli.progress", "Rich"),
        ("TYPER", "climp.cli.progress", "Typer"),
        ("TYPER", "climp.cli.elicitation", "Typer"),
    ),
)
def test_unavailable(flag: str, module: str, path: str, monkeypatch: pytest.MonkeyPatch) -> None:
    """A fresh copy of the module lacks the definition when its flag is off.

    Note:
        The loaded modules stay untouched.

    Args:
        flag:
            Flag of `climp.available` gating the definition.
        module:
            Module defining the path.
        path:
            Dotted path of the definition inside the module.
        monkeypatch:
            Turns the flag off.
    """
    monkeypatch.setattr(climp.available, flag, False)

    namespace = types.SimpleNamespace(**runpy.run_path(inspect.getfile(importlib.import_module(module))))
    *owners, name = path.split(".")
    # enq: the test checks the attribute is missing
    assert not hasattr(functools.reduce(getattr, owners, namespace), name)  # noqa: PYNUDGER28

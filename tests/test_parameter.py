# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Parameters of each kind the CLIs convert reach the function."""

from __future__ import annotations

import enum
import typing

import pytest

import climp

# enq: pytest requires the test_ prefix, which pynudger counts as a shared word
# noqa-file: PYNUDGER43

type StructuredContent = dict[str, typing.Any]
"""Structured content echoing what the function received."""


class Size(enum.StrEnum):
    """Size of the pizza."""

    SMALL = "small"
    LARGE = "large"


def order(
    toppings: list[str] | None = None,
    # enq: a bool parameter is a flag on the CLI, one of the kinds converted
    extra: bool = False,  # noqa: FBT001, FBT002
    crust: typing.Literal["thin", "thick"] = "thin",
    size: Size = Size.SMALL,
) -> climp.Result[StructuredContent]:
    """Order a pizza.

    Args:
        toppings:
            Toppings, a list.
        extra:
            Whether to add extra cheese, a flag.
        crust:
            Crust, one of the literals.
        size:
            Size, one of the members.

    Returns:
        Every parameter as received.
    """
    return climp.Result(
        structured_content={"toppings": toppings, "extra": extra, "crust": crust, "size": size}
    )


@pytest.fixture(scope="module")
def functions() -> tuple[typing.Any, ...]:
    """Functions registered in the registry of the module.

    Returns:
        The order, taking a parameter of each kind.
    """
    return (order,)


def test_defaults(runner: typing.Any) -> None:
    """The default of each kind of parameter reaches the function.

    Args:
        runner:
            Runs the function on a backend.
    """
    assert order().structured_content == runner(order).structured_content

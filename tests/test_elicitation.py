# SPDX-FileCopyrightText: © 2026 open-nudge <https://github.com/open-nudge>
# SPDX-FileContributor: szymonmaszke <github@maszke.co>
#
# SPDX-License-Identifier: Apache-2.0

"""Answers of the user reach the function on every backend, round by round."""

from __future__ import annotations

import asyncio
import builtins
import typing
import webbrowser

import typer

import hypothesis
import pytest

from hypothesis import strategies as st

import climp

if typing.TYPE_CHECKING:
    from collections.abc import Iterator

# enq: pytest requires the test_ prefix, which pynudger counts as a shared word
# noqa-file: PYNUDGER43

type StructuredContent = dict[str, typing.Any]
"""Structured content echoing what the function received."""


UNANSWERED = st.builds(climp.elicitation.Result, st.sampled_from(("decline", "cancel")))
"""Answers without data, declined or canceled."""

SIGN_INS = st.builds(climp.elicitation.Result, st.sampled_from(("accept", "decline", "cancel")))
"""Answers to the sign-in page, never with data."""

CITIES = st.builds(climp.elicitation.Result, st.just("accept"), st.text()) | UNANSWERED
"""Answers to the city, with a text when accepted."""

NIGHTS = st.builds(climp.elicitation.Result, st.just("accept"), st.integers()) | UNANSWERED
"""Answers to the nights, with a number when accepted."""


async def trip(ctx: climp.Context) -> climp.Result[StructuredContent] | climp.elicitation.Required:
    """Send the user to sign in, ask for the city and the nights, then book.

    Args:
        ctx:
            Context of the call, with the answers, the value and the progress.

    Returns:
        Every answer and the value of the last round, or the next request.
    """
    sign_in = climp.elicitation.URL(key="sign_in", message="Sign in", url="https://example.com/login")
    city_question = climp.elicitation.Form(key="city", message="Which city?")
    nights_question = climp.elicitation.Form(key="nights", message="How many nights?", response_type=int)

    signed_in = ctx.state.response(sign_in)
    city, nights = ctx.state.response(city_question), ctx.state.response(nights_question)
    if signed_in is None:
        return climp.elicitation.Required(sign_in, value="sign_in")
    if city is None:
        return climp.elicitation.Required(city_question, value="city")
    if nights is None:
        return climp.elicitation.Required(nights_question, value="nights")
    await ctx.report_progress(progress=1, total=2, message="Booking")
    await ctx.report_progress(progress=2, total=2, message="Booked")
    return climp.Result(
        structured_content={
            "sign_in": signed_in.action,
            "city": {"action": city.action, "data": city.data},
            "nights": {"action": nights.action, "data": nights.data},
            "value": ctx.state.value,
        }
    )


@pytest.fixture(scope="module")
def functions() -> tuple[typing.Any, ...]:
    """Functions registered in the registry of the module.

    Returns:
        The trip, asking every kind of input.
    """
    return (trip,)


@pytest.fixture(scope="module", autouse=True)
def readers() -> Iterator[None]:
    """Make Typer's prompts read `input`, as `Terminal` does.

    No browser opens either, so each test gives only the line the user types.

    Yields:
        Nothing. The patches last until the module ends.
    """
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(typer, "prompt", lambda _, **options: options["type"](input()))
        monkeypatch.setattr(typer, "confirm", lambda *_, **__: input() == "y")
        monkeypatch.setattr(webbrowser, "open", lambda _: True)
        monkeypatch.setattr(typer, "launch", lambda _: 0)
        yield


@hypothesis.given(sign_in=SIGN_INS, city=CITIES, nights=NIGHTS)
def test_answers(
    sign_in: climp.elicitation.Result[None],
    city: climp.elicitation.Result[str],
    nights: climp.elicitation.Result[int],
    runner: typing.Any,
    context: typing.Any,
) -> None:
    """Every answer and the last value reach the function on every backend.

    Args:
        sign_in:
            Answer of the first round, to the sign-in page.
        city:
            Answer of the second round.
        nights:
            Answer of the third round.
        runner:
            Runs the function on a backend.
        context:
            Creates the context of the same backend.
    """
    answers = {"sign_in": sign_in, "city": city, "nights": nights}
    # enq: the round asking for the nights sets the value the last round reads
    value = asyncio.run(trip(context(sign_in=sign_in, city=city))).value  # pyrefly: ignore[missing-attribute]
    # enq: with every answer, the function returns its result
    expected = asyncio.run(trip(context(value, **answers))).structured_content  # pyrefly: ignore[missing-attribute]

    assert runner(trip, **answers).structured_content == expected


@pytest.mark.parametrize("handler", (climp.cli.elicitation.Terminal, climp.cli.elicitation.Typer))
@hypothesis.given(answer=st.from_type(int | str | bool))
# enq: hypothesis and pytest pass every argument by keyword
def test_form(answer: int | str | bool, handler: type[climp.cli.elicitation.Handler]) -> None:  # noqa: FBT001
    """Each handler returns the answer to a form in its type.

    Args:
        answer:
            Answer of the user. The form asks for its type.
        handler:
            Class of the handler asking the form.
    """
    response_type = type(answer)
    form = climp.elicitation.Form(key="answer", message="Your answer?", response_type=response_type)
    # enq: the user types the answer's text, `y` or `n` for a bool
    text = ("y" if answer else "n") if response_type is bool else str(answer)  # noqa: PYNUDGER25
    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(builtins, "input", lambda: text)

        assert climp.elicitation.Result(action="accept", data=answer) == handler().form(form)


@pytest.mark.parametrize("handler", (climp.cli.elicitation.Terminal, climp.cli.elicitation.Typer))
@pytest.mark.parametrize(
    ("page", "text", "action"),
    (
        (
            climp.elicitation.URL(key="sign_in", message="Sign in", url="https://example.com/login"),
            "y",
            "accept",
        ),
        (climp.elicitation.URL(key="payment", message="Pay", url="https://example.com/pay"), "n", "decline"),
    ),
)
def test_url(
    page: climp.elicitation.URL,
    text: str,
    action: climp.elicitation.Action,
    handler: type[climp.cli.elicitation.Handler],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each handler accepts when the user is done, otherwise declines.

    Args:
        page:
            Page the user should open.
        text:
            Text the user answers, `y` when done.
        action:
            Action of the answer.
        handler:
            Class of the handler sending the user to the page.
        monkeypatch:
            Gives the answer in place of the terminal.
    """
    monkeypatch.setattr(builtins, "input", lambda: text)

    assert climp.elicitation.Result(action=action) == handler().url(page)

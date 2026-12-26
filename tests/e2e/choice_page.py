"""What the browser checks of New session's model and effort share: a real press on a value of each, as a person does
before a start (the list of `model` opened first, unless it is open), and what the value says."""
from __future__ import annotations

from tests.e2e.new_session_page import NEW, holds, press_box, press_line     # the panel as drawn, a press on it

VALUE = "document.querySelector('#panel .choice-fold[data-row=model] .choice-value').dataset.whole"  # as it says it


async def choose(person, model: str, effort: str) -> None:
    """Press `model`, then `effort`, and wait until the value says both and the list has closed."""
    if await person.page.eval(f"({NEW}).open") != "model":                   # closed, as at every opening
        await press_line(person, "model")
    await press_box(person, "model", model)
    await holds(person.page, "p.open === 'model' && p.focus === 'effort'")   # the effort comes next
    await press_box(person, "effort", effort)
    await holds(person.page, f"p.open === null && p.lines.includes('model: {model} · {effort}')")

"""What 1.0 looks like in the app's own window on a real desktop, for a person's eyes and, where it can be told, for the
check's: the box that Ctrl+Tab opens, by the system's own keyboard; a session with the list beside it and the sign that it
can lead, the box of the accounts and that box again, on a dark and on a light ground, as this screen draws them and as one
with twice the pixels does; and a start on the light ground (`light_next`, `in_light`). Cerberus is read cell by cell in
each: he is one of his drawings, whole."""
from __future__ import annotations

import asyncio                                                               # the hands are called beside the page
import json                                                                  # a text in a page's expression

from tests.e2e.accounts_page import BOX as ACCOUNTS                          # that box as drawn
from tests.e2e.accounts_page import ICON                                     # what opens it
from tests.e2e.lead_page import SIGN                                         # the sign, once it is drawn
from tests.e2e.pane_page import command                                      # a command, as a click sends it
from tests.e2e.switcher_page import BOX, SHUT, chord                         # the box between the sessions
from tests.e2e.test_lead_sign import look                                    # the sign read from a picture
from tests.e2e.test_window import until                                      # a page's condition
from tests.native import steps                                               # the page's own controls
from tests.native.said import NotSo                                          # something is not as it should be

GROUNDS = ("haides", "haides-light")                                         # dark and light
VALUES = "window.__ade.state().settings.values"                              # as pushed
WHOLE = """(() => { const out = [...document.querySelectorAll('#topbar .ctl, #topbar .tb-brand, .switcher, #tb-menu')].filter((e) =>
  e.getClientRects().length).map((e) => [e.getAttribute('aria-label') || e.className || e.id, e.getBoundingClientRect()]);
  return out.filter(([, r]) => r.left < 0 || r.top < 0 || r.right > innerWidth + 0.5 || r.bottom > innerHeight + 0.5)
    .map(([name]) => name); })()"""                                          # what stands beyond the window's edge


async def lived(person) -> None:
    """By the real keys; then each look, the settings put back."""
    story, page = person.story, person.page.page                             # as each part has them
    with story.step("Ctrl+Tab on the system's keyboard opens the box of the sessions, and ↵ shows the marked one"):
        await steps.session_shown(person.page, person.key), await steps.pressed(person.page, "#term")
        await asyncio.to_thread(person.desk.switch), await until(page, BOX, 5.0)
        await person.both("switching"), await asyncio.to_thread(person.desk.press, "enter")
        await until(page, f"{SHUT} && {steps.CHOSEN} !== {json.dumps(person.key)}", 10.0)  # another one
        story.fact("Ctrl+Tab gave", await page.eval(steps.CHOSEN))
    with story.step("dark and light, at this screen's pixels and at twice as many: nothing cut, Cerberus whole"):
        await steps.session_shown(person.page, person.key), await steps.list_shown(person.page)
        await sends(person, "setting", {"name": "control", "value": "on"}), await until(page, SIGN, 10.0)
        try:
            await on_each(person)
        finally:
            await sends(person, "setting", {"name": "control", "value": "off"})
            await steps.session_shown(person.page, person.key)


async def light_next(person) -> None:
    """The light ground is chosen, so that the next start is drawn on it: its picture stands from the start to the first
    act of work, so it cannot be had later in a life of the app."""
    await sends(person, "palette", {"name": GROUNDS[1]})


async def in_light(person) -> None:
    """What that start shows; then the dark ground again."""
    await asyncio.sleep(2.0), await person.both("start-in-light")            # the gate has gathered
    if (ground := await person.page.page.eval(f"{VALUES}.palette")) != GROUNDS[1]:
        raise NotSo(f"the ground that was chosen is not there after a start: {ground}")
    await sends(person, "palette", {"name": GROUNDS[0]})


async def on_each(person) -> None:
    """The looks for each ground at each scale, and all as it was; an error for what is wrong."""
    page, wrong = person.page.page, []
    size = await page.eval("[innerWidth, innerHeight, devicePixelRatio]")
    person.story.fact("the page, and this screen's pixels to one of the page's", size)
    try:
        for scale in dict.fromkeys((size[2], 2)):                            # one of them where it is the same
            await drawn_as(page, *size[:2], scale)
            for ground in GROUNDS:
                await sends(person, "palette", {"name": ground})
                await until(page, f"{VALUES}.palette === {json.dumps(ground)}")
                await looked(person, f"{ground}-{scale:g}x", wrong)
    finally:
        await page.send("Emulation.clearDeviceMetricsOverride")              # the window's own again
        if await page.eval("[innerWidth, innerHeight, devicePixelRatio]") != size:  # a check's browser had been given one
            await drawn_as(page, *size)
        await sends(person, "palette", {"name": GROUNDS[0]})
    if wrong:
        raise NotSo("; ".join(wrong))


async def drawn_as(page, wide: int, high: int, scale: float) -> None:
    """The page as large as this, on a screen with `scale` pixels to one of its own."""
    await page.send("Emulation.setDeviceMetricsOverride", {"width": wide, "height": high, "deviceScaleFactor": scale,
                                                           "mobile": False})


async def looked(person, name: str, wrong: "list[str]") -> None:
    """The three looks with a session on one ground."""
    page = person.page.page
    await steps.session_shown(person.page, person.key), await asyncio.sleep(0.8)
    if (sign := await look(page)) is None:                                   # a cell cut, or blurred at its edge
        wrong.append(f"{name}: Cerberus is none of his drawings")
    person.story.fact(f"Cerberus, {name}", sign)
    await picture(person, f"look-session-{name}", wrong)
    await steps.pressed(person.page, ICON), await until(page, ACCOUNTS, 5.0)
    await asyncio.sleep(1.0), await picture(person, f"look-accounts-{name}", wrong)  # every account was asked who it is
    await person.page.key("Escape"), await steps.pressed(person.page, "#term")
    await chord(page), await until(page, BOX, 5.0)
    await asyncio.sleep(0.5), await picture(person, f"look-switching-{name}", wrong)
    await person.page.key("Escape"), await until(page, SHUT, 5.0)


async def picture(person, name: str, wrong: "list[str]") -> None:
    """The page as it is drawn, kept under `name`; what of it stands beyond the window goes to `wrong`."""
    if beyond := await person.page.page.eval(WHOLE):
        wrong.append(f"{name}: beyond the window: {beyond}")
    (person.pictures / f"{name}.png").write_bytes(await person.page.page.screenshot())


async def sends(person, name: str, args: dict) -> None:
    """A command as a click sends it, which must work."""
    said = await command(person.page.page, name, args)
    if not said["ok"]:
        raise NotSo(said["error"])

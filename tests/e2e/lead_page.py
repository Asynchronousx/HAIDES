"""What the browser checks of the session that leads the others share (`test_lead_*.py`): how the scene `leading` is told
what its orders do, the sign as drawn at either of its two places, a press on it, and the menu under it."""
from __future__ import annotations

import json                                                                  # the scene's file; values in page scripts
import sys                                                                   # this interpreter
from pathlib import Path                                                     # what lies beside it

from ade.model.own_program import NAME, Program, command                     # how HAIDES writes its own command
from tests.e2e.groups_page import SCENES as FIVE                             # sessions of five CLIs on six accounts
from tests.e2e.test_window import until                                      # a page condition

SCENES = (*FIVE, "leading")
SETTING = ".settings-end[aria-label='Who leads the others']"                 # the values of the setting, in Settings
LEAD = "window.__ade.state().lead"                                           # as pushed
ROWS = """(() => { const of = (r) => r.source || '', rows = window.__ade.state().rows.filter((r) => r.attachable);
  const can = (r) => window.__ade.state().sources.find((s) => (s.id || '') === of(r)).can.includes('leads');
  const mine = rows.filter((r) => !of(r)), others = rows.filter((r) => of(r));
  return { lead: mine[0].key, next: mine[1].key, led: mine.slice(2, 5).map((r) => r.key),
    other: others.find(can).key, cannot: (others.find((r) => !can(r)) || {}).key }; })()"""  # rows by what they are for
SIGN = """(() => { const e = [...document.querySelectorAll('.lead-ctl')].find((one) => one.getClientRects().length);
  if (!e || !e.querySelector('.cells-e')) return null; const c = getComputedStyle(e.querySelector('.icon')).color, r = e.getBoundingClientRect();
  return { where: e.closest('#topbar') ? 'bar' : 'line', colour: c, title: e.title, said: e.getAttribute('aria-label'),
    next: (e.nextElementSibling || e.parentElement.nextElementSibling).className, at: [r.left + r.width / 2, r.top + r.height / 2],
    menu: e.getAttribute('aria-expanded'), icon: ((b) => [b.width, b.height])(e.querySelector('.icon').getBoundingClientRect()),
    eyes: getComputedStyle(e.querySelector('.cells-e')).fill }; })()"""
MENU = """(() => { const b = document.querySelector('.popup-menu'); return b && !b.hidden ? [...b.children].map((e) =>
  e.matches('.popup-rule') ? '|' : e.matches('.popup-plain') ? `(${e.textContent})`
    : [...e.childNodes].map((n) => n.textContent).join(' · ')) : null; })()"""  # its lines, words nobody presses in ()
LIT = "(e => e ? (e.querySelector('.popup-words') || e).textContent : null)(document.querySelector('.popup-line.lit'))"
LINES = """((n) => { const e = document.querySelectorAll('.popup-menu > *')[n], r = e.getBoundingClientRect();
  return [r.left + 20, r.top + r.height / 2]; })"""                          # a point on the menu's nth line
ROLE = """((name) => { const e = document.createElement('i'); e.style.color = `var(--${name})`; document.body.append(e);
  const c = getComputedStyle(e).color; e.remove(); return c; })"""           # a role of the palette, as computed


def named() -> str:
    """How HAIDES writes its command into the words of a session in this run: its name, or its whole path where the package
    is installed beside this interpreter (docs/development.md, the CI), for there the name does not reach that one."""
    beside = Path(sys.executable).with_name(NAME)
    return command(Program(str(beside))) if beside.is_file() else NAME


def tells(tmp, **said) -> None:
    """What the scene says of the orders from now on, in place of what it said."""
    folder = next(tmp.glob("ade-fake-app-*"))                                # one app
    fresh = folder / "lead.tmp"
    fresh.write_text(json.dumps(said))
    fresh.replace(folder / "lead.json")                                      # never half written


def refuses(tmp, key: str) -> None:
    """The session whose id is not known yet; "" for none."""
    (next(tmp.glob("ade-fake-app-*")) / "refuses").write_text(key)


async def click(page, x: float, y: float) -> None:
    """The main button, pressed and released there."""
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": x, "y": y})
    for kind in ("mousePressed", "mouseReleased"):
        await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, "button": "left", "clickCount": 1})


async def press_sign(page) -> None:
    """A press on the sign that is seen."""
    await click(page, *(await until(page, SIGN))["at"])


async def menu(page) -> list:
    """The menu under the sign, opened by a press."""
    await press_sign(page)
    return await until(page, MENU)


async def line(page, n: int) -> None:
    """A press on the menu's nth line, from 0."""
    await click(page, *await page.eval(f"{LINES}({n})"))


async def in_front(page, key: str) -> None:
    """The session in front, by the command of an arrow."""
    from tests.e2e.pane_page import command
    assert (await command(page, "select", {"session": key}))["ok"]
    await until(page, f"window.__ade.state().view.selected === {json.dumps(key)}")


async def allows(page, value: str = "on") -> None:
    """The person's setting, as Settings sends it."""
    from tests.e2e.pane_page import command
    assert (await command(page, "setting", {"name": "control", "value": value}))["ok"]
    await until(page, f"window.__ade.state().settings.values.control === {json.dumps(value)}")


async def leads(page, key: str) -> None:
    """That session in front, leading by a press on its sign."""
    await allows(page)
    await in_front(page, key)
    await press_sign(page)
    await until(page, f"({LEAD} || {{}}).session === {json.dumps(key)}")

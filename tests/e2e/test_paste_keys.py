"""Ctrl+V in a session's terminal, pressed as a person presses it, on the fake app in headless Chrome. No session is
started; headless Chrome keeps its own clipboard, the desktop's is never read or written.

- Scene `paste_keys`, the app as on the third system, whose own terminals paste at Ctrl+V and at Ctrl+Shift+V: each
  pastes the clipboard into the session, both lines of it as one piece, and the program is sent no `^V`. So it is for
  a session of Claude Code and for one of another coding CLI, whose own program runs (`tests/fakes/clis/described.py`).
  Help names the two keys.
- The first system: Ctrl+V is the program's, as it was. `^V` reaches it, nothing is pasted, and help names no such key.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_paste_keys.py [--shots DIR]
"""
import asyncio                                                               # a moment for what must not come
import json                                                                  # the record, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL, SHIFT                                        # modifier bits
from tests.e2e.clip_page import clipboard_on, put                            # the clipboard granted and filled
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, a row clicked
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.clis.described import KEY                                   # the other CLI's session

pytestmark = pytest.mark.browser                                             # collected only with --e2e
ROW = "00000002"                                                             # a running row of the default fixture
TYPES = "document.querySelector('#term').contains(document.activeElement)"   # the session's terminal has the keys
KEPT = """[...document.querySelectorAll('#panel .panel-help *')].map((e) => e.children.length ? '' : e.textContent)
  .find((t) => t.startsWith('Focus in the terminal'))"""                     # help's sentence on the terminal's keys


async def pastes(person, row: str) -> dict:
    """In the session `row`: the two chords, each with a text of two lines in the clipboard; the screen after each."""
    page, seen = person.page, {}                                             # page 1; what was seen
    await unfolded(person, row)                                              # its terminal opened by a click
    await until(page, TYPES, 15.0)                                           # with the keys
    for name, key, held in (("plain", "v", CTRL), ("shift", "V", CTRL | SHIFT)):  # as its own terminals paste
        await put(page, f"{name} one\n{name} two")                           # copied by another program
        await person.key(key, held)                                          # pressed
        await asyncio.sleep(0.8)                                             # it arrives, or does not
        seen[name] = [line.rstrip() for line in (await page.eval("window.__ade.screen()")).split("\n") if line.strip()]
    return seen


async def help_says(person) -> str:
    """Help's sentence on the keys the terminal does not get."""
    await person.key("q", CTRL)                                              # the list
    await person.type("?")                                                   # help
    return await until(person.page, KEPT)                                    # drawn


async def both_clis(person, _app) -> dict:
    """The two chords in a session of each CLI, then help."""
    await clipboard_on(person)                                               # granted
    seen = {"claude": await pastes(person, ROW), "other": await pastes(person, KEY)}  # one after the other
    await person.shot("paste-keys-01-another-cli")
    return {**seen, "help": await help_says(person)}


async def one_session(person, _app) -> dict:
    """The same in Claude Code's session of the plain fake app."""
    await clipboard_on(person)                                               # granted
    return {"claude": await pastes(person, ROW), "help": await help_says(person)}


def test_ctrl_v_pastes_into_a_session_where_the_systems_own_terminals_do(tmp_path, request):
    seen = run_pair(tmp_path, request, ("paste_keys", "tests.fakes.clis.described"), both_clis)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: Ctrl+V sent to the program as a control key there, which none of them takes for a paste.
    first = "^[[200~plain one^Mplain two^[[201~"                             # as `cat -v` shows a paste in one piece
    assert seen["claude"]["plain"] == [first]
    assert seen["claude"]["shift"] == [first + "^[[200~shift one^Mshift two^[[201~"]
    # Catches: the paste of one CLI's sessions alone; or one that sends the first line as if ↵ had been pressed.
    drawn = ["\n".join(seen["other"][name]) for name in ("plain", "shift")]  # its own program's screen
    assert all(words in drawn[0] for words in ("plain one", "plain two", "state idle")), drawn[0]
    assert all(words in drawn[1] for words in ("plain two", "shift one", "shift two", "state idle")), drawn[1]
    # Catches: a key the session never gets, named nowhere.
    assert "ctrl+v and ctrl+shift+v (paste)" in seen["help"], seen["help"]


def test_ctrl_v_is_the_programs_on_the_first_system(tmp_path, request):
    seen = run_pair(tmp_path, request, (), one_session)                      # no scene
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the key taken from the program that pastes a picture by it.
    assert seen["claude"]["plain"] == ["^V"]
    assert seen["claude"]["shift"] == ["^Vshift one^Mshift two"]             # as it was
    assert "(paste)" not in seen["help"], seen["help"]                       # nothing named

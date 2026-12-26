"""A pane with no terminal is a card, and holds nothing of another session,
in headless Chrome on the fake app with the scene `pane`. After the attached row's full
screen, each row the app does not attach gives its card: the widget cleared and not displayed, the card's words
drawn as pushed. An ended attach keeps its last screen and its note; a launch that ran and failed keeps its output;
a terminal socket that closes opens again by itself, with no words of its own over a card. No session is started.
Each card is recorded in the page by a watch set up before the action that brings it:
at every change of the Session tab (a `MutationObserver`), at every pushed state and every
4 ms, never only at an animation frame. The card `not_started` stands from 34 to 767 ms, until the next read attaches
the selected row again, and a watch that sampled frames missed it in 3 of 8 long runs on a loaded machine.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_pane_cards.py [--shots DIR]
"""
import asyncio                                                               # an action that does nothing
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import (ENDS, FACTS, FAIL_LAUNCH, GONE, INTERACTIVE, NO_LAUNCH, attach_full, click_listed,
                                 command, facts, settle)                     # the scene's rows; the pane's facts
from tests.e2e.test_closing_page import FOCUS                                # who has the keys
from tests.e2e.test_edit_mode import SENT, TAKE                              # the commands the page sent
from tests.e2e.test_review_page import CLOSE_TERM, TERM_REOPENED, reload_recording_sockets  # the closed socket
from tests.e2e.test_window import until                                      # a page condition
from tests.start_choice import CHOICE                                        # every start's model and effort

pytestmark = pytest.mark.browser                                             # collected only with --e2e
START = ("n\nNew session\n~/pane-1 · Claude Code\n,\nSettings\n"               # the start card, no last session, list
         "↑↓\nChoose a session\n2 need you")                                 # hidden: key, words, what each will do
ENDED_NOTE = "the attach ended: ↵ attaches again"                           # the note beside an ended attach
ABOVE = ("(() => { const n = document.querySelector('.term-note').getBoundingClientRect(); "
         "const c = document.querySelector('.pane-card').getBoundingClientRect(); return n.bottom <= c.top + 0.5; })()")
RECORD = """(kind => { const tab = document.getElementById('session-tab'), end = performance.now() + 10000;
  window.__cards = []; let state = null, done = null, timer = 0, watch = null;
  const look = () => { if (done === null) return; const s = window.__ade.state(), t = s.terminal;
    if (s !== state) { state = s; window.__cards.push(t.card ? t.card.kind : null); }
    const card = document.querySelector('.pane-card');
    const held = t.card && t.card.kind === kind && card && !card.hidden
      && (e => getComputedStyle(e).visibility === 'hidden' ? 'none' : getComputedStyle(e).display)(document.getElementById('term')) === 'none'
      && window.__ade.screen().trim() === '';
    if (held || performance.now() > end) { const out = held ? %s : null; stop(); done(out); } };
  const stop = () => { clearInterval(timer); watch.disconnect(); };
  window.__card = new Promise((resolve) => { done = resolve; });
  watch = new MutationObserver(look);
  watch.observe(tab, {subtree: true, childList: true, attributes: true, characterData: true});
  timer = setInterval(look, 4); look(); return 1; })""" % FACTS               # every card drawn, recorded in the page


async def arm(page, kind: str) -> None:
    """Record, from now on, every state the page is given and the first moment it draws a card of `kind` over a
    cleared, hidden widget: at each change of the Session tab, each pushed state and every 4 ms (not by frame)."""
    await page.eval(f"{RECORD}({json.dumps(kind)})")                         # the watch runs in the page


async def recorded(page) -> dict:
    """The pane's facts at the first moment the armed watch saw its card (None after ten seconds without one)."""
    return await page.eval("window.__card")                                  # awaited in the page


async def card_after(page, kind: str, action) -> dict:
    """Arm the watch for `kind`, then run `action` (awaited): the facts it recorded."""
    await arm(page, kind)                                                    # set up before the action
    await action                                                             # what brings the card
    return await recorded(page)                                              # as drawn then


async def each_card(person, seen: dict) -> None:
    """After the attached row's full screen, each row that is not attached: its card, the widget cleared."""
    page = person.page                                                       # the page
    await attach_full(person)                                                # the full screen
    seen["attached"] = await facts(page)                                     # a pty, no card
    seen["elsewhere"] = await card_after(page, "elsewhere", click_listed(person, INTERACTIVE))  # its card
    await person.shot("pane-cards-01-elsewhere")
    await attach_full(person)                                                # the full screen again
    await page.eval("document.getElementById('sessions').focus()")          # the list
    seen["asleep"] = await card_after(page, "asleep", person.key("ArrowDown"))  # an arrow onto the asleep row
    await person.shot("pane-cards-02-asleep")
    await attach_full(person)
    gone = command(page, "select", {"session": GONE, "open": True})          # ↵ on the gone folder's row
    seen["failed"] = await card_after(page, "failed", gone)                  # its card
    await attach_full(person)
    start = command(page, "start", {"folder": NO_LAUNCH, **CHOICE})          # a start that cannot start
    seen["not_started"] = await card_after(page, "not_started", start)       # its card, until the next poll
    await person.shot("pane-cards-03-not-started")


async def what_stays(person, seen: dict) -> None:
    """A launch that ran and failed keeps its output; an ended attach keeps its last screen and its note, and ↵ pressed
    in it does what the note says."""
    page = person.page                                                       # the page
    await command(page, "start", {"folder": FAIL_LAUNCH, **CHOICE})          # a launch that prints and fails
    await until(page, "window.__ade.screen().includes('made-up launch failure') && "
                      "(window.__ade.state().terminal.note || '').startsWith('not started')", 15.0)
    seen["failed_launch"] = await facts(page)                                # its output, its note, no card
    await command(page, "select", {"session": ENDS, "open": True})           # an attach that ends at once
    await until(page, f"window.__ade.state().terminal.note === {ENDED_NOTE!r} && "
                      "window.__ade.screen().includes('made-up last screen')", 15.0)
    seen["ended"] = await facts(page)                                        # its last screen, its note, no card
    await person.shot("pane-cards-04-ended")
    await page.eval(SENT); await person.click_cell(3, 3); await page.eval(TAKE)  # the keys in the pane, as after a stop
    await person.type("a"); await settle(0.3)                                # any other key: nobody reads it
    seen["letter"] = await page.eval(TAKE)
    await person.key("Enter"); await settle(0.5)
    seen["enter"] = [await page.eval(TAKE), await page.eval(FOCUS)]


async def closed_socket(person, seen: dict) -> None:
    """The terminal socket closes (the page stays), then a card: the page's own words above it."""
    page = person.page                                                       # the page
    await reload_recording_sockets(page)                                     # the sockets recorded
    await unfolded(person)                                                   # the manager
    await page.eval(CLOSE_TERM)                                              # the terminal socket alone
    await until(page, TERM_REOPENED, 5)                                      # opened again by itself
    await command(page, "select", {"session": INTERACTIVE, "now": True})     # a card comes
    await until(page, "(c => c && c.kind === 'elsewhere')(window.__ade.state().terminal.card)")
    seen["closed"] = await facts(page)                                       # the note shown, the card drawn
    seen["closed_above"] = await page.eval(ABOVE)                            # above the card
    await person.shot("pane-cards-05-closed-socket")


async def checks(person, app) -> dict:
    """At start, every card, what stays, the closed socket."""
    seen = {"none": await card_after(person.page, "none", asyncio.sleep(0))}  # nothing selected at start
    await unfolded(person)                                                   # the manager
    await each_card(person, seen)
    await what_stays(person, seen)
    await closed_socket(person, seen)
    return seen                                                              # for the assertions


def test_a_pane_with_no_terminal_is_a_card_and_holds_nothing_of_another_session(tmp_path, request):
    """Each card after a full screen; what keeps its screen; the closed socket's words over a card."""
    seen = run_pair(tmp_path, request, ("pane",), checks)                    # one run
    # Catches: the previous session's screen, its prompt included, left in a pane that has no pty.
    assert seen["attached"]["card"] is None and seen["attached"]["term"] != "none"  # the full screen, no card
    for kind in ("none", "elsewhere", "asleep", "failed", "not_started"):    # each card
        pane = seen[kind]                                                    # as drawn
        assert (pane["card"], pane["kind"], pane["term"], pane["blank"]) == (kind, None, "none", True), pane
        control = "\nbring it here" if kind == "elsewhere" else ""          # a `sid:` row's control
        own = START if kind == "none" else pane["words"] + control          # nothing selected: the start card's actions
        assert pane["drawn"] == own and pane["note_shown"] is None, pane     # its words, or the start card; no note
    assert seen["elsewhere"]["drawn"].startswith("Open in another terminal\nThis session was started with claude")
    assert seen["not_started"]["drawn"].startswith("Not started\nclaude could not start in ")  # and never a number
    assert "Errno" not in seen["not_started"]["drawn"], seen["not_started"]
    # Catches: a card over a launch's own output or an ended attach's last screen (they are not another session's).
    for name, kind in (("failed_launch", "launch"), ("ended", "attach")):    # what stays
        pane = seen[name]                                                    # as drawn
        assert (pane["card"], pane["kind"], pane["term"], pane["blank"]) == (None, kind, "block", False), pane
    assert seen["failed_launch"]["note_shown"].startswith(f"not started: no new session is listed for {FAIL_LAUNCH}: ")
    assert seen["ended"]["note_shown"] == ENDED_NOTE                         # its note, beside its screen
    # Catches: «↵ attaches again» beside a pane that has the keys and does nothing with ↵ (3 of 3, 26 December).
    assert seen["letter"] == [] and [name for name, *_ in seen["enter"][0]] == ["select"], seen["enter"]
    assert seen["enter"][0][0][1] == {"session": ENDS, "open": True} and seen["enter"][1] == "term", seen["enter"]
    # Catches: the page's own words for a closed socket hidden by a card, or drawn under it.
    assert seen["closed"]["card"] == "elsewhere" and seen["closed"]["note_shown"] is None
    assert seen["closed_above"] is True

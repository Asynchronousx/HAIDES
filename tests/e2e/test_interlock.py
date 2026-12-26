"""The interlock of the real checks (`interlock.py`), with fakes: no browser, no `claude`, no session. Every refused
action leaves the fake page's record empty: nothing was sent. These run in every verifier, before any real run.
"""
import asyncio                                                               # the guarded person is async
from pathlib import Path                                                     # a made-up folder

import pytest                                                                # raised refusals

from tests.e2e import interlock                                              # its private words, stood in for
from tests.e2e.interlock import CAP, GuardedPerson, Refused, RunGuard        # under test

FOLDER = Path("/home/user/.cache/ade-made-up/R")                             # the run's made-up folder


def row(key, cwd=str(FOLDER), kind="background"):
    """A pushed row with the fields the interlock reads."""
    return {"key": key, "cwd": cwd, "kind": kind}                            # enough


def state(kind="attach", alive=True, session="0000000a", selected="0000000a", rows=None):
    """A pushed state with the fields the interlock reads."""
    return {"terminal": {"kind": kind, "alive": alive, "session": session}, "view": {"selected": selected},
            "rows": rows if rows is not None else [row("0000000a"), row("0000000p", cwd="/home/user/project")]}


def box(model="haiku · low", folder=FOLDER, edits="this folder"):
    """New session's values as the box says them."""
    return {"in": folder, "with": "personal", "model": model, "edits": edits}


class FakePage:
    """A page that records every key, text and click, and answers the two reads the interlock makes."""

    def __init__(self, focus="term", panel_open=True, values=None):
        """Where the focus is; whether the panel is shown; New session's values, in words."""
        self.focus, self.panel_open, self.values, self.sent = focus, panel_open, values or box(), []  # what it answers; what it got

    async def eval(self, expression):
        """The reads of the interlock."""
        if "activeElement" in expression:                                    # where the focus is
            return f"getElementById('{self.focus}')" in expression           # true for that region only
        if "panel').hidden" in expression:                                   # is the panel shown
            return self.panel_open                                           # as set
        if "dataset.whole" in expression:                                    # New session's values
            return self.values                                                 # as set
        return [10, 10]                                                      # a box

    async def key(self, key, modifiers=0, text=None):
        """Recorded instead of sent."""
        self.sent.append(("key", key))                                       # kept

    async def type_text(self, text, pause=0.03):
        """Recorded instead of typed."""
        self.sent.append(("text", text))                                     # kept

    async def mouse(self, x, y, modifiers=0, button="left"):
        """Recorded instead of clicked."""
        self.sent.append(("click", x, y))                                    # kept


class FakePerson:
    """`AutoPerson`'s surface the guarded person uses."""

    def __init__(self, page):
        """One page."""
        self.page = page                                                     # the fake page

    async def key(self, key, modifiers=0):
        """Through the page."""
        await self.page.key(key, modifiers)                                  # recorded

    async def paste(self, text):
        """Recorded."""
        self.page.sent.append(("paste", text))                               # kept


def guarded(st, page=None, started=("0000000a",)):
    """A guarded person over a fake page, with `started` adopted by the run."""
    guard = RunGuard(FOLDER)                                                 # the run's rules
    guard.started = list(started)                                            # what it started
    page = page or FakePage()                                                # records what is sent
    return GuardedPerson(FakePerson(page), guard, lambda: st, lambda: st["rows"]), page


def refused(call):
    """`call` raises `Refused`."""
    with pytest.raises(Refused):                                             # refused
        asyncio.run(call)                                                    # before anything is sent


def test_typing_only_into_a_live_attach_of_this_run_in_its_folder():
    # Catches: a key typed into the person's own session, into a pty between a selection and its attach, into
    # an ended attach, into a launch, or into a session of this run that moved out of the folder.
    cases = [state(session="0000000p", selected="0000000p"),                 # the person's session (another folder)
             state(session="0000000b", selected="0000000b", rows=[row("0000000b")]),  # in the folder, not ours
             state(selected="0000000b"),                                     # the pty is not the selected row's
             state(alive=False),                                             # the attach ended
             state(kind="launch"), state(kind=None),                         # a launch; no pty
             state(rows=[row("0000000a", cwd="/elsewhere")])]                # ours, moved away
    for st in cases:                                                         # each refused
        person, page = guarded(st)                                           # a fresh fake page
        refused(person.session_type("made-up text"))                         # typing
        refused(person.session_key("Enter"))                                 # a key
        refused(person.session_paste("made-up text"))                        # a paste
        assert page.sent == []                                               # nothing sent
    person, page = guarded(state())                                          # our live attach
    asyncio.run(person.session_type("made-up text"))                         # allowed
    assert page.sent == [("text", "made-up text")]                           # sent as typed


def test_text_and_focus_and_the_panel_are_checked_before_sending(monkeypatch):
    # Catches: a private word (a layer's own, here made up) or a control character typed into a session; a key sent
    # while the focus is elsewhere (it would reach the list or the terminal); a start in another folder; a sixth launch.
    monkeypatch.setattr(interlock, "private_words", lambda: ("/made-up-", "made-up-switch"))  # an optional layer's words
    person, page = guarded(state())                                          # our live attach
    for text in ("/MADE-UP-design x", "please made-up-switch on", "two\nlines", ""):  # never typed
        refused(person.session_type(text))                                   # refused
    person, page = guarded(state(), FakePage(focus="sessions"))              # the focus is in the list
    refused(person.session_key("Enter"))                                     # not into the list
    person, page = guarded(state(kind=None), FakePage(focus="panel", values=box(folder="/home/user/project")))
    refused(person.panel_start())                                            # another folder
    person, page = guarded(state(kind=None), FakePage(focus="panel"), started=[f"k{i}" for i in range(CAP)])
    refused(person.panel_start())                                            # the cap
    person, page = guarded(state(kind=None), FakePage(focus="term"))         # the focus in the terminal
    refused(person.panel_type("/x"))                                         # not the panel
    refused(person.bar_key("n"))                                             # not the list
    person, page = guarded(state(kind="attach"), FakePage(focus="sessions"))  # a pty runs
    refused(person.bar_key("n"))                                             # a key could reach it
    refused(person.reserved_chord("q", 2))                                   # even the reserved chord
    assert page.sent == []                                                   # nothing sent by any of them
    person, page = guarded(state(kind=None), FakePage(focus="panel"))        # our folder, below the cap
    asyncio.run(person.panel_start())                                        # allowed
    assert page.sent == [("key", "Enter")] and person.guard.launching is True


def test_rows_and_launches_are_ours_only():
    # Catches: a launch key sent to someone else's pane; adopting a session of another folder or one already
    # listed before the launch; stopping or deleting a row this run did not start.
    guard = RunGuard(FOLDER)                                                 # nothing started
    before = [row("0000000p", cwd="/home/user/project"), row("0000000q")]    # listed before the launch
    after = before + [row("0000000c"), row("0000000d", cwd="/home/user/project"), row("x", kind="interactive")]
    assert guard.adopt(before, after) == ["0000000c"] and guard.started == ["0000000c"]  # ours only
    with pytest.raises(Refused):                                             # not started by this run
        guard.check_row(after, "0000000q")
    with pytest.raises(Refused):                                             # another folder
        guard.check_row(after, "0000000p")
    assert guard.check_row(after, "0000000c")["key"] == "0000000c"           # ours
    with pytest.raises(Refused):                                             # not launching
        guard.check_launch_pane(state(kind="launch", session=None))
    guard.launching = True                                                   # our launch
    guard.check_launch_pane(state(kind="launch", session=None))              # allowed
    with pytest.raises(Refused):                                             # ended
        guard.check_launch_pane(state(kind="launch", alive=False, session=None))


def test_launch_keys_only_into_this_runs_running_launch_with_the_focus_in_the_terminal():
    # Catches: a trust answer (an arrow, an Enter) sent to a pane that is not this run's launch, or sent while
    # the focus is in the list (it would move the selection over the person's rows).
    launch = state(kind="launch", session=None)                              # a launch in the pane
    person, page = guarded(launch)                                           # not this run's (not launching)
    refused(person.launch_key("Enter"))                                      # refused
    person, page = guarded(launch, FakePage(focus="sessions"))               # the focus in the list
    person.guard.launching = True                                            # this run's launch
    refused(person.launch_key("ArrowDown"))                                  # refused: it would move the selection
    assert page.sent == []                                                   # nothing sent
    person, page = guarded(launch)                                           # focus in the terminal
    person.guard.launching = True                                            # this run's launch
    asyncio.run(person.launch_key("ArrowDown"))                              # allowed
    assert page.sent == [("key", "ArrowDown")]                               # sent


def test_from_the_list_only_n_is_ever_sent(tmp_path=None):
    # Catches: with the focus in the list and the person's own row selected, `d`, `s`, `r`, ↵ or an arrow
    # sent from the list (a delete, a stop, a restart, an explicit open, a pass over the person's rows).
    for key in ("d", "s", "r", "Enter", "ArrowDown", "ArrowUp", "o", "f"):   # keys that act on a row, or move
        person, page = guarded(state(kind=None, session=None, selected="0000000p"), FakePage(focus="sessions"))
        refused(person.bar_key(key))                                         # refused before anything is sent
        assert page.sent == []                                               # nothing sent
    person, page = guarded(state(kind=None, session=None, selected="0000000p"), FakePage(focus="sessions"))
    asyncio.run(person.bar_key("n", "n"))                                    # the panel opener
    assert page.sent == [("key", "n")]                                       # sent


def test_an_interactive_row_is_adopted_only_with_the_runs_own_pid(tmp_path=None):
    # Catches: the person's own terminal session adopted (another pid, another folder, or one already
    # listed), a guess between two, or an adopted session left out of the cap.
    guard = RunGuard(FOLDER)                                                 # nothing started
    mine = {"key": "sid:made-up-1", "cwd": str(FOLDER), "kind": "interactive", "pid": 4100}  # the run's own pty
    theirs = {"key": "sid:made-up-2", "cwd": str(FOLDER), "kind": "interactive", "pid": 4200}  # another process
    away = {"key": "sid:made-up-3", "cwd": "/home/user/project", "kind": "interactive", "pid": 4100}  # another folder
    old = {"key": "sid:made-up-4", "cwd": str(FOLDER), "kind": "interactive", "pid": 4100}  # listed before
    for after in ([theirs], [away], [old], []):                              # each refused
        with pytest.raises(Refused):
            guard.adopt_interactive([old], [old, *after], 4100)
    assert guard.started == []                                               # nothing adopted
    assert guard.adopt_interactive([old], [old, theirs, away, mine], 4100) == "sid:made-up-1"  # the run's own only
    assert guard.started == ["sid:made-up-1"]                                # once
    with pytest.raises(Refused):                                             # two candidates: never a guess
        RunGuard(FOLDER).adopt_interactive([], [mine, dict(mine, key="sid:made-up-5")], 4100)
    full = RunGuard(FOLDER)                                                  # the cap counts it
    full.started = ["0000000a", "0000000b"]                                  # two background rows started
    full.adopt_interactive([], [mine], 4100)                                 # and the interactive one
    with pytest.raises(Refused):                                             # the cap reached
        full.check_launch()


def bring_state(selected="sid:made-up-1", kind="interactive", control=True, cwd=str(FOLDER)):
    """A pushed state with an interactive row selected and its card."""
    card = {"kind": "elsewhere", "control": {"words": "bring it here", "armed": "made-up"} if control else None}
    return {"terminal": {"kind": None, "alive": False, "session": selected, "card": card},
            "view": {"selected": selected}, "rows": [{"key": selected, "cwd": cwd, "kind": kind}]}


def test_the_cards_control_is_clicked_only_on_a_session_of_the_runs_own_pty():
    # Catches: the person's own terminal session ended by the run (not adopted, another folder), a
    # background row «brought», or a click on a card with no control (it would land on whatever is there).
    cases = [(bring_state(), ()),                                            # not adopted
             (bring_state(cwd="/home/user/project"), ("sid:made-up-1",)),    # adopted, moved out of the folder
             (bring_state(kind="background"), ("sid:made-up-1",)),           # a background row
             (bring_state(control=False), ("sid:made-up-1",))]               # no control on the card
    for st, started in cases:                                                # each refused
        person, page = guarded(st, FakePage(focus="sessions"), started=started)
        refused(person.card_control())                                       # before anything is clicked
        assert page.sent == []                                               # nothing sent
    person, page = guarded(bring_state(), FakePage(focus="sessions"), started=("sid:made-up-1",))
    asyncio.run(person.card_control())                                       # allowed
    assert page.sent == [("click", 10, 10)]                                  # the control's middle, once


def test_the_panel_starts_only_haiku_with_an_effort():
    # Catches: a real run's start on another model than Haiku (a cost the run did not plan), or with the model or
    # the effort on auto (nothing named); another folder than the run's, or a worktree of it.
    for values in (box("sonnet · low"), box("low"), box("haiku"),            # another model; the model auto; the effort
                   box("haiku · ultra"), box("Auto"),                        # an effort of no list; both auto
                   box(folder=f"{FOLDER}-other"), box(edits="a copy of it")):  # another folder; a worktree
        person, page = guarded(state(kind=None), FakePage(focus="panel", values=values))  # our folder's panel
        refused(person.panel_start())                                        # refused
        assert page.sent == [] and person.guard.launching is False, values     # nothing sent
    for effort in ("low", "medium", "high", "xhigh", "max"):                 # every effort, on Haiku
        person, page = guarded(state(kind=None), FakePage(focus="panel", values=box(f"haiku · {effort}")))
        asyncio.run(person.panel_start())                                    # allowed
        assert page.sent == [("key", "Enter")], effort                       # Enter only

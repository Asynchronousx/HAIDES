"""The interlock of the real end-to-end checks: every action
the automatic person takes on a row, on the pane or in the new-session panel is checked against what this run
started, and refused BEFORE anything is sent. The window lists the person's own sessions too; attaching to one
whose process is not running would restart it, so a row of another folder, or one this run did not start,
is never clicked, typed into, stopped or deleted.

`RunGuard` holds the rules over plain values (the pushed state, the list's rows); `GuardedPerson` puts them in
front of every key and click of `person.AutoPerson`. Both are checked with fakes in `test_interlock.py`.
"""
from pathlib import Path                                                     # the throwaway folder

from ade.model.settings import EFFORTS                                       # a start's efforts
from tests.e2e.private_words import private_words                            # words never typed, a layer's own

CAP = 3                                                                      # sessions this run may start (the go: four
                                                                             # in all; three left for this run)
BAR_KEYS = frozenset({"n"})                                                  # the one key sent with the focus in the
                                                                             # list: it opens the panel, acts on no row
VALUES = """Object.fromEntries([...document.querySelectorAll('#panel .choice-fold')].filter((e) => e.offsetParent)
  .map((e) => [e.dataset.row, e.querySelector('.choice-value').dataset.whole]))"""  # New session's values, in words
HERE = "this folder"                                                         # `edits`: no worktree


class Refused(Exception):
    """An interlock did not hold: nothing was sent."""


class RunGuard:
    """What this run started, in its one folder, and the rules every action passes."""

    def __init__(self, folder: Path):
        """No session started yet."""
        self.folder = str(folder)                                            # the throwaway folder, absolute
        self.started: list[str] = []                                         # row keys this run started, in order
        self.launching = False                                               # a launch of this run is in the pane

    def check_launch(self) -> None:
        """Before a launch: never more than `CAP` sessions in one run."""
        if len(self.started) >= CAP:                                         # the go's cap
            raise Refused(f"{len(self.started)} sessions started already: the cap of {CAP} is reached")

    def adopt(self, before: "list[dict]", after: "list[dict]") -> "list[str]":
        """The background rows new in the folder between two reads of the list: started by this run."""
        known = {row["key"] for row in before}                               # who was there before the launch
        new = [r["key"] for r in after if r["kind"] == "background" and r["cwd"] == self.folder and r["key"] not in known]
        self.started += [key for key in new if key not in self.started]      # adopted, once each
        return new                                                           # what the launch made

    def adopt_interactive(self, before: "list[dict]", after: "list[dict]", pid: int) -> str:
        """The session this run started in a pty of its own (the «other terminal» of a bring): the one
        interactive row new in the folder between two reads whose `pid` is that pty's process, given by the caller.
        A row with another pid, of another folder, or listed before is never adopted; none, or more than one, is
        refused. Adopted, it counts against `CAP` as a background row does."""
        known = {row["key"] for row in before}                               # who was there before the run's pty
        new = [r for r in after if r["kind"] == "interactive" and r["cwd"] == self.folder and r["key"] not in known
               and r.get("pid") == pid]                                      # new here, and the run's own process
        if len(new) != 1:                                                    # none, or a guess between two
            raise Refused(f"no single interactive row new in {self.folder} with the pid {pid}: nothing adopted")
        key = new[0]["key"]                                                  # `sid:<sessionId>`
        if key not in self.started:                                          # once
            self.started.append(key)                                         # counts against the cap
        return key                                                           # adopted

    def check_bring(self, state: dict) -> None:
        """The one click a bring needs: the pane's card's control, only while the selected row is an
        interactive row this run adopted, listed in its folder, and the card carries a control."""
        row = self.check_row(state["rows"], state["view"]["selected"])       # ours, in the folder
        if row["kind"] != "interactive":                                     # a background row is never brought
            raise Refused(f"{row['key']} is not open in a terminal of this run: nothing is brought")
        card = state["terminal"]["card"]                                     # the pane's card
        if not card or not card.get("control"):                              # no control to press
            raise Refused("the pane's card carries no control")              # nothing clicked

    def check_row(self, rows: "list[dict]", key: str) -> dict:
        """A row this run started, listed now in its folder; anything else is refused."""
        row = next((r for r in rows if r["key"] == key), None)               # as listed now
        if key not in self.started:                                          # someone else's
            raise Refused(f"{key} was not started by this run")
        if row is None or row["cwd"] != self.folder:                         # gone, or moved out of the folder
            raise Refused(f"{key} is not listed in {self.folder}")
        return row                                                           # the row

    def check_typing(self, state: dict) -> None:
        """Keys typed into the pane: an attach of a session this run started, alive, selected, in the folder."""
        t, view = state["terminal"], state["view"]                           # the pane; the selection
        if t["kind"] != "attach" or not t["alive"]:                          # a launch, nothing, or an ended attach
            raise Refused(f"the pane is not a live attach (kind={t['kind']}, alive={t['alive']})")
        if t["session"] != view["selected"]:                                 # between a selection and its attach
            raise Refused("the pane's session is not the selected one")
        self.check_row(state["rows"], t["session"])                          # ours, in the folder

    def check_launch_pane(self, state: dict) -> None:
        """Keys typed into a launch in the pane (its trust dialog): only this run's own launch, while it runs."""
        t = state["terminal"]                                                # the pane
        if not self.launching or t["kind"] != "launch" or not t["alive"]:    # not this run's running launch
            raise Refused(f"the pane is not this run's launch (kind={t['kind']}, launching={self.launching})")

    def check_no_pty(self, state: dict) -> None:
        """A key pressed while the focus may be in the terminal: there must be no pty, so nothing can reach one."""
        if state["terminal"]["kind"] is not None:                            # a pty runs in the pane
            raise Refused(f"a pty runs in the pane ({state['terminal']['kind']}): the key could reach it")

    @staticmethod
    def check_text(text: str) -> None:
        """One printable line holding none of the private words (`private_words`: an optional layer's own, in any
        case; none without one)."""
        words = [word.lower() for word in private_words()]                   # never typed into a session
        if not text or any(word in text.lower() for word in words) or any(ord(c) < 0x20 or ord(c) == 0x7F for c in text):
            raise Refused(f"not a text this run types: {text!r}")            # refused: the message says why


class GuardedPerson:
    """The automatic person with the interlock in front of every action. `state` reads the backend's pushed state
    now; `rows` reads the list now (both as plain values)."""

    def __init__(self, person, guard: RunGuard, state, rows):
        """Nothing sent yet."""
        self.person, self.guard, self.state, self.rows = person, guard, state, rows  # the browser; the rules; the reads

    async def reserved_chord(self, key: str, modifiers: int) -> None:
        """The reserved chord, pressed while no pty runs (it unfolds the manager; nothing reaches a session)."""
        self.guard.check_no_pty(self.state())                                # no pty: nothing can be written
        await self.person.key(key, modifiers)                                # the chord

    async def bar_key(self, key: str, text: "str | None" = None) -> None:
        """A key of the key map, with the focus in the session list and no pty: only `n`, which acts on no row
        (`d`, `s`, `r`, ↵ or an arrow would act on, or pass over, the selected row, the person's own)."""
        if key not in BAR_KEYS:                                              # a key that acts on a row
            raise Refused(f"the key {key!r} is never sent from the list: it would act on the selected row")
        self.guard.check_no_pty(self.state())                                # no pty
        await self._focus_in("sessions")                                     # the list, not the terminal
        await self.person.page.key(key, 0, text)                             # the key map's key

    async def panel_click(self, selector: str) -> None:
        """A click on an element of the open new-session panel."""
        await self._panel_open()                                             # the panel is shown
        box = await self.person.page.eval(f"(() => {{ const r = document.querySelector('#panel {selector}')"
                                          ".getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
        await self.person.page.mouse(box[0], box[1])                         # inside the panel only

    async def panel_type(self, text: str) -> None:
        """Typed into a field of the open panel (the focus inside `#panel`)."""
        await self._focus_in("panel")                                        # never the terminal or the list
        await self.person.page.type_text(text)                               # the folder's path

    async def panel_start(self) -> None:
        """Enter in the panel, only when the folder it would start in is the run's throwaway folder and the model it
        would run is Haiku, with an effort (a real run's sessions are on Haiku)."""
        await self._focus_in("panel")                                        # never the terminal or the list
        values = await self.person.page.eval(VALUES)                         # what the box says, value by value
        if Path(values["in"]).expanduser() != Path(self.guard.folder) or values.get("edits", HERE) != HERE:
            raise Refused(f"the panel would start in another folder: {values!r}")
        model, _, effort = values["model"].partition(" · ")                  # what it would run with
        if model != "haiku" or effort not in EFFORTS:                        # another model, or none chosen
            raise Refused(f"the panel would not start haiku with an effort: {values!r}")
        self.guard.check_launch()                                            # the cap, counted before the launch
        self.guard.launching = True                                          # the launch about to show is ours
        await self.person.page.key("Enter")                                  # start

    async def launch_key(self, key: str) -> None:
        """A key typed into this run's launch in the pane (its trust dialog, rule a)."""
        self.guard.check_launch_pane(self.state())                           # ours, running
        await self._focus_in("term")                                         # the terminal has the focus
        await self.person.page.key(key)                                      # the key

    async def focus_terminal(self) -> None:
        """Put the focus in the terminal (no key, no click: nothing is sent), when it shows this run's session."""
        self.guard.check_typing(self.state())                                # ours, live, selected, in the folder
        await self.person.page.eval("window.__ade.focus()")                  # the widget's textarea

    async def session_key(self, key: str, modifiers: int = 0, text: "str | None" = None) -> None:
        """A key typed into the attached session of this run."""
        self.guard.check_typing(self.state())                                # ours, live, selected, in the folder
        await self._focus_in("term")                                         # the terminal has the focus
        await self.person.page.key(key, modifiers, text)                     # the key

    async def session_type(self, text: str) -> None:
        """A line of printable text typed into the attached session of this run (no Enter)."""
        self.guard.check_text(text)                                          # no framework command, one line
        self.guard.check_typing(self.state())                                # ours, live, selected, in the folder
        await self._focus_in("term")                                         # the terminal has the focus
        await self.person.page.type_text(text)                               # key by key

    async def session_paste(self, text: str) -> None:
        """A paste into the attached session of this run (the widget's own paste handler)."""
        self.guard.check_text(text)                                          # no framework command, one line
        self.guard.check_typing(self.state())                                # ours, live, selected, in the folder
        await self._focus_in("term")                                         # the terminal has the focus
        await self.person.paste(text)                                        # as the browser fires it

    async def card_control(self) -> None:
        """A click on the pane's card's control, only while `RunGuard.check_bring` holds: a session of
        this run's own pty, selected. The run clicks it twice (the first press only arms it)."""
        self.guard.check_bring(self.state())                                 # ours, interactive, a control
        box = await self.person.page.eval("(() => { const r = document.querySelector('#session-tab .pane-card-control')"
                                          ".getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; })()")
        await self.person.page.mouse(box[0], box[1])                         # the control's middle

    async def _focus_in(self, region: str) -> None:
        """Refuse unless the keyboard focus is inside the region `region` (by its id)."""
        inside = await self.person.page.eval(f"document.getElementById({region!r}).contains(document.activeElement)")
        if not inside:                                                       # the key would go somewhere else
            raise Refused(f"the focus is not in #{region}")                  # nothing sent

    async def _panel_open(self) -> None:
        """Refuse unless the new-session panel is shown."""
        if not await self.person.page.eval("!document.getElementById('panel').hidden"):  # closed
            raise Refused("the new-session panel is not open")               # nothing sent

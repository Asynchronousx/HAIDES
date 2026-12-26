"""The scene `leading` (`--scene leading`, after the scenes that give the rows): one session leads the others, and a test
says how its orders stand. Who leads is the real `usecases/lead.Lead`, by the real commands, but that the session
named in the file `refuses` has no id yet. What the page is told of the orders is
the file `lead.json` in the app's own folder, read a few times a second: `given` (session → state, or state and why it waits), `orders`,
`needs` (kind, session), `held`, `unheard`, `stopped` (a session that led when the app was closed). A yes empties `needs` there.
"""
from __future__ import annotations

import asyncio                                                               # the file is looked at behind the app
import json
from pathlib import Path                                                     # the app's folder

from ade import launcher                                                     # the composition the app runs
from ade.usecases.lead import Lead                                           # the real one

LOOKS_S = 0.05                                                               # between two looks at the file


class MadeUpLead(Lead):
    """`Lead` whose orders are the file's."""

    def __init__(self, folder: Path, parts, hub, file, allowed):
        """`folder`: where the two files are."""
        self._path, self._was = folder / "lead.json", None
        super().__init__(parts, hub, file, allowed)

    def _called(self, row):
        """Its id, but for the session that the file names."""
        refused = self._path.with_name("refuses")
        return None if refused.exists() and refused.read_text() == row.key else super()._called(row)

    async def load(self) -> None:
        """As the real one, then the file is looked at until the app ends."""
        await super().load()
        self._keep(self._looks())

    async def _looks(self) -> None:
        """Each change of the file is pushed."""
        while not self._closed:
            if self._said() != self._was:
                self._was = self._said()
                self._push()
            await asyncio.sleep(LOOKS_S)

    _closed = False

    async def close(self) -> None:
        """No more looks."""
        self._closed = True
        await super().close()

    def _said(self) -> dict:
        """The file, or nothing."""
        return json.loads(self._path.read_text()) if self._path.exists() else {}

    def _push(self) -> None:
        """The real state, its orders the file's."""
        super()._push()
        said, state = self._said(), self._hub.state().get("lead")
        if state is None and "stopped" in said:
            self._hub.put("lead", {"session": said["stopped"], "since": 0.0, "orders": 0, "given": [], "needs": None,
                                   "stopped": True, "held": "", "unheard": ""})
        elif state is not None and not state["stopped"]:
            given = [{"session": key, "order": n, "state": one if isinstance(one, str) else one[0],
                      "why": "" if isinstance(one, str) else one[1]}
                     for n, (key, one) in enumerate(said.get("given", {}).items(), 1)]
            needs = said.get("needs")
            self._hub.put("lead", {**state, "given": given, "orders": said.get("orders", 0), "held": said.get("held", ""),
                                   "unheard": said.get("unheard", ""),
                                   "needs": needs and {"kind": needs[0], "session": needs[1]}})

    def yes(self, key: str, kind: str) -> None:
        """What is asked of that session is answered."""
        needs = self._said().get("needs") or [None, None]
        if needs != [kind, key]:
            raise ValueError("nothing is asked of that session any more")
        self._answered()

    def no(self, key: str, kind: str) -> None:
        """The same, answered with no."""
        self.yes(key, kind)

    def _answered(self) -> None:
        """Nothing is asked now."""
        fresh = self._path.with_suffix(".tmp")
        fresh.write_text(json.dumps({**self._said(), "needs": None}))
        fresh.replace(self._path)
        self._push()

    def out(self):
        """The lead, and how many of the file's orders are out."""
        row = None if self._now is None else self._row(self._now.desk.lead)
        orders = sum(one in ("typed", "waits", "working", "asks_you") for one in self._said().get("given", {}).values())
        return (row, orders) if row is not None and orders else None

    async def lead_off(self):
        """As the real one; a word of the last run is said no more."""
        if self._now is None and "stopped" in self._said():
            self._path.unlink()
            return self._push()
        return await super().lead_off()


def prepare(adapters, root: Path) -> None:
    """`launcher.Lead` made over the file of this app's folder."""
    launcher.Lead = lambda parts, hub, file, allowed: MadeUpLead(root, parts, hub, file, allowed)

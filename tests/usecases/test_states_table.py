"""What a person is told of a session that works, whichever CLI it runs: its turn ends, fails, dies with its program, or
asks. One table for every CLI in its own words, with the session where nobody looks at it: behind another one, folded
away in a group, in a window of its own behind the main one or in front, and while HAIDES was closed.

The words are those that each CLI was recorded with (`tests/fixtures/terminal-cuts.json`), and for a turn that fails the
protocol's (`docs/your-cli.md`). What Claude Code lists of a session whose process died in mid-turn is not recorded, so
that one square is not here.
"""
import asyncio                                                               # the app is one loop

import pytest                                                                # the table

from tests.fakes.parent_link import FakeParentLink                           # who makes the windows
from tests.usecases.apart_rig import Window, do                              # a session's own window
from tests.usecases.held_app_rig import HeldApp                              # a CLI whose terminals the app keeps
from tests.usecases.rig import DROP, Rig, entry                              # Claude Code's sessions

A, B = "0000000a", "0000000b"                                                # the one that is told of; one in front
LISTS = {"works": dict(state="working", status="busy"), "ends": dict(state="done", status="idle"),
         "fails": dict(state="failed", status=DROP, pid=DROP),
         "asks": dict(state="blocked", status="waiting", waitingFor="permission prompt")}  # as Claude Code lists it
SAYS = {"Codex": ("done", "permission", "codex"), "Antigravity": ("done", "permission", "antigravity"),
        "OpenCode": ("idle", "permission", "opencode"), "Pi": ("done", "question", "pi"),
        "Deep Agents Code": ("done", "permission", "deepagents-code")}        # the end; what it asks; who
PLACES = ("behind another", "folded away", "its window behind", "its window in front", "HAIDES closed")
READS = {"ends": (["finished"], "ready", "ready"), "fails": (["failed"], None, "dim"),
         "asks": (["needs"], None, "orange"),
         "dies": (["failed"], "stopped on an error", "dim")}                 # notices, words, dot
WORDS = {("fails", "Claude Code"): "failed", ("asks", "Pi"): "asks a question", ("asks", ""): "needs approval",
         ("fails", ""): "stopped on an error"}                               # where a CLI has its own; "": every other


def expected(cli: str, what: str, place: str) -> tuple:
    """The square, written out: one rule, and the two places that differ from it."""
    kinds, words, tone = READS[what]
    words = words or WORDS.get((what, cli)) or WORDS[(what, "")]
    if place == "its window in front" and what == "ends":                    # its person has seen it end: the notice is
        return kinds, "", "dim"                                              # passed by the page (`js/notify`)
    if place == "HAIDES closed" and what == "dies":                          # nobody heard it: its terminal opens on
        return [], "at rest", "dim"                                          # nothing, and that is all there is to know
    return kinds, words, tone


class Listed:
    """A session of Claude Code: the list says what it does."""

    def __init__(self, root, cli: str):
        """Two sessions; the first one works."""
        self.root, self.rig, self.key, self.front = root, Rig(root, self._as("works"), parent=FakeParentLink()), A, B

    @staticmethod
    def _as(what: str) -> list:
        """What is listed."""
        return [entry(A, **LISTS[what]), entry(B)]

    async def begins(self) -> None:
        """Read, and shown."""
        await self.rig.sessions.poll_once()
        self.rig.join()
        await do(self.rig, "select", session=B, open=True)

    async def does(self, what: str) -> None:
        """The next read says so."""
        self.rig.cli.entries = self._as(what)
        await self.rig.sessions.poll_once()

    async def closed_while(self, what: str) -> None:
        """HAIDES ends, it goes on, and HAIDES starts again."""
        await self.rig.backend.ready.flush()
        store, view = self.rig.adapters.ready, self.rig.hub.view
        self.rig = Rig(self.root, self._as(what), ready=store)
        self.rig.hub.apply(lambda _: view)
        await self.rig.backend.ready.load()
        await self.rig.sessions.poll_once()

    async def waits(self) -> None:
        """A moment."""
        await self.rig.clock.advance(1)

    async def ends(self) -> None:
        """Nothing runs."""


class Held:
    """A session of a CLI whose terminal the app keeps: its program says what it does."""

    def __init__(self, root, cli: str):
        """Not begun."""
        self.root, self.rig = root, HeldApp(root)
        over, asks, app = SAYS[cli]
        self.words = {what: f"state={word}" for what, word in (
            ("works", f"working:app={app}"), ("ends", f"{over}:app={app}"), ("fails", f"error:app={app}"),
            ("asks", f"blocked:app={app}:kind={asks}"))}

    async def begins(self) -> None:
        """Two sessions; the first one works, the second is in front."""
        await self.rig.begin()
        self.rig.join()
        self.key, self.front = await self.rig.started(), await self.rig.started(prompt="another one")
        self.rig.says("state=done")
        self.its = self.rig.terminals[0]
        self.rig.says(self.words["works"], self.its)
        await self.rig.do("select", session=self.front, open=True)
        await self.waits()

    async def does(self, what: str) -> None:
        """Its program says so, or is gone."""
        self.its.end(-9) if what == "dies" else self.rig.says(self.words[what], self.its)
        await self.waits()

    async def closed_while(self, what: str) -> None:
        """HAIDES ends; its server goes on; HAIDES starts again and opens its terminal."""
        old = self.rig
        await old.end()
        await old.backend.ready.flush()
        self.rig = app = HeldApp(self.root, old)
        app.adapters.ready.__dict__.update(old.adapters.ready.__dict__)      # the same file
        app.hub.apply(lambda _: old.hub.view)
        await app.backend.ready.load()
        await app.begin()
        await app.until(lambda: any(self._of(one) for one in app.terminals), 0.05)
        self.its = next(one for one in app.terminals if self._of(one))
        await self.does(what)

    def _of(self, terminal) -> bool:
        """Whether this terminal is the first session's: the other one's was opened last before."""
        own = next(row for row in self.rig.sessions.rows() if row.key == self.key).raw["id"]
        return terminal.opened is not None and own in terminal.opened.argv

    async def waits(self) -> None:
        """A moment."""
        await self.rig.passes(1)

    async def ends(self) -> None:
        """Every terminal closed."""
        await self.rig.end()


async def seen(one, place: str, what: str) -> tuple:
    """What a person is told, with the session there: the notices of it, its words, its dot."""
    await one.begins()
    if place == "folded away":
        made = await do(one.rig, "group", session=one.key)
        await do(one.rig, "group-set", group=made["group"], folded=True)
    if place.startswith("its window"):
        await do(one.rig, "out", session=one.key)
        window = Window(one.rig, one.key, front=place.endswith("front"))
        await one.waits()
        if isinstance(one, Listed):
            one.rig.ptys[-1].emit(b"its screen")
    before = 0 if place == "HAIDES closed" else len(one.rig.hub.state()["events"])
    await (one.closed_while if place == "HAIDES closed" else one.does)(what)
    await one.waits()
    await one.rig.sessions.poll_once(one.key)                                # nothing is told twice
    state = one.rig.hub.state()
    row = next(row for row in state["rows"] if row["key"] == one.key)
    kinds = [event["kind"] for event in state["events"][before:] if event["key"] == one.key]
    await one.ends()
    return kinds, row["words"].partition(",")[0], row["tone"]


@pytest.mark.parametrize("cli, place, what", [
    (cli, place, what) for cli in ("Claude Code", *SAYS) for place in PLACES for what in READS
    if (cli, what) != ("Claude Code", "dies")])                              # not recorded: as said at the top
def test_every_cli_tells_the_same_everywhere(tmp_path, cli, place, what):
    # Catches: a turn whose end is told for one CLI and not for another, or that depends on where its session stands.
    one = (Listed if cli == "Claude Code" else Held)(tmp_path, cli)
    assert asyncio.run(seen(one, place, what)) == expected(cli, what, place)

"""What the tests of a move share: two accounts of one made-up CLI beside Claude Code, that keep sessions as a CLI does.
A stop ends a process, a restart begins it again, and a carried conversation is a new session of the other account, so
that a test can count, at every read of either list, how many sessions of one conversation live and how many a page draws.
"""
from __future__ import annotations

import asyncio
import functools                                                              # a test written as a coroutine
from dataclasses import replace                                              # a session whose process ended or began
from pathlib import Path

from ade.model.session import Row
from ade.model.source import BACKGROUND, DELETE, LINE, LOGS, RESTART, STOP, Capabilities, full_key, own_row
from ade.model.claude.entry import row_from_entry
from tests.fakes.parent_link import FakeParentLink                           # who makes the windows
from tests.fakes.source import FakeSource
from tests.usecases.rig import Rig, entry

HOME_ONE, WORK = "one", "two"                                                # the ids of the two accounts
FOLDER = "/home/user/project-1"                                              # where the session works
CARRIES = Capabilities(LINE, resume=(BACKGROUND,), acts=frozenset({STOP, RESTART, DELETE, LOGS}), trust=True,
                       carry=True)                                           # all that a move needs
FIRST = "0000000a"                                                           # the session that moves


def on_a_loop(test):
    """A test written as a coroutine, run on a loop of its own."""
    @functools.wraps(test)
    def run(*args, **fields):
        """To its end."""
        return asyncio.run(test(*args, **fields))
    return run


class Account(FakeSource):
    """An account that keeps its sessions: what is run and asked changes them."""

    def __init__(self, id: str, can: Capabilities = CARRIES):
        """No session yet."""
        super().__init__(id, can)
        self.next = 0x100 if id == HOME_ONE else 0x200                       # the number of its next session
        self.silent = False                                                  # a line that says nothing of its session
        self.late = 0                                                        # reads before a new session is listed
        self.stubborn = False                                                # a stop that ends nothing
        self.waiting: tuple[Row, ...] = ()                                   # begun, not listed yet
        self.clock = None                                                    # the app's: when a session began
        self.watch = None                                                    # told at every read

    def begin(self, name: str | None, folder: str = FOLDER, **fields) -> Row:
        """A session of its own, listed at once or after `late` reads."""
        self.next += 1
        id = f"{self.next:08x}"
        row = own_row(row_from_entry(entry(id, cwd=folder, name=name, startedAt=int(self.clock.now() * 1000), **fields)))
        self.files[row.session_id] = f"/{self.source.id}/{row.session_id}.jsonl"
        if self.late:
            self.waiting += (row,)
        else:
            self.rows += (row,)
        return row

    async def read_rows(self):
        """As it is now, and whoever watches is told."""
        if self.waiting:
            self.late -= 1
            if self.late <= 0:
                self.rows, self.waiting = self.rows + self.waiting, ()
        if self.watch is not None:
            self.watch()
        return await super().read_rows()

    async def run(self, line):
        """A carried conversation begins a session; the answer says its id, unless `silent`."""
        ran = await super().run(line)
        if line.argv[1] != "carry" or ran.code != 0:
            return ran
        name = line.argv[line.argv.index("--name") + 1] if "--name" in line.argv else None
        row = self.begin(name, line.cwd)
        return ran if self.silent else replace(ran, stdout=f"begun {row.id} (idle)\n")

    async def act(self, verb, row):
        """The process ends, or begins, or the session goes."""
        ran = await super().act(verb, row)
        if ran.code != 0 or self.stubborn:
            return ran
        if verb == DELETE:
            self.rows = tuple(one for one in self.rows if one.key != row.key)
        elif verb in (STOP, RESTART):
            pid = None if verb == STOP else 7000 + int(row.key, 16)
            self.rows = tuple(replace(one, pid=pid, state="done", status="idle" if pid else None, waiting_for=None)
                              if one.key == row.key else one for one in self.rows)
        return ran


class Two(Rig):
    """The backend with both accounts; `one` has the session FIRST, at rest and alive, unless told otherwise."""

    def __init__(self, root: Path, before: "Two | None" = None, can: Capabilities = CARRIES, **fields):
        """`before`: the app's run before this one, whose accounts and files are still there."""
        kept = {} if before is None else {"record": before.adapters.record}
        super().__init__(root, [], parent=FakeParentLink(), **kept)
        self.one, self.two = (Account(HOME_ONE), Account(WORK, can)) if before is None else (before.one, before.two)
        for account in (self.one, self.two):
            account.clock = self.clock
            self.backend.sources.add(account)
        if before is None:
            first = own_row(row_from_entry(entry(FIRST, cwd=FOLDER, name="the bill", **fields)))
            self.one.rows, self.one.files = (first,), {first.session_id: "/one/first.jsonl"}
        else:
            self.adapters.carry.kept = before.adapters.carry.kept            # its file
            self.adapters.lines.lines = before.adapters.lines.lines          # what nobody saw
            self.adapters.groups.groups = before.adapters.groups.groups
        self.seen: list[tuple[int, int]] = []                                # (alive, drawn) at each read
        self.one.watch = self.two.watch = self.count
        self.carrying = self.backend.carrying

    async def begin(self) -> "Two":
        """As a start of the app does: what was kept, the first reads, then the move that was cut short."""
        await self.sessions.load_record()
        await self.terminal.kept.load()
        await self.carrying.load()
        await self.read()
        self.carrying.begin()
        return self

    async def read(self) -> None:
        """One read of each list."""
        for id in (HOME_ONE, WORK):
            await self.sessions.poll_once(full_key(id, ""))

    def alive(self) -> int:
        """The sessions with a process, of both accounts."""
        return sum(row.pid is not None for row in self.one.rows + self.two.rows + self.two.waiting + self.one.waiting)

    def drawn(self) -> list[Row]:
        """The rows a page draws."""
        return [row for row in self.sessions.shown_rows() if row.kind == "background"]

    def count(self) -> None:
        """Kept at each read of a list."""
        self.seen.append((self.alive(), len(self.drawn())))

    async def until(self, task: asyncio.Task, seconds: int = 400) -> object:
        """The end of `task`, with the clock going on as it waits."""
        for _ in range(seconds):
            for _ in range(20):                                              # what goes on without the clock
                await asyncio.sleep(0)
            if task.done():
                break
            await self.clock.advance(1.0)
        assert task.done(), "it waits for something that does not come"
        return task.result()

    async def carry(self, to: str = WORK, key: str | None = None, stop: bool = False) -> Row:
        """The session moves, as the command asks it."""
        row = self.drawn()[0] if key is None else next(row for row in self.drawn() if row.key == key)
        return await self.until(asyncio.ensure_future(self.carrying.carry(row, full_key(to, ""), stop)))

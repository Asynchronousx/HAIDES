"""Two accounts that go on with ONE conversation: the rig of a move (`carry_rig`), with sessions that keep their id and
texts that both accounts hold. A session that is started where a row of it rests wakes that row; started while it runs
anywhere it still starts, as Claude Code does, and `twice` then says so.
"""
from __future__ import annotations

from dataclasses import replace
from pathlib import Path

from ade.model.claude.entry import row_from_entry
from ade.model.conversation import Said
from ade.model.source import DELETE, own_row
from tests.fakes.same import FakeSame
from tests.fakes.source import FakeConversations
from tests.usecases.carry_rig import CARRIES, HOME_ONE, WORK, Account, Two
from tests.usecases.rig import entry


class History(FakeConversations):
    """What its account can read of the texts: a prompt in each, and the last answer, at the instant a test gives."""

    def __init__(self, same: FakeSame):
        """Nobody has answered."""
        super().__init__()
        self.same, self.answer = same, None

    async def read(self, conversation, since=None, agent=None):
        """One that stands here has had its first prompt."""
        written = agent is None and self.error is None and conversation in self.same.texts
        return Said(prompt=True, answer=self.answer) if written else await super().read(conversation, since, agent)


class SameAccount(Account):
    """An account that knows the way."""

    def __init__(self, id: str, can=CARRIES):
        """`copies`: a line of it begins a copy; `twin` is the other account."""
        super().__init__(id, can)
        self.same, self.twin, self.copies = FakeSame(id), None, False
        self.conversations = History(self.same)                              # as every such CLI's can be read
        self.words = "backgrounded {id}\n"                                   # what its CLI answers
        self.twice = 0                                                       # starts beside a session that ran

    async def carries(self, row):
        """Where its text stands."""
        return await self.same.file(row.session_id)

    async def run(self, line):
        """`go` starts the conversation here, under its own id."""
        if line.argv[1] != "go":
            return await super().run(line)
        self.lines.append(line)
        ran = self._answer("run", line)
        if ran.code != 0:
            return ran
        talk, mode = line.argv[2], line.argv[3] if len(line.argv) > 3 else None
        self.twice += any(row.session_id == talk and row.pid for row in self.rows + self.twin.rows)
        if self.copies:
            row = self.begin("the bill", line.cwd)
            return replace(ran, stdout=self.words.format(id=row.id, talk=row.session_id))
        id, rests = talk[-8:], [row for row in self.rows if row.session_id == talk]
        assert not (rests and mode), "an option would have begun a copy"
        fields = {"pid": 9000 + int(id, 16), "state": "blocked", "status": "idle"}
        row = replace(rests[0], **fields) if rests else own_row(row_from_entry(
            entry(id, cwd=line.cwd, name="the bill", startedAt=int(self.clock.now() * 1000), **fields)))
        if mode:
            self.same.kept[row.key] = replace(await self.same.stood(row), mode=mode, folder=line.cwd)
        if self.late:
            self.waiting += (row,)
        self.rows = tuple(one for one in self.rows if one.session_id != talk) + (() if self.late else (row,))
        return ran if self.silent else replace(ran, stdout=self.words.format(id=row.id, talk=talk))

    async def act(self, verb, row):
        """A row that is taken away leaves its text."""
        ran = await super().act(verb, row)
        if verb == DELETE and ran.code == 0:
            self.same.kept.pop(row.key, None)
        return ran

    def says(self, talk: str, word: str) -> None:
        """One more line of the conversation, from a session of this account; its turn has ended."""
        self.same.texts[talk].append(word)
        self.rows = tuple(replace(row, state="done") if row.session_id == talk else row for row in self.rows)


class One(Two):
    """The backend with two such accounts, one of which has the conversation TALK."""

    def __init__(self, root: Path, before: "One | None" = None, **fields):
        """As `Two`."""
        super().__init__(root, before, **fields)
        if before is None:
            for name in (HOME_ONE, WORK):
                self.backend.sources.remove(name)
            self.one, self.two = SameAccount(HOME_ONE), SameAccount(WORK)
            self.one.twin, self.two.twin = self.two, self.one
            for account in (self.one, self.two):
                account.clock, account.watch = self.clock, self.count
                self.backend.sources.add(account)
            first = own_row(row_from_entry(entry("0000000a", cwd="/home/user/project-1", name="the bill", **fields)))
            self.one.rows, self.talk = (first,), first.session_id
            self.one.same.texts[self.talk] = ["one"]
        else:
            self.talk = before.talk
        self.one.watch = self.two.watch = self.count

    @property
    def twice(self) -> int:
        """How often a second one was started beside one that ran."""
        return self.one.twice + self.two.twice

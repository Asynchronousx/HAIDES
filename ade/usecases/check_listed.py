"""The check of a coding CLI that lists its sessions itself (`haides --check-cli`), by the app's own source for such a
CLI: one session is started by the CLI's line, watched in its list, shown as the pane shows it, stopped, opened again
and deleted. What became of it is told as findings, one for each thing the app does (`model/cli_check/listed`).

No other session is touched, ever: where the list cannot tell which one was started, nothing is done to any. Nothing is
typed, and nothing is sent to a model but a prompt that the person gave, on the CLI's own line.
"""
from __future__ import annotations

from typing import AsyncIterator, Callable                                   # the findings; what an act is to bring

from ade.model.cli_check import findings as tells                            # what is said of any CLI
from ade.model.cli_check import listed                                       # and of one with a list
from ade.model.cli_check.findings import AGAIN, GOES_ON, Finding, Opened, Printed, untried  # lines; the facts
from ade.model.cli_check.heard import Heard                                  # what the list said
from ade.model.cli_check.listed import DELETES, READS, STOPS, Act, Begun, Look, New, Read  # what its lines did
from ade.model.cli_check.rest import STANDS_S, over                          # how long each is watched
from ade.model.command_line import CliError                                  # a list that failed
from ade.model.row import Row                                                # a session
from ade.model.source import DELETE, LOGS, STOP, Start                       # what is asked of the source
from ade.usecases.check_bench import SOURCE, Asked, Bench, Outside           # what every check has at hand
from ade.usecases.lifecycle import NEW_ENTRY_READS, NEW_ENTRY_WAIT_S         # how the app looks for what it started
from ade.usecases.listed_source import ListedSource                          # the CLI, as the app has it
from ade.usecases.overheard import Overheard                                 # a terminal that is listened to

START_S = 30.0                                                               # for the line that starts a session
BETWEEN_S = 0.5                                                              # between two answers of the list, while
#                                                                              the session is watched
CLOSED, STOPPED = "after its window had been closed", "after it had been stopped"  # when it was opened again


class ListedCheck:
    """One check, used once: `findings`, then `end` whatever happened."""
    needed = listed.NEEDED                                                    # for the CLI to be of use

    def __init__(self, asked: Asked, outside: Outside):
        """Nothing runs yet."""
        self._asked, self._bench, self._host = asked, Bench(asked, outside), outside.host  # what, and by what
        self._source = ListedSource(asked.described, self._bench.parts, id=SOURCE)  # the CLI, as the app has it
        self._prompted = asked.prompt is not None
        self._before: Read | None = None                                     # its list, when a session was started
        self._own: tuple[str, ...] = ()                                      # the ids of what was new in it then
        self._looks = 0                                                      # how often a session was opened
        self.left: tuple[str, ...] = ()                                      # what is there still after it, in words

    async def program(self) -> str | None:
        """Where its program is; None when it is not there (`Bench.program`)."""
        return await self._bench.program()

    @property
    def running(self) -> tuple[int, ...]:
        """The programs that have not ended yet though their window is closed (`Bench.running`)."""
        return self._bench.running

    @property
    def keeps(self) -> bool:
        """Whether a session of this check may go on in its folder."""
        return bool(self.left)

    async def findings(self) -> AsyncIterator[Finding]:
        """Each as soon as it is known; always all of them, in the order of `listed.WHAT`."""
        described = self._asked.described
        if await self.program() is None:                                     # nothing can be tried
            for finding in listed.none_of(described):
                yield finding
            return
        before = await self._read()
        yield listed.lists(described, before)
        begun = None if before.wrong else await self._begun(before)          # None: not tried
        yield (begins := listed.begins(described, before, begun, self._prompted))
        if begins.works:                                                     # there is one, and it is known which
            async for finding in self._of(begun.new.here[0]):
                yield finding
        else:
            for what in listed.OF_ONE:
                yield untried(what, "", "there is no session to try it with")
        yield tells.view(described, await self._overview())
        yield tells.models(described, *await self._bench.models())
        yield tells.signed(described, await self._bench.signed())

    async def end(self) -> None:
        """Every terminal of this check is closed, and its list asked once more for what is left of it."""
        await self._bench.views.end_all()
        if self._before is None:                                             # none was started
            return
        last = await self._read()
        own = self._own or tuple(row.key for row in self._new(last).here)    # ended before it was known which
        self.left = tuple(f"The session of this check is still in its list: {id}" for id in own
                          if last.wrong or last.of(id) is not None) or (
            ("What this check has started may still be in its list, which cannot be read.",) if last.wrong else ())

    # ---- a session, from its start to its end ---------------------------------------------------------------------
    async def _begun(self, before: Read) -> Begun | None:
        """A session started by its line, in a terminal as a person starts one, and looked for in the list as the app
        looks for it. None where the file has no such line."""
        asked, by = self._asked, self._asked.described.sessions
        if (by.prompt if self._prompted else by.start) is None:
            return None
        self._before = before
        line = self._source.start_line(Start(asked.folder, "dark", asked.prompt))
        opened = await self._bench.shown("start", line, lambda ear: self._bench.since(ear.began) >= START_S)
        new = self._new(await self._read())
        for _ in range(NEW_ENTRY_READS - 1):                                 # it may be listed a moment later
            if new.here or opened.code != 0:                                 # found; or the line itself says no
                break
            await self._bench.rest(NEW_ENTRY_WAIT_S)
            new = self._new(await self._read())
        self._own = tuple(row.key for row in new.here)
        return Begun(opened, new)

    async def _of(self, row: Row) -> AsyncIterator[Finding]:
        """What is told of the session that was started."""
        acts, id = self._source.source.can.acts, row.key
        told, last = await self._watched(row)
        yield listed.says(told, last is None and not told.lost, self._prompted)
        yield listed.waits(told, self._prompted)
        if last is None:                                                     # nobody can do anything with it
            for what in (AGAIN, GOES_ON, READS, STOPS, DELETES):
                yield untried(what, "", listed.UNREAD if told.lost else listed.NO_MORE)
            return
        looks = [await self._look(last)]
        await self._bench.rest(STANDS_S)                                     # what ends with a window has had its time
        after = await self._read()
        now = after.of(id)
        if now is None:
            yield listed.again(tuple(looks))
            yield listed.goes_on(last, looks[0], after)
            for what in (READS, STOPS, DELETES):
                yield untried(what, "", listed.UNREAD if after.wrong else listed.NO_MORE)
            return
        looks.append(await self._look(now, CLOSED))
        printed = await self._output(now) if LOGS in acts else None
        stopped = await self._act(STOP, now, lambda row: row is None or row.pid is None) \
            if STOP in acts and now.pid is not None else None                # the app stops only what runs
        stops = listed.stops(STOP in acts, now, stopped)
        if stops.works:                                                      # it can be taken up again
            looks.append(await self._look(stopped.after.of(id), STOPPED))
        yield listed.again(tuple(looks))
        yield listed.goes_on(last, looks[0], after)
        yield listed.reads(printed, self._prompted)
        yield stops
        if stopped is not None and not stopped.after.wrong and stopped.after.of(id) is None:
            yield untried(DELETES, "", listed.NO_MORE)                       # that was all it took
            return
        yield listed.deletes(now, await self._act(DELETE, now, lambda row: row is None) if DELETE in acts else None)

    async def _watched(self, row: Row) -> tuple[Heard, Row | None]:
        """What its list says of it until there is nothing more to wait for (`model/cli_check/rest`), and its last
        entry; None when the list has none that can be read."""
        told, began, spoke = Heard(), self._bench.clock.monotonic(), self._bench.clock.monotonic()
        while True:
            read = await self._read()
            before, told = told, listed.heard(told, row.key, read)
            if told.said != before.said:                                     # another state
                spoke = self._bench.clock.monotonic()
            now = read.of(row.key)
            if now is None or over(told, now.state, self._bench.since(began), self._bench.since(spoke),
                                   self._prompted):
                return told, now
            await self._bench.rest(BETWEEN_S)

    async def _look(self, row: Row, after: str = "") -> Look:
        """The session opened as the pane opens it, until there is something to read, and its window closed again.
        `after`: what was done to it before."""
        self._looks += 1
        name = f"window {self._looks}"                                       # the pane waits for none before it either
        opened = await self._bench.shown(name, self._source.open_line(row), self._drawn)
        await self._bench.closed(name)
        return Look(opened, after, None if self._asked.prompt is None else opened.heard.shows(self._asked.prompt))

    async def _output(self, row: Row) -> Printed:
        """What its line prints that gives its last output."""
        ran = await self._source.act(LOGS, row)
        return Printed(ran.line.argv, ran.code, ran.stdout if ran.code == 0 else ran.stderr or ran.stdout)

    async def _act(self, verb: str, row: Row, holds: Callable[[Row | None], bool]) -> Act:
        """One of its lines run on the session, and the list then, which may need a moment until this `holds`."""
        ran = await self._source.act(verb, row)
        after = await self._read()
        for _ in range(NEW_ENTRY_READS - 1):
            if ran.code != 0 or holds(after.of(row.key)):
                break
            await self._bench.rest(NEW_ENTRY_WAIT_S)
            after = await self._read()
        return Act(Printed(ran.line.argv, ran.code, ran.stderr or ran.stdout), after)

    async def _overview(self) -> Opened | None:
        """The CLI's own view of its sessions, until it has shown something. `end` closes it."""
        if self._asked.described.overview is None:
            return None
        line = self._source.agent_view_line(Start(self._asked.folder, "dark"))
        return await self._bench.shown("overview", line, self._drawn)

    # ---- inside ---------------------------------------------------------------------------------------------------
    async def _read(self) -> Read:
        """Its list, asked for now."""
        began = self._bench.clock.monotonic()
        try:
            got = await self._source.read_rows()
        except CliError as error:                                            # it failed, or printed no list
            return Read(took=self._bench.since(began), why=str(error))
        return Read(got.rows, tuple(one.reason for one in got.bad), self._bench.since(began))

    def _new(self, now: Read) -> New:
        """What the list has more than before the start."""
        return New(self._before, now, self._asked.folder, self._host)

    def _drawn(self, ear: Overheard) -> bool:
        """Whether a window has shown what it has to show, and goes on for a moment."""
        return over(ear.heard, "", self._bench.since(ear.began), self._bench.since(ear.spoke), False, says=False)

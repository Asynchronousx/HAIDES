"""The check of a coding CLI whose terminals the app keeps open (`haides --check-cli`): its program is run as the app
runs it, by the app's own source, terminals and server's start, and what became of it is told as findings, one for each
thing the app does with a CLI (`model/cli_check/findings`). So a yes here is a yes in the window. One that lists its
sessions itself is checked by `usecases/check_listed`.

It is a person's own line in a terminal and needs no app: nothing is logged and nothing is kept, and the app's folders
are only read. Nothing is typed in the program, and nothing is sent to a model but a prompt that the person gave, on
the program's own line. The program is ended as a closed window ends it; its server, and a session in it, stay.
"""
from __future__ import annotations

from dataclasses import replace                                              # one more fact; a file without a server
from typing import AsyncIterator, Callable, Mapping                          # the findings; what is waited for

from ade.model.cli_check import findings as tells                            # what is said of it
from ade.model.cli_check.findings import Back, Finding, Kept, Opened         # the facts
from ade.model.cli_check.heard import Heard                                  # what a program said
from ade.model.cli_check.rest import STANDS_S, over                          # how long it is watched
from ade.model.cli_description import LIST, Description, filled              # what its file says
from ade.model.row import Row                                                # a session, as the list has it
from ade.model.source import Start, full_key                                 # a start; a row's key
from ade.usecases.check_bench import LOOK_S, SOURCE, Asked, Bench, Outside   # what every check has at hand
from ade.usecases.held_server import CHECK_S, HeldServer                     # its server, made to run
from ade.usecases.held_source import HeldSource                              # the CLI, as the app has it
from ade.usecases.held_view import HeldView                                  # a terminal of it
from ade.usecases.overheard import Overheard                                 # one that is listened to

KNOWN_S = 20.0                                                               # a list may lag behind a title
DRAWN_S = 2.0                                                                # for a screen after a change of size


class CliCheck:
    """One check, used once: `findings`, then `end` whatever happened."""
    needed = tells.NEEDED                                                    # for the CLI to be of use

    def __init__(self, asked: Asked, outside: Outside):
        """Nothing runs yet."""
        self._asked, self._described, self._bench = asked, asked.described, Bench(asked, outside)  # what, and by what
        self._source = self._over(asked.described)                           # the CLI, as the app has it
        self.kept: Kept | None = None                                        # its server, once it was asked for
        self.opened = False                                                  # a session was: its CLI may keep it

    async def program(self) -> str | None:
        """Where its program is; None when it is not there (`Bench.program`)."""
        return await self._bench.program()

    @property
    def running(self) -> tuple[int, ...]:
        """The programs that have not ended yet though their window is closed (`Bench.running`)."""
        return self._bench.running

    @property
    def left(self) -> tuple[str, ...]:
        """What is there still after the check, in words: its server is ended by nobody, and neither is a session."""
        if self.kept is None or not self.kept.after:
            return ()
        return ("Its server runs on, as in the app, which never stops one"
                + (", and the session of this check is in it." if self.opened else "."),)

    @property
    def keeps(self) -> bool:
        """Whether a session of this check may go on in its folder."""
        return self.opened and bool(self.left)

    async def findings(self) -> AsyncIterator[Finding]:
        """Each as soon as it is known; always all of them, in the order of `findings.WHAT`; and `CARRIES`,
        after the way back, of a file with `[carry]`."""
        described, prompted = self._described, self._asked.prompt is not None
        if await self.program() is None:                                     # nothing can be tried
            for finding in tells.absent(described):
                yield finding
            return
        await self._serve()
        row, first = await self._first()
        for finding in (tells.starts(first), tells.says(first, prompted), tells.waits(first, prompted)):
            yield finding
        yield tells.drawn(first, await self._drawn(row))
        back = await self._back(row, first) if row is not None else None     # None as well where nobody knows how
        yield tells.again(described, first, back, prompted)
        if described.carry is not None:                                      # the one of its lines that needs a file
            yield tells.carries(described, back, None if row is None else await self._source.carries(row), prompted)
        yield tells.goes_on(described, first, self.kept, back)
        yield tells.view(described, await self._overview())
        yield tells.models(described, *await self._bench.models())
        yield tells.signed(described, await self._bench.signed())

    async def end(self) -> None:
        """Every terminal of this check is closed, as the app closes it when it ends."""
        await self._source.close()
        await self._bench.views.end_all()

    # ---- its server -----------------------------------------------------------------------------------------------
    async def _serve(self) -> None:
        """Its server made to run, as before every session. One that does not is asked for no more: a session is then
        opened all the same, and ends with its window."""
        if self._described.server is None:
            return
        before = await self._runs()                                          # asked by its file's own check line
        bench, parts = self._bench, self._bench.parts
        server = HeldServer(self._described, parts.lines, parts.outlive, parts.clock, parts.log, host=parts.host)
        try:
            why = await server.up(await bench.program() or self._described.program, bench.variables(), bench.home())
        except OSError as error:                                             # it hangs whatever it is asked
            why = str(error)                                                 # said as the finding, and the check goes on
        self.kept = Kept(before, why)
        if why:
            self._source = self._over(replace(self._described, server=None))

    async def _runs(self) -> bool:
        """What its check line says now."""
        server = self._described.server
        ran = await self._bench.run(server.check, CHECK_S)
        return server.running in f"{ran.stdout}\n{ran.stderr}"               # as `held_server` reads it

    # ---- its sessions ---------------------------------------------------------------------------------------------
    async def _first(self) -> tuple[Row | None, Opened]:
        """A session, started as «New session» starts one, until it rests; no row for one that ended."""
        line = self._source.start_line(Start(self._asked.folder, "dark", self._asked.prompt))
        ran = await self._source.run(line)
        rows = (await self._source.read_rows()).rows                         # this one, unless it ended at once
        if rows and not ran.code:
            self.opened = True
            await self._watched(self._bench.ears[-1], rows[0], prompted=self._asked.prompt is not None)
        opened = self._bench.seen(line.argv, "" if self._bench.ears and self._bench.ears[-1].ran else ran.stderr)
        return (rows[0] if rows and not opened.ended else None), opened

    async def _drawn(self, row: Row | None) -> int:
        """How many letters the program draws for a page that comes back to it."""
        view = None if row is None else self._view(row)
        if view is None:                                                     # nothing runs
            return 0
        ear = self._bench.ears[-1]
        before = ear.heard.letters
        view.on_output(lambda data: None)                                    # a page, which has nothing on it yet
        view.show(*view.size)
        await self._until(lambda: ear.heard.letters - before >= tells.enough(before), DRAWN_S)
        await view.close()                                                   # the page goes; the program runs on
        return ear.heard.letters - before

    async def _back(self, row: Row, first: Opened) -> Back | None:
        """The session's window closed, and the session opened again by what the app knows of it then; None where it
        knows nothing."""
        ids = self._described.ids
        titled = ids.source == LIST and bool(first.heard.title)              # looked up in its list, by its title
        looked = titled or ids.file is not None and not first.heard.ways     # or in its file, by its window's
        id = await self._id(row, lambda known: known is not None, KNOWN_S if looked else STANDS_S)
        before = (await self._raw(row))["state"]
        await self._closed(row)
        if id is None or self._described.resume is None:                     # there is no way back
            return None
        line, seen = self._bench.line(filled(self._described.resume, id=id)), len(self._bench.ears)
        try:
            await self._source.view(row)                                     # as a click on its row does
        except (OSError, ValueError) as error:                               # its last program still runs, perhaps
            return Back(id, None, Opened(line, why=str(error)), before)
        await self._watched(self._bench.ears[seen], row, says=bool(first.heard.said))
        opened = self._bench.seen(line)
        other = titled and opened.heard.title not in ("", first.heard.title)  # its list says whose that one is
        now = await self._id(row, lambda known: known != id, KNOWN_S if other else 0.0)
        await self._bench.views.close(self._key(row))
        return Back(id, now, opened, before, self._shown(opened.heard))

    async def _closed(self, row: Row) -> None:
        """Its window closed, and its server asked after that whether it runs."""
        await self._bench.views.close(self._key(row))                        # its program has two seconds to end
        if self.kept is not None and not self.kept.why:
            await self._bench.rest(STANDS_S)                                 # what ends with a window has had its time
            self.kept = replace(self.kept, after=await self._runs())

    async def _overview(self) -> Opened | None:
        """The CLI's own view of its sessions, until it has shown something. `end` closes it."""
        if self._described.overview is None:
            return None
        line, seen = self._bench.line(self._described.overview), len(self._bench.ears)
        try:
            row = await self._source.overview(self._asked.folder)
        except (OSError, ValueError) as error:
            return Opened(line, why=str(error))
        await self._watched(self._bench.ears[seen], row, says=False)
        return self._bench.seen(line)

    # ---- what is looked at ----------------------------------------------------------------------------------------
    async def _watched(self, ear: Overheard, row: Row, prompted: bool = False, says: bool = True) -> None:
        """Until its program has ended, or there is nothing more to wait for (`model/cli_check/rest`)."""
        while ear.over is None:
            state = (await self._raw(row))["state"]                          # what a person reads in its row
            if over(ear.heard, state, self._bench.since(ear.began), self._bench.since(ear.spoke), prompted, says):
                return
            await self._bench.rest(LOOK_S)

    async def _until(self, holds: Callable[[], bool], bound_s: float) -> None:
        """Until this holds, the last program has ended, or the time is over."""
        began = self._bench.clock.monotonic()
        while not holds() and self._bench.ears[-1].over is None and self._bench.since(began) < bound_s:
            await self._bench.rest(LOOK_S)

    async def _id(self, row: Row, holds: Callable[[str | None], bool], bound_s: float) -> str | None:
        """The id its CLI has for this session, as soon as it is one that `holds`; the one of then, when none was."""
        began = self._bench.clock.monotonic()
        while not holds(id := (await self._raw(row))["id"]) and self._bench.since(began) < bound_s:
            await self._bench.rest(LOOK_S)
        return id

    async def _raw(self, row: Row) -> Mapping[str, str | None]:
        """What this session's row holds of its CLI now: its `id` there, and its `state`."""
        rows = (await self._source.read_rows()).rows
        return next((one.raw for one in rows if one.key == row.key), {"id": None, "state": ""})

    def _shown(self, heard: Heard) -> bool | None:
        """Whether the session that was opened again shows the prompt it was given; None without one."""
        return None if self._asked.prompt is None else heard.shows(self._asked.prompt)

    # ---- inside ---------------------------------------------------------------------------------------------------
    def _over(self, described: Description) -> HeldSource:
        """The CLI as one of the app's sources."""
        return HeldSource(described, self._bench.parts, id=SOURCE)

    def _view(self, row: Row) -> HeldView | None:
        """The terminal that is open for this row."""
        return self._bench.views.get(self._key(row))

    def _key(self, row: Row) -> str:
        """Its key among those of all sources."""
        return full_key(SOURCE, row.key)

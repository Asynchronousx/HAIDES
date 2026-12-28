"""A described CLI on one account as a source of sessions (`adapters/source_port.SessionSource`): what it can do comes
from its file (`model/cli_description`) and no code here knows which CLI it is.

It lists nothing itself, so the app keeps what it has started (`model/held/entry`, `adapters/held_store`). A session is
opened in a terminal of the backend (`usecases/held_views`), says there what it does, and goes on in the CLI's server
when that terminal is closed. `view` gives the pane that terminal, opened again when it has none.

Its id is what brings a session back, and it is only ever taken from the CLI (`usecases/held_ids`) or made here for a
CLI that takes one. Two rows never go by the same id.
"""
from __future__ import annotations

import asyncio                                                               # an opening goes on by itself
import secrets                                                               # ids nobody can guess
from collections import deque                                                # the lines built and not run yet
from dataclasses import replace                                              # one more word
from typing import Awaitable, Callable                                       # an opening; the listener
from weakref import WeakValueDictionary                                      # what lasts while somebody has it

from ade.adapters.clock import Timer                                         # what is done soon
from ade.adapters.held_turns import HeldTurns                                # what its own record says
from ade.model.cli_carry import carried                                      # a session's file in its line
from ade.model.cli_description import Description, filled                    # what its file says
from ade.model.command_line import NOT_THERE, CliResult, CommandLine         # a line, and how it ended
from ade.model.held import entry as entries                                  # what becomes of a session
from ade.model.held.entry import STOPPED, Entry, Terminal, row_of            # a session; its row
from ade.model.held.first import First                                       # what a session is started anew with
from ade.model.held.ids import has_row                                       # an overview that became one of the list
from ade.model.held.rule import BUSY, goes_on                                # what is at work
from ade.model.model_list import ModelList                                   # what a start can be given
from ade.model.path_form import inner, native                                # a path's written forms
from ade.model.row import Row                                                # a session, as the list shows it
from ade.model.source import DELETE, STOP, Check, NotOffered, Resume, Source, SourceRead, Start, full_key
from ade.model.held.words import ended_at_once, needs_server                 # a program, a server that did not start
from ade.model.terminal.program_status import WORKING                        # a turn goes on
from ade.usecases.held_account import HeldAccount, offered                   # its program, and its short lines
from ade.usecases.held_first import asked, started, started_again            # a start, and its line
from ade.usecases.held_ids import HeldIds                                    # what its CLI calls a session
from ade.usecases.held_kept import HeldKept                                  # its sessions, and their file
from ade.usecases.held_models import HeldModels                              # what its account can choose from
from ade.usecases.held_outcome import HeldOutcome                            # how a turn ended, by its record
from ade.usecases.held_parts import CannotOpen, Parts                        # what every such source shares
from ade.usecases.held_server import HeldServer                              # where its sessions live
from ade.usecases.held_sign_ins import SignIns                               # its sign-in and its sign-out
from ade.usecases.held_stop import CannotLook, HeldStop                      # what ends their work
from ade.usecases.held_view import HeldView                                  # a session's terminal
from ade.usecases.wanted_start import still_wanted                           # asked right before a start

FIRST_S = 2.0                                                                # an end this soon is a start that failed
SOON_S = 0.05                                                                # four reports of one moment are one change
BUILT_MAX = 32                                                               # lines asked for and never run
HISTORY_LINES = 5000                                                         # as many as a terminal keeps, the usual one


class HeldSource(SignIns):
    """One CLI on one account."""

    def __init__(self, described: Description, parts: Parts, id: str | None = None, home: str | None = None):
        """`id` and `home` are a second account's: its id, the folder its variable names. Only `load` runs or reads."""
        self.source = Source(id or described.name, described.program, described.label, home, offered(described),
                             described.drawing, variable=next(iter(described.marks), ""),
                             line=described.sign)                            # as its file says
        self.conversations = None                                            # what was said is read in its terminal
        self.on_change: Callable[[], None] | None = None                     # who reads the rows
        self.history = HISTORY_LINES if described.history else 0             # lines a page keeps above its screen
        self._described, self._parts = described, parts                      # its file; the outside world
        self._account = HeldAccount(described, parts.env, parts.lines, parts.marks,
                                    home and native(home, parts.host))       # as its own programs write a path
        self.turns = None if described.answer is None else HeldTurns(described.answer, self._account.kept,
                                                                     self._account.printed)
        fails = described.answer is not None and described.answer.failed is not None  # only its record says so
        self._outcome = HeldOutcome((lambda one: self.turns.read(self._row(one))) if fails else None, self._judged)
        self._server = HeldServer(described, parts.lines, parts.outlive, parts.clock, parts.log, self._changed,
                                  parts.host)
        self._ids = HeldIds(described, self._account, parts.clock, self._found)
        self._models = HeldModels(described, self._account.ran, self._account.kept,
                                  lambda folder: native(folder, parts.host), parts.clock, self._changed)
        self._kept = HeldKept(self.source.id, parts.store, parts.clock, parts.log,
                              lambda key: parts.views.get(self._full(key)) is not None)
        self._entries = self._kept.entries                                   # a row's own key → its session
        self._picks: dict[str, Entry] = {}                                   # → an overview, before a person picks one
        self._became: dict[str, str] = {}                                    # an overview's key → the row picked in it
        self._alone: dict[str, str] = {}                                     # → why its terminal is all it lives in
        self._went_on: set[str] = set()                                      # those whose program ended at work: their
                                                                             # server may go on, and their row rests
        self._stops: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()  # → one stop of it at a time
        self._cut: set[str] = set()                                          # their turn was ended, from the list or
                                                                             # with the app, and did not finish
        self._stop = HeldStop(described, parts.views, parts.clock,           # it opens a terminal as a click does
                              lambda key: self._one(key, lambda: self._back(key)))
        self._names: dict[str, str] = {}                                     # → what its CLI called it: only here
        self._built: deque[tuple[CommandLine, Entry, tuple[str, ...], First | None]] = deque(maxlen=BUILT_MAX)
        self._openings: dict[str, asyncio.Task[HeldView]] = {}               # one terminal for a session, never two
        self._soon: Timer | None = None                                      # the rows are told as others, in a moment
        self._closed = False                                                 # the app ends: nobody is told any more

    # ---- the port -------------------------------------------------------------------------------------------------
    async def read_rows(self) -> SourceRead:
        """Every session kept, from memory; and why some may be missing, when their file could not be read."""
        return SourceRead(tuple(map(self._row, self._kept.listed())), missing=self._kept.unread,
                          late=self._server.late)                            # and what it is waited for

    async def check(self) -> Check:
        """Whether its program is there and somebody is signed in, as far as its file says how to ask."""
        return await self._account.judged(self.source, self._parts.host)     # by its account's name

    def environment(self) -> dict[str, str]:
        """What its programs run with, for whoever runs one of its lines."""
        return self._account.environment()                                   # read at each call

    def open_environment(self, row: Row) -> dict[str, str]:
        """`environment`, for every session."""
        return self.environment()                                            # nothing more to draw one

    def open_line(self, row: Row) -> CommandLine:
        """None: a terminal of it is open already, or `view` opens one."""
        raise NotOffered(f"{self.source.label} is shown in a terminal that is kept open")

    def agent_view_line(self, start: Start) -> CommandLine:
        """None: `overview` opens its own view in a terminal that is kept open."""
        raise NotOffered(f"{self.source.label} shows its sessions in a terminal that is kept open")

    def start_line(self, start: Start) -> CommandLine:
        """What starts a session, for `run`."""
        entry, words = started(self._described, self._models, start, self._unused(), self._parts.clock.now())
        return self._line(entry, words, asked(start))

    def resume_line(self, resume: Resume) -> CommandLine:
        """What takes a session up again, for `run`: one of these, by its row's `session_id`, or one of the CLI's by the
        id it has there."""
        if self._described.resume is None:                                   # it cannot
            raise NotOffered(f"{self.source.label} takes no session up again")
        wanted, now = resume.conversation, self._parts.clock.now()
        entry = next((one for one in self._entries.values() if wanted in (one.session, one.id)), None)
        if entry is None and not self._described.ids.fits(wanted):           # nothing else may stand in a line
            raise ValueError(f"{self.source.label} has no session of that id")
        entry = entry or Entry(self._unused(), resume.folder, int(now * 1000), wanted, at=now, begun=True)
        if entry.id is None:                                                 # only its own view can find it
            raise ValueError(f"{self.source.label} has not said what this session is called there")
        return self._line(replace(entry, folder=resume.folder), self._again(entry))

    async def carries(self, row: Row) -> str | None:
        """The file that its CLI keeps of the session, once it has said what the session is called there."""
        return await self._account.file_of(getattr(self._entries.get(row.key), "id", None))  # looked for by it

    async def carry_line(self, resume: Resume, file: str) -> CommandLine:
        """What starts a session of this account with the whole conversation in `file`, for `run`."""
        entry = entries.carried_on(self._unused(), resume.folder, self._parts.clock.now(), resume.label)
        return self._line(entry, carried(self._described.carry.line, file))  # its id is told by its program

    def typed(self, row: Row) -> str | None:
        """Its own `resume` line, once it has said what the session is called there."""
        entry = self._entries.get(row.key)
        if entry is None or entry.id is None or self._described.resume is None:
            return None                                                      # not known, or it takes none up again
        return self._account.as_typed(self._again(entry), entry.folder, self._parts.host)

    async def run(self, line: CommandLine) -> CliResult:
        """Open the session that `start_line` or `resume_line` built this line for. It answers with the own key of its
        row. A program that ends at once is told as a start that failed, with the reason its server or it gave."""
        built = next((one for one in self._built if one[0] == line), None)   # the first of two that are alike
        if built is None:                                                    # never a line of somebody else's
            raise ValueError(f"not a line of {self.source.label} built here: {line.argv[0]}")
        self._built.remove(built)                                            # each is run once
        _, entry, words, start = built
        new = entry.key not in self._entries                                 # a start that fails leaves no row
        if new:
            self._kept.starting.add(entry.key)                               # nobody hears of it yet
        try:
            view = await self._one(entry.key, lambda: self._opened(entry, words, new, start))
            await self._parts.views.first_word(view, FIRST_S)                # its row has a state then
        except (OSError, ValueError) as error:                               # no program, no such folder
            return CliResult(line, NOT_THERE, "", str(error))
        finally:
            self._kept.starting.discard(entry.key)                           # from here on it is there, or gone
        if view.alive or view.spoken and not view.code:                      # it runs, or was ended in order
            self._kept.save_soon()                                           # now it is one of those that are kept
            self._changed()
            return CliResult(line, 0, entry.key, "")
        why = self._alone.get(entry.key) if self._described.server else ""   # a server that did not start
        why = why or ended_at_once(self.source.label, view.code, view.words.why if view.words else "")
        if new:                                                              # it never came to be
            self._drop(entry.key)
        return CliResult(line, view.code or 1, "", why)

    async def act(self, verb: str, row: Row) -> CliResult:
        """`STOP`: end what it does, then close its terminal as a closed window does. `DELETE`: that, and the app keeps
        nothing of it; its CLI has the conversation still. While something of it goes on neither is done: the answer
        has the code 1 and says what (`usecases/held_stop`), or `NOT_THERE` where no terminal of it can be opened."""
        if verb not in (STOP, DELETE):                                       # not declared
            raise NotOffered(f"{self.source.label} offers no {verb!r} from here")
        key, line = row.key, CommandLine((self._described.program,), row.cwd)  # nothing of it is run
        async with self._stops.setdefault(key, asyncio.Lock()):              # a second one finds it done
            self._cut.add(key)                                               # until it works again after this
            try:                                                             # an overview is no session: only closed
                why = await self._stop.over(self._full(key), lambda: self._entries.get(key), key in self._alone,
                                            key in self._went_on)
            except CannotLook as error:                                      # nobody here can end it
                return CliResult(line, NOT_THERE, "", str(error))
            if why:
                return CliResult(line, 1, "", why)
            if key in self._openings:                                        # it would be there a moment later
                self._openings[key].cancel()
                await asyncio.wait([self._openings[key]])                    # until it has let go of everything
            await self._parts.views.close(self._full(key))                   # nothing, when it has none
            if verb == DELETE:
                self._drop(key)
        return CliResult(line, 0, "", "")

    def untrusted(self, result: CliResult) -> bool:
        """Never: it asks about a folder in its own terminal."""
        return False

    # ---- what only such a source has ------------------------------------------------------------------------------
    async def load(self) -> None:
        """What was kept the last time, before anybody asks for the rows. With no server the end of the app cut off
        each turn that was under way: none of them has finished."""
        await self._kept.load()
        if self._described.server is None:                                   # their terminals were all they lived in
            self._cut.update(key for key, one in self._entries.items() if one.state in BUSY)

    async def view(self, row: Row) -> HeldView:
        """The terminal of a session, for the pane: the one that is open, else a new one: on the session's own id, or on
        the CLI's own view of its sessions where that id is not known. `CannotOpen`, or as a pty's open raises. An
        opening goes on when the pane has left it: a server may take its time to start."""
        return await self._one(row.key, lambda: self._back(row.key))

    async def overview(self, folder: str) -> Row:
        """Open the CLI's own view of its sessions, those of other terminals among them. Its row is in no list, and is
        for `view` alone; the session a person picks there becomes a row (`became`)."""
        if self._described.overview is None:                                 # it has none
            raise NotOffered(f"{self.source.label} has no view of its sessions")
        now = self._parts.clock.now()
        entry = Entry(self._unused(), folder, int(now * 1000), at=now)       # nothing is picked in it yet
        self._picks[entry.key] = entry
        try:
            await self._opened(entry, self._described.overview)
        except BaseException:                                                # there is none
            self._picks.pop(entry.key, None)
            raise
        return self._row(entry)

    def stands_in(self, key: str, folder: str) -> None:
        """This session works in `folder` from now on: the worktree that its CLI made for it."""
        if (entry := self._entries.get(key)) is not None:                    # it may have ended meanwhile
            first = entry.first and entry.first.settled()                    # and gets no second one
            self._put(replace(entry, folder=folder, first=first))            # where it is taken up again, too

    def became(self, key: str) -> str | None:
        """The own key of the row that was picked in an overview; None while nothing is."""
        return self._became.get(key)                                         # its own, or the one that was there

    def models(self, ask: bool = True, fresh: bool = False, folder: str | None = None) -> ModelList:
        """What a start can be given as its model, as far as that is known now and in its CLI's own order; its CLI is
        asked in the background, and `on_change` says when there is more. None where its file lists none."""
        return self._models.known(ask, fresh, folder)

    def last(self) -> tuple[tuple[str, str], ...]:
        """The full key and last state of each session whose terminal was open when the app ended, for the start
        (`model/held/rule.to_reopen`)."""
        return tuple((self._full(key), state) for key, state in self._kept.last())

    def losing(self) -> tuple[Row, ...]:
        """The sessions that end when the app does, for the question a closing window asks: their terminal is open, and
        nothing else keeps them."""
        rows = map(self._row, self._entries.values())
        return tuple(row for row in rows if row.ends_with_window)            # none, with a server that runs

    def comes_back(self, key: str) -> bool:
        """Whether the session has not begun, by its row's own key: the next start of the app has it, prompt and all."""
        return (entry := self._entries.get(key)) is not None and entries.unbegun(entry)

    async def again(self, key: str) -> HeldView | None:
        """Open one of them again at the start, by its own key; None when that failed: its row keeps its last word."""
        try:
            return await self.view(self._row(self._entries[key]))
        except (KeyError, OSError, ValueError) as error:                     # a program or a folder that is gone
            return self._parts.log.event("held.again", session=self._full(key), error=type(error).__name__)

    async def close(self) -> None:
        """The app ends: what each session said last is written, before its terminal is closed."""
        self._closed = True                                                  # nobody is told any more
        for opening in self._openings.values():                              # and nothing opens
            opening.cancel()
        for asks in (self._ids, self._models, self._outcome):                 # and nothing is asked
            asks.close()
        for key in tuple(self._entries):                                     # a rest told a moment ago is the last word
            if (view := self._parts.views.get(self._full(key))) is not None:
                view.settle()
        await self._kept.close()

    # ---- a terminal -----------------------------------------------------------------------------------------------
    async def _one(self, key: str, opening: Callable[[], Awaitable[HeldView]]) -> HeldView:
        """The terminal of this row: the one that is open, the one that is being opened, or a new one. Whoever asked for
        it may go: it is opened all the same."""
        view = self._parts.views.get(self._full(key))
        if view is not None:                                                 # open already
            return view
        if key not in self._openings:                                        # nobody else has asked
            task = self._openings[key] = asyncio.get_running_loop().create_task(opening())

            def over(_: asyncio.Task) -> None:
                """Opened, or not: whoever comes next finds the terminal, or tries anew."""
                del self._openings[key]
                _ = task.cancelled() or task.exception()                     # said to who waited, if anybody still did
            task.add_done_callback(over)
        opening = self._openings[key]
        try:
            return await asyncio.shield(opening)
        except asyncio.CancelledError:                                       # who waits is ended, or the opening is
            if not opening.cancelled() or asyncio.current_task().cancelling():
                raise
            raise CannotOpen("its terminal was closed before it was open") from None

    def _again(self, entry: Entry) -> tuple[str, ...]:
        """The arguments that open it again by its id, with the model it was started with where its CLI forgets it."""
        return *self._models.again(entry.model, entry.effort), *filled(self._described.resume, id=entry.id)

    async def _back(self, key: str) -> HeldView:
        """A terminal on a session of the list, by the way there is back to it."""
        entry = self._entries.get(key)
        if entry is None:                                                    # gone meanwhile
            raise CannotOpen(f"{self.source.label} has no such session any more")
        if entries.unbegun(entry):                                           # anew: its CLI asks what it asked before
            return await self._opened(*started_again(self._described, self._models, entry, self._parts.clock.now()))
        if entry.id is None and entry.state != STOPPED and (id := await self._ids.called(
                entry.name, {one.id for one in self._entries.values() if one.id is not None})) is not None:
            self._entries[key] = entry = self._renamed(entry, id)            # its CLI has written it down since
        if entry.id is not None and self._described.resume is not None:      # by its id
            return await self._opened(replace(entry, first=None), self._again(entry))
        if entry.state == STOPPED or self._described.overview is None:       # there is none
            raise CannotOpen(f"{self.source.label} has not said what this session is called there")
        return await self._opened(entry, self._described.overview)           # the person finds it there

    async def _opened(self, entry: Entry, words: tuple[str, ...], new: bool = False,
                      start: First | None = None) -> HeldView:
        """A terminal for this session, on these arguments of its CLI, once the program in its last one has ended. The
        server first, for a CLI does not say when it does without it. Raises as a pty's open does; `CannotOpen` when
        the program is not there."""
        await self._parts.views.gone(self._full(entry.key))                  # before anything is looked up for it
        variables, program = self.environment(), await self._account.program()
        if program is None:
            raise CannotOpen(f"{self._described.program} is not on the PATH this app sees")
        why = await self._server.up(program, variables, self._account.folder)  # empty: it runs
        if why and self._described.server is not None and self._described.server.needed:
            raise CannotOpen(needs_server(self._described, why))             # its terminal would stay empty
        if start is not None and (refused := await self._models.given(start.model, bool(start.prompt), entry.id or "",
                                                                      entry.folder)):
            raise CannotOpen(refused)                                        # it has no row yet, and gets none
        await self._ids.before(entry.key, new, entry.id)
        if new:                                                              # a server may have taken its time
            still_wanted()
        self._alone.pop(entry.key, None)                                     # what was true of the one before
        if why:                                                              # its row says so while it is open
            self._alone[entry.key] = why
        shelf = self._picks if entry.key in self._picks else self._entries   # an overview is no row yet
        before = shelf.get(entry.key)                                        # None: it is started now
        shelf[entry.key] = entry                                             # before it runs: it may speak at once
        try:
            view = await self._parts.views.hold(
                self._full(entry.key), CommandLine((program, *words), entry.folder), variables,
                entry.id is not None and not why, lambda view: self._hear(entry.key, view),
                None if self._described.title is None else                   # its reports have it
                lambda title: self._described.name_in(title, entry.folder.rpartition("/")[2]))
        except BaseException:                                                # it did not start
            if before is None:                                               # so there is no session
                self._drop(entry.key)
            raise
        view.prompted = new and entry.name != ""                             # a start names it from its first message
        if entry.key in shelf:                                               # an overview may have ended meanwhile
            self._put(shelf[entry.key])                                      # its row has a terminal now
        return view

    def _hear(self, key: str, view: HeldView) -> None:
        """What a session's terminal says is another, or it is gone."""
        entry, now = self._entries.get(key) or self._picks.get(key), self._parts.clock.now()
        if entry is None:                                                    # dropped meanwhile
            return
        entry = entries.began(entry) if view.works and entry.first is not None else entry  # also a turn in one read
        if view.spoken or not (view.alive or view.hung):                     # what it does is heard again, or nobody
            self._went_on.discard(key)                                       # can hear it: it ended at once
        if not view.alive or view.hung:                                      # closed by its program, or by the app
            self._ids.forget(key)
            if self._picks.pop(key, None) is not None:                       # nothing was picked
                return
            entry = self._outcome.last(entry, entries.heard(entry, view.said, now))  # its last word may just have come
            alone = key in self._alone                                       # nothing else keeps it
            anew = entries.unbegun(entry)                                    # nothing of it goes on anywhere
            if view.hung and (anew or entries.lasts(entry) and not (alone and entry.state in BUSY)):  # its last word
                return self._put(entry)                                      # stands: its server has it, or nobody
            if view.spoken and not alone and entry.id is not None and not anew and goes_on(entry.state, entry.kind):
                self._went_on.add(key)                                       # in that server, for all anybody knows
            own = view.spoken and not view.hung                              # neither closed here, nor refused at once
            return self._put(entries.ended(entry, now, view.code if own else None))
        if (called := self._ids.said(view)) is not None:                     # who it is, before what it does
            id, folder = called
            entry = self._renamed(entry, id, folder and inner(folder, self._parts.host))  # its folder in our form
        silent = view.deaf or (view.spoken and view.said is None)            # nobody hears it, or it took all back
        before, entry = entry, entries.unheard(entry, now) if silent else entries.heard(entry, view.said, now)
        if key not in self._cut:                                             # nobody asks how a turn cut here ended
            entry = self._outcome.of(before, entry)
        if view.said is not None and entry.state == WORKING and not (  # it says so itself, and no more its last word
                key in self._stops and self._stops[key].locked()):           # of before: a turn goes on, or a new one
            self._cut.discard(key)                                           # began
        if view.name or self._described.title is not None:                   # its window has the name, or none now;
            self._names[key] = view.name                                     # else it stands until there is another
        if not self._ids.hear(key, view, entry.id):                          # it works in one that nobody knows yet,
            entry = replace(entry, id=None)                                  # and not in that of its row any more, nor
            if key in self._picks:                                           # in the one that was picked before
                self._became.pop(key, None)
        self._put(entry)

    def _judged(self, key: str) -> None:
        """Its record has said how its last turn ended."""
        if (view := self._parts.views.get(self._full(key))) is not None:     # else its last word is told already
            self._hear(key, view)

    def _renamed(self, entry: Entry, id: str, folder: str | None = None) -> Entry:
        """The entry under this id of its CLI. One another row goes by stays that row's; a session picked in an overview
        is then that row, and the overview none."""
        owner = next((one.key for one in self._entries.values() if one.id == id and one.key != entry.key), None)
        if owner is None:
            if self._became.get(entry.key) != entry.key:                     # what was picked before is another
                self._became.pop(entry.key, None)
            return replace(entries.began(entry), id=id, folder=folder or entry.folder)
        if entry.key in self._picks or (entry.key in self._became and entry.id is None):  # picked: in the list already
            self._became[entry.key] = owner
            self._picks[entry.key] = entry                                   # also when it was a row until its id came
            self._entries.pop(entry.key, None)
        return entry

    def _found(self, key: str, id: str | None) -> None:
        """The finder has an answer: an id, or that nobody can say which it is."""
        entry = self._entries.get(key) or self._picks.get(key)
        if entry is not None:
            entry = replace(entry, id=None) if id is None else self._renamed(entry, id)
            self._put(entry, sure=True)

    def _put(self, entry: Entry, sure: bool = False) -> None:
        """A session as it is now: kept, written soon, and told to who reads the rows. An overview becomes a row once
        the session that was picked in it can be one (`model/held/ids`; `sure`: it was looked for)."""
        key, view = entry.key, self._parts.views.get(self._full(entry.key))
        if view is not None:                                                 # whether the app may close it by itself
            view.kept = entry.id is not None and key not in self._alone
        if key in self._picks:                                               # an overview
            theirs = key in self._became                                     # it shows the session of another row
            if theirs or not has_row(entry, self._described.ids.source, sure):
                self._picks[key] = entry
                if view is not None:                                         # it goes when a person leaves it, unless
                    view.passing = theirs or not goes_on(entry.state, entry.kind)  # what works there has no row yet
                return self._changed()
            del self._picks[key]                                             # from now on it is one of them
            self._became[key] = key
            if view is not None:                                             # and no more a passing one
                view.passing = False
        self._entries[key] = entry
        self._changed()
        self._kept.save_soon()

    # ---- inside ---------------------------------------------------------------------------------------------------
    def _row(self, entry: Entry) -> Row:
        """Its row now, with what its terminal says of it where one is open."""
        key, view = entry.key, self._parts.views.get(self._full(entry.key))
        terminal = None if view is None else Terminal(view.pid, view.spoken or view.deaf, key in self._alone)
        return replace(row_of(entry, terminal, self._parts.clock.now(), self._names.get(key, "")), cut=key in self._cut)

    def _line(self, entry: Entry, words: tuple[str, ...], start: First | None = None) -> CommandLine:
        """The line for this session, kept for `run` with what it is for."""
        line = CommandLine((self._described.program, *words), entry.folder)  # as a person would type it
        self._built.append((line, entry, words, start))
        return line

    def _unused(self) -> str:
        """An id of the app's own, whose first digits name no other session."""
        while (new := secrets.token_hex(16))[:entries.KEY_DIGITS] in {*self._entries, *self._picks}:
            pass                                                             # once in a few million times
        return new

    def _drop(self, key: str) -> None:
        """A session that never came to be, or that a person takes out of the app."""
        for kept in (self._entries, self._names, self._alone):               # nothing of it stays
            kept.pop(key, None)
        self._went_on.discard(key), self._cut.discard(key), self._outcome.forget(key)
        self._changed()
        self._kept.save_soon()

    def _changed(self) -> None:
        """The rows are others: who reads them is told in a moment, once, however much changes until then."""
        if self._soon is None:
            self._soon = self._parts.clock.call_later(SOON_S, self._tell)

    def _tell(self) -> None:
        """Whoever reads the rows does so now."""
        self._soon = None                                                    # from here on it can be asked for again
        if self.on_change is not None and not self._closed:
            self.on_change()

    def _full(self, key: str) -> str:
        """A row's key among those of all sources."""
        return full_key(self.source.id, key)                                 # as the app holds it

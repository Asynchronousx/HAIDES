"""The session list: every source's reads, put together, pushed, and followed by the panels. The coding CLIs are the
source of truth: no session list is stored.

Each source is read on its own (`usecases/source_poll`): a lock, a series on the clock and a bound each, so that one
that is slow or broken holds up nobody. What each last read gave is merged (`model/merge`) at every publish, which has
no await. A list that cannot be read, or that changed shape, is pushed as `rows_problem`; its rows are then not shown
as if they were true: the last read's rows are what was read, and a failed read has none (said, never a silent empty
state). Such a read, and a read of one source, prove nothing of another's rows: nothing kept for those is dropped.

A row's key names its source: `poll_once`, `problem`, `rows_of`, `record_of` and `unread` take one, and mean the
default source with none. Acting on sessions is `usecases/lifecycle`; the follow rule is `usecases/followers`.
"""
from __future__ import annotations

import asyncio                                                               # the first reads, in the background
from functools import partial                                                # one source's read, for the clock
from typing import Callable, Iterable, Mapping, Sequence                     # the record's maker; keys; the groups

from ade.adapters.clock import Clock, Timer                                  # each poll's timer
from ade.adapters.env import Env                                             # the home, as the environment gives it
from ade.adapters.fs_reader import FsReader                                  # the home and a folder, resolved on disk
from ade.adapters.log import Log                                             # events
from ade.adapters.source_port import SessionSource                           # who lists sessions
from ade.model.complete import FolderMatchState                              # the field's answer
from ade.model.merge import SourceList, bar_problem, merged                  # each source's last read, put together
from ade.model.order import Numbers                                          # what the rows are ordered by
from ade.model.session import (Row, followed_conversation, followed_key, known_folders, state_words,  # a session
                               waited_words)
from ade.model.settings import COUNTS_TICK_S, poll_interval                # the counts' tick; the list's interval
from ade.model.source import DEFAULT, full_key, source_of                    # whose row a key names; a row, there
from ade.model.source_state import source_words, sources_state               # the CLIs, as a page knows them
from ade.model.state import FolderState, Problem                             # what the page receives
from ade.model.used import used_folders                                      # the folders sessions run in
from ade.model.view import follow_row                                        # the selection follows
from ade.usecases.behind import Behind                                       # what comes behind a read
from ade.usecases.changes import Changes                                     # every row's counts
from ade.usecases.diff_seen import DiffSeen                                  # the Diff numbers once seen
from ade.usecases.folders import folders_matching                            # the new-session panel's folder list
from ade.usecases.followers import Follower, Followers                       # the panels follow the selected row
from ade.usecases.groups import Groups                                       # the groups made by hand
from ade.usecases.notify import Notices                                      # desktop notifications' events
from ade.usecases.pushed_rows import pushed_rows                             # the rows as the page receives them
from ade.usecases.ready_mark import ReadyMarks                               # «ready»: finished, not looked at
from ade.usecases.record import Recorder, redrawn, visible                  # the app's own record; the rows seen
from ade.usecases.row_facts import Layer, RowFacts                           # what a list does not say of a row
from ade.usecases.seen import Seen                                           # which question was looked at
from ade.usecases.shown_folders import learn_shown                          # a folder as the person reads it
from ade.usecases.source_poll import Judge, SourcePoll                       # one source, read; its check
from ade.usecases.sources import Sources                                     # every source
from ade.usecases.transcripts import Transcripts                             # the selected row's, read again
from ade.usecases.view import ViewHub                                        # the selection; the pushed rows


class Sessions:
    """Reads every source, holds what each last read gave, pushes the rows, applies the follow rule."""

    def __init__(self, sources: Sources, clock: Clock, env: Env, hub: ViewHub, log: Log, transcripts: Transcripts,
                 changes: Changes, fs: FsReader, followers: Sequence[Mapping[str, Follower]] = (),
                 layer: Layer | None = None, seen: Seen | None = None, notices: Notices | None = None,
                 recorder: Callable[[SessionSource], Recorder | None] = lambda source: None):
        """No row until the first poll. `followers` are the groups re-rooted side by side (`usecases/followers`). With
        no `layer`, no row ever carries a layer's answer. `fs` resolves the home once, at the first poll, and a folder
        under no home once per path (`cwd_shown`, `shown`). `seen` judges at every poll which question was looked at.
        `notices` hears every read, with whether it was whole; with None, no event is ever made.
        `recorder` makes the record of a source as it joins: it keeps the app's own sessions (only those are shown) and
        gives the rows of those that were open when the app or the machine stopped; for a source with None, every row
        is shown."""
        self._clock, self._env, self._hub, self._log = clock, env, hub, log  # the outside world
        self._sources = sources                                              # who is asked, by a row's key
        self._fs, self._homes = fs, None                                     # the disk; the two homes, read once
        self._shown: dict[str, str] = {}                                     # folder → as read, learnt once per path
        self._transcripts, self._changes = transcripts, changes              # the selected row's; the others' counts
        self._facts = RowFacts(transcripts, changes, fs, log, layer)         # the rows' enrichment
        self._seen, self._notices = seen, notices                            # what was not seen; notifications
        self._recorder = recorder                                            # a source's own record, made as it joins
        self.groups = Groups(clock, log, hub, lambda: [one.source.source for one in self._polls.values()])  # by hand; by CLI
        self._followers = Followers(followers, hub, log, self._selected, self._put_folders, self._keep)  # the panels
        self._behind = Behind(self._followers, transcripts, clock, log, self._selected, self._keep)  # behind a read
        self._rows: tuple[Row, ...] = ()                                     # every source's last rows, in order
        self._shown_rows: tuple[Row, ...] = ()                               # with the drawn ones: what the person sees
        self._visible, self._running = True, False                           # a window is visible; timers set
        self._counts_timer: Timer | None = None                              # the other rows' counts
        self._tasks: set[asyncio.Task] = set()                               # re-roots, first reads and first counts
        self._listeners: list = []                                           # (after any read?, told the selected row)
        self._model_numbers: Callable[[], Mapping[str, int]] = dict          # of each whose models were asked for
        self._diff_seen: DiffSeen | None = None                              # the Diff numbers once seen; None: never
        self._ready: ReadyMarks | None = None                                # «ready» marks; None: no row is ready
        self._polls: dict[str, SourcePoll] = {}                              # source id → its reads, the default first
        for source in sources.all():                                         # those there are
            self._join(source)                                               # each with its record
        sources.on_added(self._join)                                         # and any that comes later
        sources.on_removed(self._leave)                                      # until it goes

    def _join(self, source: SessionSource) -> None:
        """One more source: its reads, its record, and its own word that its sessions changed (`on_change`: a read now
        and not at the next poll). While the app runs it is read at once, in the background, then on the clock."""
        one = SourcePoll(source, self._recorder(source), self._facts, self._seen, self._clock, self._log)  # its own
        self._polls[one.id] = one                                            # its rows are the app's from now on
        source.on_change = partial(self._changed, one)                       # a source that is polled never calls it
        self.put_sources()                                                   # a page is told who there is
        if self._running:                                                    # it joins a running app
            self._begin(one)                                                 # as at the start

    def _leave(self, source: SessionSource) -> None:
        """A source that is not there any more (`Sources.remove`): its reads end, one under way included (it publishes
        nothing: `_publish`), and its rows leave the list at once, with their part of every count and its problem.
        What is kept of them on disk stays, for the day the same account is added again. Whoever removes it lets the
        selection go first (`usecases/accounts`)."""
        one = self._polls.pop(source.source.id)                              # nothing of it is listed from now on
        one.stop()                                                           # no read of it on the clock
        source.on_change = None                                              # nor at its own word
        self._transcripts.keep_only(one.id, ())                              # what its conversations said goes
        self.put_sources()                                                   # a page is told who is left
        self._put_lists(None)                                                # the others' rows, as last read

    def put_sources(self) -> None:
        """Tell a page which CLIs and accounts there are, the sign that stands for each and what each offers, one alone
        as well as several (`model.source_state`). Nothing is read or run."""
        there = [one.source.source for one in self._polls.values()]          # who there is, the default one first
        self._hub.put("sources", sources_state(there, self._model_numbers(), self.lacking(), self._sources.chosen))

    def source_words(self) -> dict[str, tuple[str, str]]:
        """What finds each account's sessions in the filter, by its id, in their order; nothing with one alone."""
        return source_words([one.source.source for one in self._polls.values()])  # as they are now

    def lacking(self) -> dict[str, str]:
        """What each source that cannot be used now lacks, by its id (`Verdict.lacks`)."""
        return {id: one.lacks for id, one in self._polls.items() if one.lacks}  # as each was last checked

    def start(self) -> None:
        """Poll on the clock (`clock.every`), every `poll_visible_s` while a window is visible or the setting `notify`
        is not `off`, and `poll_hidden_s` otherwise (`model.settings.poll_interval`), each source on its own; the other
        rows' counts on `COUNTS_TICK_S`. The launcher polls the default source once before (`poll_once`), so its first
        timed poll comes one interval later; any other source is read now, in a task nobody waits for, and so are the
        counts, so that a pick in the first seconds finds the rows' transcripts read; the tick's runs follow."""
        self._withdraw()                                                     # never two series
        self._running = True                                                 # `set_visible` may reschedule
        default, *others = self._polls.values()                              # the one read already; the others
        default.every(self._interval(), partial(self._poll, default))        # its list
        self._counts_timer = self._clock.every(COUNTS_TICK_S, self._refresh_counts)  # the others' counts
        self._keep(asyncio.get_running_loop().create_task(self._refresh_counts()))  # their first run, now
        for one in others:                                                   # another CLI, another account
            self._begin(one)                                                 # the start waits for none

    def _begin(self, one: SourcePoll) -> None:
        """A source's first read, in the background, its record read before it; then its series on the clock."""
        async def first() -> None:
            """What an earlier run kept, then the list."""
            await one.load_once()                                            # its own record, unless it was read
            await self._poll(one)                                            # its rows, beside the others'
        self._keep(asyncio.get_running_loop().create_task(first()))          # nobody waits for it
        one.every(self._interval(), partial(self._poll, one))                # then one interval at a time

    def stop(self) -> None:
        """Cancel the timers and every task under way: a re-root, a first read, a panel's. No session is touched."""
        self._withdraw()                                                     # every series
        for task in list(self._tasks):                                       # whatever goes on in the background
            task.cancel()                                                    # ended with the backend
        self._running = False                                                # `set_visible` schedules nothing

    def _withdraw(self) -> None:
        """No series on the clock from now on; what is under way goes on (the start's first read, behind its poll)."""
        for one in self._polls.values():                                     # every source's
            one.stop()                                                       # withdrawn
        if self._counts_timer is not None:                                   # set
            self._counts_timer.cancel()                                      # withdrawn: harmless twice

    async def poll_once(self, key: str = DEFAULT) -> None:
        """One read of the source of the row `key` (`SourcePoll.read`), pushed beside what the others last gave: `rows`
        (own rows only), `need_you` and `panels.folders`. A failed list or a changed shape is pushed
        raw as `rows_problem`, never as an empty list. The records' lost sessions are drawn beside the rows
        (`shown_rows`), never in `rows`. Then what comes behind it (`usecases/behind`), never waited for longer than a
        moment. A source that is not there any more is a `LookupError`."""
        await self._poll(self._polls[self._sources.of(key).source.id])       # read, pushed, followed

    async def poll_of(self, keys: Iterable[str]) -> None:
        """One read of each source the rows `keys` are of, side by side; of the default one for none."""
        ids = dict.fromkeys(source_of(key) for key in keys) or {DEFAULT: None}  # each once
        await asyncio.gather(*(self.poll_once(full_key(id, "")) for id in ids))  # nobody waits for another

    async def _poll(self, one: SourcePoll) -> None:
        """`poll_once` of `one`: then the listeners, those of the selected row only when this read can say something of
        it (`_concerns`): a row of another source is as its own last read left it."""
        async with one.lock:                                                 # a caller's poll waits for a running one
            one.asked = False                                                # what changes from here on asks again
            await self._read(one)                                            # then reads afresh
        await self.groups.save()                                             # only when it changed one
        await self._behind.read(partial(self._concerns, one))                # the panels; a long record goes on alone
        if self._polls.get(one.id) is not one:                               # it left meanwhile, and its rows with it
            return                                                           # nobody is told of a row that is gone
        for every, listener in self._listeners:                              # the terminal follows its process
            if every or self._concerns(one):                                 # what this read is about
                await listener(self._selected())                             # now, not the one before the reading

    def _concerns(self, one: SourcePoll) -> bool:
        """Whether a read of `one` says something of the selection: its row is of that source (with nothing selected,
        the default one), or of a source nothing was read of yet: it then has no row, and the pane must say why."""
        chosen = self._polls.get(source_of(self._hub.view.selected))         # the selection's source, if it is there
        return chosen is None or chosen is one or not chosen.last.read       # its own read, or none so far

    def _changed(self, one: SourcePoll) -> None:
        """A source that knows its sessions at once says they changed: one read of it now, in the background; a second
        word before that read began asks nothing more. Nothing before the start or after the stop."""
        if self._running and not one.asked:                                  # none waits already
            one.asked = True                                                 # until it begins
            self._keep(asyncio.get_running_loop().create_task(self._poll(one)))  # as a poll

    def rows(self) -> tuple[Row, ...]:
        """The rows of each source's last read, in order: every session listed, own or not,
        never a row of the app's record (the cap, the control endpoint's caller, a name a command gives read this; a
        command that takes a session reads own rows only)."""
        return self._rows                                                    # what was read; none of one that failed

    def rows_of(self, key: str = DEFAULT) -> tuple[Row, ...]:
        """`rows` of the source of the row `key` alone: what a start's and a resume's «before» and «after», a delete's
        check, the bring's and the wake's steps compare."""
        one = self._polls.get(source_of(key))                                # its reads
        return () if one is None else one.last.rows                          # as its last read gave them

    def shown(self, cwd: str) -> str:
        """A folder as the person reads it (`~/…`), as a read learnt it; as written when none did."""
        return self._shown.get(cwd, cwd)                                     # learnt once per path

    def adopted(self, row: Row) -> None:
        """The person adopted `row`: the state it has now raises no notification."""
        if self._notices is not None:                                        # desktop notifications
            self._notices.known([row])                                       # its words now, as the last poll's

    def shown_rows(self) -> tuple[Row, ...]:
        """What the person sees: the rows of the last reads but the hidden ones, and the records' drawn rows
        (`Row.recorded`), in order: what is pushed, what `select` looks a key up in, what the panels follow."""
        return self._shown_rows                                              # the listed and the drawn

    async def load_record(self) -> None:
        """The records the last run kept (`Recorder.load`) and the groups, read once at start before the first poll."""
        await self.groups.load()                                            # `groups.json`
        for one in self._polls.values():                                     # each source's own
            await one.load()                                                 # its file

    async def hide(self, session_id: str | None, key: str = DEFAULT) -> None:
        """An accepted delete of the row `key` hides its conversation's entry (`Recorder.hide`); or nothing."""
        record = self.record_of(key)                                         # its source's
        if record is not None:                                               # built with one
            await record.hide(session_id)                                    # never drawn asleep again

    @property
    def record(self) -> Recorder | None:
        """The default source's own record, or None: what the past conversations and the agent view ask."""
        return self._polls[DEFAULT].record                                   # as built

    def record_of(self, key: str) -> Recorder | None:
        """The record that holds the app's own sessions of the source of the row `key`, or None: what `hide`, `rename`,
        `pin` and `adopt` act on."""
        one = self._polls.get(source_of(key))                                # its reads
        if one is None:                                                      # its account was forgotten
            return None                                                      # nothing of it is kept
        return self.record if one.id == DEFAULT else one.record              # as built

    def records(self) -> tuple[tuple[str, Recorder], ...]:
        """Every source's record with its source's id, the default one's first: what the history, the pins and the
        order put together."""
        held = [(id, self.record_of(full_key(id, ""))) for id in self._polls]  # each source's, or None
        return tuple((id, record) for id, record in held if record is not None)  # those that are kept

    def numbers(self) -> Numbers:
        """What the list is ordered by besides the rows' starts (`model.order`), by conversation
        (`model.source.conversation_of`): each number put by hand and each pin, whichever source's record holds it."""
        held = [(id, record.numbers()) for id, record in self.records()]     # each source's own
        places = {full_key(id, name): at for id, each in held for name, at in each.places.items()}  # by hand
        pins = {full_key(id, name): at for id, each in held for name, at in each.pins.items()}  # each pin
        return self.groups.loose(Numbers(places, pins))                     # a group's sessions have neither

    def pins(self) -> dict[str, float]:
        """Every pin, by its conversation: its instant, whichever source holds it (`numbers`)."""
        return dict(self.numbers().pins)                                     # none without a record

    def problem(self, key: str = DEFAULT) -> Problem | None:
        """The last read's problem, of the source of the row `key`: the list failed or changed shape, or None."""
        one = self._polls.get(source_of(key))                                # its reads
        return None if one is None else one.last.problem                     # as read

    def unread(self, key: str) -> bool:
        """Whether the row `key` may be there though no read lists it: its source's last read failed or was misshapen,
        or none ended yet. Never for a source that is gone: its rows went with it."""
        one = self._polls.get(source_of(key))                                # its reads
        return one is not None and (one.last.problem is not None or not one.last.read)  # failed, or not read yet

    def all_read(self) -> bool:
        """Whether every source's last read was whole: only then is a row that no read lists known to be gone."""
        return all(one.last.read and one.last.problem is None for one in self._polls.values())  # each of them

    async def follow(self) -> None:
        """The follow rule: the panels re-rooted when the selected row moved (`Followers.follow`)."""
        await self._followers.follow()                                       # from the last reads

    def let_go(self) -> None:
        """The selection is moving: every panel empties at once (`Followers.let_go`)."""
        self._followers.let_go()                                             # no read

    def follow_soon(self) -> asyncio.Task:
        """`follow` in a task of its own, its signs shown at once (`Followers.follow_soon`)."""
        return self._followers.follow_soon()                                 # never awaited by a selection

    def _keep(self, task: asyncio.Task) -> asyncio.Task:
        """Keep `task` until it ends (cancelled by `stop`), and return it."""
        self._tasks.add(task)                                                # kept: not collected mid-way
        task.add_done_callback(self._tasks.discard)                          # forgotten once it ended
        return task                                                          # for a caller

    async def folders_matching(self, typed: str) -> FolderMatchState:
        """The «another folder» field's answer: `usecases.folders` given this
        reader, the home as the environment gives it, read at the call (the homes `learn_shown` keeps are None until a
        list was read), and the folders the last reads' rows run in (`model.used.used_folders`, as the list writes
        them). Here only so that neither the launcher nor the table's `Deps` changes."""
        used = used_folders(self._rows, self._shown)                         # their one order, as read
        return await folders_matching(self._fs, str(self._env.home()), typed, used, self._hub.host)  # one delegation

    def set_visible(self, visible: bool) -> None:
        """A page reported whether any window is visible: each poll takes the interval `model.settings.poll_interval`
        gives (a change of `notify` applies here, at the next change). Turning visible polls at once."""
        if visible == self._visible:                                         # nothing changed
            return                                                           # the series go on
        self._visible = visible                                              # the new interval
        if not self._running:                                                # not started (tests, the start itself)
            return                                                           # nothing to reschedule
        for one in self._polls.values():                                     # each source
            one.every(self._interval(), partial(self._poll, one))            # its new series, for the old one
            if visible:                                                      # the person looks again
                self._clock.call_later(0, partial(self._poll, one))          # fresh rows now

    def use_layer(self, layer: Layer | None) -> None:
        """Take an optional layer, or None: the seam's call at start, once the settings are loaded."""
        self._facts.use_layer(layer)                                         # from the next poll on

    def use_asked(self, asked: Callable[[str], tuple[str, bool]]) -> None:
        """What HAIDES asks the person about the row of a key, or "", and whether an order of its is out (`usecases/lead_row`)."""
        self._facts.asked = asked                                            # from the next read on

    def use_judge(self, id: str, judge: Judge) -> None:
        """Take the check of the source `id` (`usecases/readiness`): a verdict in the place of its problem, which
        `problem()` keeps, and what it lacks beside its name."""
        self._polls[id].judge = judge                                        # until it leaves

    def use_model_numbers(self, given: Callable[[], Mapping[str, int]]) -> None:
        """Push `given()` with the sources: a number of each whose models were asked for (`usecases/model_lists`)."""
        self._model_numbers = given                                          # from the next push on

    def use_diff_seen(self, diff_seen: DiffSeen | None) -> None:
        """Take the Diff numbers once seen (`usecases/diff_seen`): every push of the rows carries `counts_seen`."""
        self._diff_seen = diff_seen                                          # from the next push on

    def use_ready(self, ready: ReadyMarks | None) -> None:
        """Take the «ready» marks (`usecases/ready_mark`): handed every read, stamped on every push of the rows."""
        self._ready = ready                                                  # from the next read on

    def put_rows(self) -> None:
        """Push the last reads' rows again, nothing read: `tab` and `select`: the Diff numbers go or come at once."""
        self._put_rows(None)                                                 # the listing as the last read gave it

    def order_again(self) -> None:
        """The shown rows ordered again from the last reads' rows and pushed, nothing read: a pin moves its row at
        once, never through a read, which can fail; a look clears a «ready» mark so (`usecases/row_marks`)."""
        self._shown_rows = self._ordered()                                   # the pins as the records hold them now
        self._put_rows(None)                                                 # the listing as the last read gave it

    def _own(self) -> tuple[Row, ...]:
        """The listed rows the person sees, in order: none hidden, each with its label."""
        return merged(visible(one.record, one.last.rows) for one in self._polls.values())  # every source's

    def _ordered(self) -> tuple[Row, ...]:
        """The rows the person sees, in order (`model.groups.arranged`), the listed ones stamped with the «ready» marks:
        the one place the shown rows are made. Nothing here counts places: a source read later finds its rows' own."""
        listed = self._own()                                                 # none hidden
        listed = listed if self._ready is None else self._ready.stamp(listed)  # «ready» on the rows that are
        drawn = [row for one in self._polls.values() for row in redrawn(one.record, one.last.drawn)]  # those asleep
        return self.groups.arranged((*listed, *drawn), self.numbers())    # whichever source each is of

    def on_selected(self, listener) -> None:
        """Be told the selected row as listed (or None), after every poll that says something of it (`_concerns`): an
        `async (row) -> None`."""
        self._listeners.append((False, listener))                            # called in order

    def on_read(self, listener) -> None:
        """As `on_selected`, after every poll of any source: for what looks at every row."""
        self._listeners.append((True, listener))                             # called in the same order

    def on_moved(self, listener) -> None:
        """Be told, at once, each time the selection moves to another row (or none): a `(row) -> None`."""
        self._followers.on_moved(listener)                                   # called in order

    def set_caller(self, key: str, caller: str) -> None:
        """Remember that the row `key` was started by an outside caller, so that the window shows it."""
        self._facts.set_caller(key, caller)                                  # kept for the backend's life

    def _selected(self) -> Row | None:
        """The selected row of the last reads, listed or drawn, or None (none selected, or not shown now)."""
        key = self._hub.view.selected                                        # the shared view's selection
        return next((r for r in self._shown_rows if r.key == key), None) if key else None  # by its key

    def _interval(self) -> float:
        """The poll's interval now: `model.settings.poll_interval` of the settings as pushed by `usecases.settings` and
        of the windows' visibility; decided there."""
        return poll_interval(self._hub.state()["settings"]["values"], self._visible)  # the settings as they are now

    async def _read(self, one: SourcePoll) -> None:
        """Read one source's list once and publish what was read, or the problem."""
        got = await one.read()                                               # its rows, as the app holds them
        if got.failed:                                                       # no list: nothing is known of a row
            return self._publish(one, got)                                   # said
        if self._notices is not None and one.record is not None:             # a row the record showed on its own
            self._notices.known([row for row in got.rows if row.key in one.record.revealed()])  # notifies nothing now
        both = [*got.rows, *got.drawn]                                       # listed, and drawn from the record
        self._homes = await learn_shown(self._fs, self._env, self._homes, self._shown, both, self._hub.host)  # as read
        followed = None if got.problem else self._followed(one, got.rows)    # a whole read only
        if followed is not None:                                             # read and moved with no await between
            old = self._hub.view.selected                                    # the key it leaves
            self._hub.apply(lambda view: follow_row(view, followed))         # its new key, the tab and file kept
            if self._diff_seen is not None:                                  # the Diff numbers once seen
                self._diff_seen.moved(old, followed)                         # its mark goes with it
        self._publish(one, got)                                              # beside what the others last gave

    def _followed(self, one: SourcePoll, rows: Sequence[Row]) -> str | None:
        """Where the selection follows its conversation after a whole read of its own source: a `sid:` key to its
        background row (`followed_key`), or a drawn row's key to the row its conversation is listed under now
        (`followed_conversation`)."""
        selected = self._hub.view.selected                                   # read now, moved with no await between
        if source_of(selected) != one.id:                                    # a row this read says nothing of
            return None                                                      # it stays where it is
        drawn = {row.key: row.session_id for row in one.last.drawn}          # the last poll's drawn rows
        return followed_key(rows, selected) or followed_conversation(rows, selected, drawn)  # either, or None

    def _publish(self, one: SourcePoll, got: SourceList) -> None:
        """Keep what one read gave and push it beside what every other source last gave: the rows (each with how long it
        waited, on the wall clock) and the drawn rows of the records beside them, in order, «n need you», the oldest
        wait, the folders' table, the problem; then the notifications' events of this read (`Notices.poll`). Only the
        listed rows count, notify and carry a conversation. Nothing of a source that left while it was read."""
        if self._polls.get(one.id) is not one:                               # it left while it was read
            return                                                           # nothing of it is listed
        one.last, whole = got, got.problem is None                           # the last read's; did it say it all?
        self.groups.read(one.id, one.record if whole else None)              # who went on, and who is gone for good
        mine = visible(one.record, got.rows)                                 # its rows the person sees
        if self._ready is not None:                                          # the «ready» marks, as read
            self._ready.read(mine, whole, one.id)                            # set or cleared at a whole read
        self._transcripts.carry(got.rows)                                    # each row's conversation, remembered
        if whole:                                                            # who is not in a whole read is gone
            self._transcripts.keep_only(one.id, (*got.rows, *got.drawn))     # and what they said with them
        self._put_lists(one.id if whole else None)                           # beside what the others last gave
        if self._notices is not None:                                        # desktop notifications
            self._notices.poll(mine, whole, one.id)                          # whole only; none hidden

    def _put_lists(self, read: str | None) -> None:
        """Push what every source last gave, together: the rows, «n need you», the oldest wait, the folders' table, the
        problem. `read` is the source just read whole, or None (`_put_rows`)."""
        self._rows = merged(each.last.rows for each in self._polls.values())  # every session listed
        self._shown_rows = self._ordered()                                   # none hidden; the pinned first
        now, own = self._clock.now(), self._own()                            # the wall clock; every source's
        self._put_rows(read)                                                 # every row the person sees
        self._hub.put("need_you", sum(1 for row in own if state_words(row).orange))  # orange
        since = [row.waiting_since for row in own if row.waiting_since is not None]  # waits
        self._hub.put("waited", waited_words(now - min(since)) if since else "")  # the oldest, in words
        self._put_folders()                                                  # the new-session panel's table
        self.put_problem()                                                   # None when all was read; a verdict

    def said_of(self, key: str = DEFAULT) -> Problem | None:
        """What the bar says of the source of the row `key`: its last read's problem, or a verdict in its place."""
        one = self._polls.get(source_of(key))                                # its reads, and its check
        return None if one is None else one.said                             # as read, or as judged

    def put_problem(self) -> None:
        """Push `rows_problem`: the default source's, else the first other one's, which names its own (`said_of`), or
        one line for the accounts signed out; nothing read. What a source has to offer may change with it."""
        said = [(self.said_of(full_key(id, "")), one.lacks) for id, one in self._polls.items()]  # the default's first
        self._hub.put("rows_problem", bar_problem(said))                     # one in the bar
        self.put_sources()                                                   # pushed only when it is another one

    def _put_rows(self, read: str | None) -> None:
        """Push `rows`: the shown rows in order, each with `counts_seen` (`DiffSeen.apply`; `read` is the source just
        read whole, or None: no mark is then dropped) and how long it waited, on the wall clock."""
        rows = self._shown_rows if self._diff_seen is None else self._diff_seen.apply(self._shown_rows, read)  # seen
        groups = self.groups.state(rows)                                    # those with a row, in order
        if groups or "groups" in self._hub.state():                          # a list with none is pushed as it was
            self._hub.put("groups", groups)                                  # before their rows
        whose = {id: one.source for id, one in self._polls.items()}          # the CLI each row runs on
        self._hub.put("rows", pushed_rows(rows, self.numbers(), self.groups.inside(rows), whose, self._shown,
                                          self._clock.now()))                # each row, its pin, its place, its group

    def _put_folders(self) -> None:
        """`panels.folders` from the rows the person sees, those asleep too, the selected session's folder first:
        at every poll, and by the followers as soon as the selection moved, so that the new-session panel never
        pre-chooses the previous session's folder. No read."""
        shown, first = self._shown.get, getattr(self._selected(), "cwd", None)  # a folder as read; the selected one
        self._hub.put("panels.folders", [FolderState(path=path, shown=shown(path, path))
                                         for path in known_folders(self._shown_rows, first)])  # C

    async def _refresh_counts(self) -> None:
        """The other rows' counts (the selected row's follow the watcher)."""
        selected = self._hub.view.selected                                   # its counts follow its watcher
        for row in self._own():                                              # every own session shown
            if row.key != selected:                                          # the others
                await self._changes.refresh(row)                             # one bounded status call each

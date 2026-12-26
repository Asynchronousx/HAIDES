"""The app's own record of its own sessions («Like an IDE»: only the sessions started in the app or opened
into it): what was open when the app or the machine stopped
comes back in the list, asleep, at its place.

The rules are `model/record`'s; this module holds the record of ONE source for the backend's life and asks the outside
world: its file (`adapters/record_store`: `record.json` for the default source, read once at `load`, written when
`model.record.due` says so, off the loop), the clock (every instant, and the stamp of a file set aside), and the
source's own history (whether a conversation is still written there: at the first whole read after the start and once an
hour on the app's clock, never at every poll). A disk that refuses is logged and the record kept in memory: the list
never fails for it. Nothing of a conversation's content is kept or logged.

The rows it is given and those it gives stand under the app's keys (`model.source.full_key`), the record and its rules
under the source's own, as the source writes them: each key is turned at this border, and a file never says whose it is
but by its name. A conversation is always named here as its source names it.

Which listed rows with no entry become own at a whole read is the claim policy the record is given (`model.own.Policy`;
the real composition gives `model.own.claimed`, or `model.own.all_listed` to a source that lists nothing from outside
the app; the fakes `tests/fakes/own.all_but`); the app's own marks (a launch's
rows, a resume's copy, an adopted session) are `mark`; a launch that found no row leaves a `claim`; Claude Code's agent
view opened in the pane leaves its own (`claim_view`, `model.own.view_claimed`), applied beside the policy. A file written
before the own rule (version 1) is brought over at `load` (`model.own.brought_over`) and version 2 written at once,
before the first read of the list; the log says how many stayed and how many went, never a name.

A fork of an own session (`model.fork`) that arrives while the app runs is own too, labelled `<its parent's shown
name> - Fork`, when the source names a fork's parent (`Capabilities.fork_parent`; else no fork joins). At a whole read
every job file still to be read is read first, off the loop; then the policy's, the view's and the fork's claims, the
merge and the labels run with no await between them. Kept in memory for the run, never written: when a whole read first
listed each background row, and what each job file read whole said.

One writer: one backend per person.
"""
from __future__ import annotations

import asyncio                                                               # one write at a time
from dataclasses import replace                                              # a record with its folder
from typing import Awaitable, Callable, Collection, Sequence                 # the rows of a read; a resolver

from ade.adapters.clock import Clock                                         # every instant; the hour of a prune
from ade.adapters.env import Env                                             # the person's home
from ade.adapters.log import Log                                             # what could not be read or kept
from ade.adapters.record_store import RecordStore                            # the source's file
from ade.adapters.source_port import SessionSource                           # whose sessions these are: its history
from ade.model import record as rules, record_words as words                 # the record's rules; what is said of it
from ade.model.fork import JobFile, first_listed, fork_candidates, fork_claimed, fork_labelled  # a fork's rules
from ade.model.order import Move, Numbers                                    # the list put in order by hand
from ade.model.own import (CLAIM_S, LaunchClaim, Policy, ViewClaim, baseline, brought_over, claimed, claims_left,  # own
                           launch_claimed, view_claimed)
from ade.model.own_tree import named                                         # what a session of a worktree goes by
from ade.model.record import OPEN, Entry, Record                             # an entry's state; an entry; the record
from ade.model.resumable import ResumeListState                              # a folder's past conversations
from ade.model.path_form import LINUX, inner                                 # a path's written forms
from ade.model.wall_clock import begun, looked                               # a wall clock that was set lets nothing go
from ade.model.source import REPORTED, full_key, full_row, own_row, split_key  # who lists all; a key, here and there
from ade.model.session import Row                                            # a row, read or drawn
from ade.usecases.moves import Moves                                         # those on their way to another account
from ade.usecases.resumable import listing                                   # the panel's past conversations, read

PRUNE_EVERY_S = 3600.0                                                       # a prune at the start, then hourly


class Recorder:
    """The record (`model.record.Record`), what was last written, and the drawn conversations of the last whole read."""

    def __init__(self, store: RecordStore | None, source: SessionSource, env: Env, clock: Clock, log: Log,
                 claim: Policy = claimed):
        """Nothing recorded until `load`; with no `store` the record lives as long as the backend. `source` is the one
        whose sessions these are. `claim` says which listed rows with no entry become own at a whole read."""
        self._store, self._env = store, env                                  # the file; the person's home
        self._id, self._whose, self._of = source.source.id, source.source.logged(), source.source  # whose; for the log
        self._history = source.conversations                                 # what is written; None: cannot be read
        self._home = source.source.home                                      # an added account's own folder
        self._forks = source.source.can.fork_parent                          # whether it names a fork's parent
        self._whole_list = source.source.can.live == REPORTED                # the app keeps that list: all there is
        self._clock, self._log, self._claim = clock, log, claim              # the instants; events; the policy
        self._claims: tuple[LaunchClaim, ...] = ()                           # launches that found no row
        self._record = Record(None, {})                                      # nothing yet
        self._written: Record | None = None                                  # as last written or read; None: unknown
        self._written_at: float | None = None                                # when this run wrote it; None: never
        self._writable = self._read_whole = False                            # True once `load` read it (or none); whole
        self._first = True                                                   # no whole read merged since the start
        self._drawn: frozenset[str] | None = None                            # conversations the last whole read drew
        self._revealed: frozenset[str] = frozenset()                         # keys the last merge showed again
        self._whole: tuple[frozenset[str], frozenset[str]] | None = None     # the last whole read: keys, those stopped
        self._view: ViewClaim | None = None                                  # the agent view's claim; None: none
        self._viewing: Callable[[], bool] = lambda: False                    # whether that view is still open
        self._view_keys: tuple[str, ...] = ()                                # the keys that claim took, in order
        self._kept_view: tuple = (None, self._viewing, ())                   # the claim before the last `claim_view`
        self._pruned_at, self._check = None, None                            # monotonic: not since the start; the clocks
        self._went_on: dict[str, str] = {}                                   # conversations left → gone on in, not told
        self.trouble, self.unkept, self._writing = None, None, asyncio.Lock()  # a damaged file, in words; why what is
        #                                                                      here is not on the disk; one write a time
        self._listed: dict[str, float | None] = {}                           # background key → first listed (monotonic)
        self.moves = Moves()                                                 # its sessions on their way to another account
        self._files: dict[str, JobFile] = {}                                 # short id → its job file, read whole

    async def load(self) -> None:
        """The record the last run kept, read once at start (before the first read of the list). A file that cannot
        be read is set aside under the stamp of `clock.now()` and the app starts with an empty record, said once in the
        log; a rename the system refuses leaves the file alone and nothing is written over it. A record with no folder
        takes the source's, as it is now."""
        folder = self._folder()                                              # where the source keeps its history
        if self._store is None:                                              # kept in memory only: nothing to read
            self._record = Record(folder, {}); return                        # empty, under this folder
        try:
            read = await self._store.read(rules.stamp(self._clock.now()))    # in a worker thread
        except OSError as error:                                             # damaged and could not be set aside
            self._writable = False                                           # never written over
            self._log.event("record.unreadable", error=f"{type(error).__name__}: {error}", **self._whose)  # said once
            self._record = Record(folder, {})                                # an empty record in memory
            self.trouble = words.not_kept(self._of.account or self._of.label, str(error)); return  # and in the window
        if read.set_aside is not None:                                       # damaged: renamed, not overwritten
            self._log.event("record.unreadable", error=read.set_aside, **self._whose)  # said once, with its new name
            self.trouble = words.damaged(self._of.account or self._of.label, read.set_aside, read.whole)  # in the window
        if read.order_problem is not None:                                   # the order put by hand is damaged
            self._log.event("order.unreadable", error=read.order_problem, **self._whose)  # said once: by the starts
        self._written, self._writable = read.record, True                    # what the disk holds now; ours to write
        self._read_whole = read.set_aside is None                            # what it lacks is known to be gone
        self._record = read.record if read.record.folder else replace(read.record, folder=folder)  # a new one's folder
        self._check = begun(self._record, self._clock.monotonic())           # the last instant the record knows
        if read.v1_copy is not None:                                         # written before the own rule
            await self._bring_over(read.v1_copy)                             # brought over, version 2 written now

    async def _bring_over(self, copy: str) -> None:
        """A version 1 record brought over (`model.own.brought_over`), how many stayed and went logged (never a
        name), and written at once, before the first read: a crash before that read cannot bring it over twice."""
        before = len(self._record.entries)                                   # every conversation it saw listed
        self._record = brought_over(self._record)                            # background sessions stay
        stayed = len(self._record.entries)                                   # how many
        self._log.event("record.brought_over", reason=f"{stayed} stayed, {before - stayed} went", path=copy,
                        **self._whose)                                       # no name of a session
        await self._save()                                                   # due: entries gone, the bring-over set

    async def merge(self, rows: Sequence[Row], whole: bool) -> None:
        """One read of the list merged (`model.record.merge`; `rows` as placed, `whole` False for a read that failed
        or dropped a misshapen entry: nothing changes). A whole read reads the forks' job files first (`_read_forks`,
        the last await before the merge), then claims and merges with no await between, each claimed fork labelled
        before the merge returns; then, at the first whole read and once an hour, the prune; then the write, when due."""
        now, own, view, forks = self._clock.now(), frozenset(), frozenset(), {}  # this read's wall clock; claimed
        rows = [own_row(row) for row in rows]                                # under the source's own keys from here on
        self._record, self._check = looked(self._record, self._check, now, self._clock.monotonic())  # was it set?
        if whole:                                                            # only a whole read claims
            at = self._clock.monotonic()                                     # a launch's claim's clock
            await self._read_forks(rows, at)                                 # the job files first: no await after it
            own = self._claim(self._record, rows, self._claims, at)          # the policy's rows
            view = self._view_claimed(rows, at) - own                        # the agent view's, beside the policy's
            forks = self._fork_claimed(rows, at, own | view)                 # an own session's forks, beside both
            self._view_keys += tuple(sorted(view - set(self._view_keys)))    # in the order they were taken
            self._wanting(launch_claimed([c for c in self._claims if c.own_tree], rows, at))  # to have a worktree
            self._claims = claims_left(self._claims, rows, at)               # used or past: gone
            self._whole = baseline(rows)                                    # what the next view's claim starts from
            if self._whole_list:                                             # what it does not list is nowhere
                self._record = rules.only_listed(self._record, rows)         # never asleep: nothing could wake it
        before, claimed = self._record, own | view | frozenset(forks)        # what the merge starts from; all claims
        if whole:                                                            # what else is kept of a row follows it
            self._went_on.update(rules.went_on(self._record, rows, self._first, claimed))  # until `went_on` asks
        self._record = rules.merge(self._record, rows, now, whole, self._first, claimed)  # the states, the fields
        self._record = fork_labelled(self._record, rows, forks)              # each fork's label, in the same merge
        self._revealed = rules.reopened(before, self._record) | view | frozenset(forks)  # and the forks'
        if whole:                                                            # a read that proves something
            self._first = False                                              # every later one sees what leaves
            if self._pruned_at is None or self._clock.monotonic() - self._pruned_at >= PRUNE_EVERY_S:  # due
                await self.prune()                                           # at the start, then hourly
        await self._save()                                                   # when due

    def went_on(self) -> dict[str, str]:
        """The rows that went on in a new conversation since the last call (`model.record.went_on`): the one left → the
        new one, each named across the sources."""
        gone, self._went_on = self._went_on, {}                              # told once
        return {full_key(self._id, old): full_key(self._id, new) for old, new in gone.items()}  # as a row's

    def lacks(self, session_id: str) -> bool:
        """Whether the conversation is known to have no entry left: never while the file could not be read whole."""
        return self._read_whole and session_id not in self._record.entries   # dropped, forgotten, or never there

    def revealed(self) -> frozenset[str]:
        """The keys of the rows the last merge made visible on its own: a session the person hid that runs again
        (`model.record.reopened`), those the agent view's claim took (not a launch's), and the forks it claimed. Their
        state at that read is taken as known (`Notices.known`), so it notifies nothing; empty after a read that was not
        whole."""
        return frozenset(full_key(self._id, key) for key in self._revealed)  # as the last merge left it

    def _folder(self) -> str | None:
        """The folder the sessions are of: the one the source's history is read from now, else the one its account was
        given; None when it has neither: a check then proves nothing."""
        return self._home if self._history is None else self._history.folder()  # the account's own

    async def _read_forks(self, rows: Sequence[Row], at: float) -> None:
        """Before any claim of a whole read (`at`, monotonic): each background row's first listing kept
        (`model.fork.first_listed`), what is kept for a row or a short id no longer listed dropped, then the job files
        of the candidates not read whole yet, by id, each off the loop; a file not read whole is kept as nothing."""
        if not self._forks or self._history is None:                         # the rule is off: this CLI names no parent
            return                                                           # nothing read, nothing kept
        self._listed = first_listed(self._listed, rows, self._first, at)     # arrivals; the first read's are old
        ids = {row.id for row in rows if row.id}                             # the short ids listed now
        self._files = {i: said for i, said in self._files.items() if i in ids}  # the rest dropped
        wanted = [row for row in fork_candidates(self._record, rows, self._listed, at)
                  if row.id and row.id not in self._files]                   # candidates still to be read
        for row in sorted(wanted, key=lambda r: r.id):                       # none, most of the time: no hop at all
            said = await self._history.fork_parent(row)                      # its file, under the source's own key
            if said is not None:                                             # read whole
                self._files[row.id] = said                                   # never again this run

    def _fork_claimed(self, rows: Sequence[Row], at: float, taken: frozenset[str]) -> dict[str, str]:
        """The forks this whole read claims (`model.fork.fork_claimed`, on the record as it is now), each with its
        parent; none that the policy or the view took (`taken`), none with the rule off."""
        if not self._forks:                                                  # this CLI names no parent
            return {}                                                        # no fork joins
        found = fork_claimed(self._record, rows, self._files, self._listed, at)  # key → parent
        return {key: parent for key, parent in found.items() if key not in taken}  # theirs stay theirs

    def claim_view(self, viewing: Callable[[], bool]) -> None:
        """Claude Code's agent view opened in the pane: from the next whole read, the rows it dispatches or resumes
        are own (`model.own.view_claimed`), against the last whole read merged before now (with none since the start,
        the claim's first whole read is its baseline and claims nothing). `viewing` says whether the view is still
        open, read at every whole read: the first that finds it closed starts the claim's `model.own.CLAIM_S`. A
        second view replaces the claim; it lives in memory only."""
        self._kept_view = (self._view, self._viewing, self._view_keys)       # for a view that does not open
        self._view = ViewClaim(*self._whole) if self._whole is not None else ViewClaim(None)  # its baseline, or none
        self._viewing, self._view_keys = viewing, ()                         # asked at every whole read; none taken

    def withdraw_view(self) -> None:
        """The view the last `claim_view` was for did not open: the claim before it is back, as it was."""
        self._view, self._viewing, self._view_keys = self._kept_view         # nothing of the withdrawn one stays

    def baseline_known(self) -> bool:
        """Whether a whole read was merged since the start: a view's claim opened now has its baseline."""
        return self._whole is not None                                       # the last whole read, if any

    def claimed_since_view(self) -> tuple[str, ...]:
        """The keys the agent view's claim (the last `claim_view`) took so far, in the order they were taken."""
        return tuple(full_key(self._id, key) for key in self._view_keys)     # as merged

    def _view_claimed(self, rows: Sequence[Row], at: float) -> frozenset[str]:
        """The keys the agent view's claim takes at this whole read (`at`, monotonic): its end heard (idempotent),
        its baseline set by this read when it had none (then nothing is taken), the claim dropped once its time is up."""
        view = self._view                                                    # the claim, if any
        if view is None:                                                     # no view opened, or its time is up
            return frozenset()                                               # nothing
        if view.until is None and not self._viewing():                       # the view ended since the last read
            view = replace(view, until=at + CLAIM_S)                         # sixty seconds from now, once
        if view.known is None:                                               # no whole read before the view
            self._view = ViewClaim(*baseline(rows), until=view.until)       # this one is its baseline
            return frozenset()                                               # it claims nothing
        self._view = None if view.until is not None and at > view.until else view  # past its time: gone
        return view_claimed(view, self._record, rows, at)                    # dispatched or resumed from the view

    def drawn(self, rows: Sequence[Row], whole: bool) -> tuple[Row, ...]:
        """The rows drawn beside `rows` (`model.record.drawn`, as `model.record.as_row`): after a read that was not
        whole, only those the last whole read drew too (none before the first)."""
        entries = rules.drawn(self._record, [own_row(row) for row in rows])  # lost, and not listed
        if whole:                                                            # this read decides
            self._drawn = frozenset(e.session_id for e in entries)           # for the reads that cannot
        else:                                                                # a failed or misshapen read
            entries = tuple(e for e in entries if self._drawn is not None and e.session_id in self._drawn)  # no new one
        return tuple(full_row(self._id, rules.as_row(e)) for e in entries)   # rows, asleep

    def first_start(self, key: str, session_id: str | None) -> int | None:
        """The start a row was placed by at an earlier start of the app (`model.record.first_start`), or None."""
        return rules.first_start(self._record, split_key(key)[1], session_id)  # by its key, then its conversation

    async def hide(self, session_id: str | None) -> None:
        """An accepted delete hides its conversation's entry (`model.record.hidden`), written when due."""
        if session_id:                                                       # a row keyed by its pid has none
            self._record = rules.hidden(self._record, session_id, self._clock.now())  # hidden now
            await self._save()                                               # a state changed: due

    def visible(self, rows: Sequence[Row]) -> tuple[Row, ...]:
        """The rows the person sees (`model.record.visible_rows`): a row not own and
        a hidden conversation's left out, each other with its label."""
        seen = rules.visible_rows(self._record, [own_row(row) for row in rows])  # not hidden, and the app's own
        return tuple(full_row(self._id, row) for row in self.moves.seen(seen))  # drawn, counted, notified

    def redrawn(self, rows: Sequence[Row]) -> tuple[Row, ...]:
        """The rows `drawn` gave at the last read, as they are now: without one hidden since, one that moves said so."""
        shown = [own_row(row) for row in rows if (kept := self.entry(row.session_id)) and kept.state != rules.HIDDEN]
        return tuple(full_row(self._id, row) for row in self.moves.seen(shown))

    def owns(self, row: Row) -> bool:
        """Whether `row` is the app's own (`model.record.owns`): an entry of any state, a pending key, a drawn row."""
        return rules.owns(self._record, own_row(row))                        # as held now

    async def mark(self, rows: Sequence[Row], outside: bool = False) -> None:
        """Rows the app itself produced, or adopts (`outside`), made own now (`model.record.marked`), written now."""
        fresh = [own_row(row) for row in rows]                               # as the source lists them
        self._record = rules.marked(self._record, fresh, self._clock.now(), outside)  # an entry, or a pending key
        await self._save()                                                   # an entry added: due

    async def give_trees(self, rows: Sequence[Row]) -> None:
        """Rows of its own that were started to work in a worktree of their own (`model.own_tree`), written at once."""
        self._wanting(named([own_row(row) for row in rows]))                 # by their conversations, or their keys
        await self._save()                                                   # due, when one is new

    def _wanting(self, names: frozenset[str]) -> None:
        """These too are to work in a worktree of their own."""
        self._record = replace(self._record, own_trees=self._record.own_trees | names)  # in memory, until a save

    def wants_tree(self, session_id: str) -> bool:
        """Whether the conversation is one of those."""
        return session_id in self._record.own_trees                          # as held now

    def begun_outside(self, row: Row) -> bool:
        """Whether the session was begun outside HAIDES (`model.begun`)."""
        return bool(named([own_row(row)]) & self._record.outside)            # by either of its names

    def claim(self, cwd: str, known: Sequence[str], host: str = LINUX, own_tree: bool = False) -> None:
        """A launch in `cwd` that listed no new row: for `model.own.CLAIM_S` of the app's clock, the first whole read
        that lists new background rows there (keys not in `known`) makes them own. `host`: whose paths these are;
        `own_tree`: they were started to work in a worktree of their own."""
        until = self._clock.monotonic() + CLAIM_S                            # sixty seconds from now
        listed = frozenset(split_key(key)[1] for key in known)               # by their own keys there
        self._claims += (LaunchClaim(cwd, until, listed, host, own_tree),)   # beside any other

    def entry(self, session_id: str) -> Entry | None:
        """The conversation's entry, or None."""
        return self._record.entries.get(session_id)                          # as held now

    def in_use(self) -> bool:
        """Whether something of this source belongs in the list, also while its CLI cannot be read: an entry that nobody
        hid, or an own row with no conversation yet."""
        kept = self._record                                                  # as last merged
        return bool(kept.pending) or any(entry.state != rules.HIDDEN for entry in kept.entries.values())  # of the list

    def entries(self) -> tuple[Entry, ...]:
        """Every entry, in the list or in the history."""
        return tuple(self._record.entries.values())                          # as held now

    async def written(self, session_id: str) -> bool:
        """Whether its CLI is known to have a file of the conversation."""
        return bool(await self._found(session_id))                           # None: not known

    def hidden(self) -> tuple[Entry, ...]:
        """Every hidden entry, the last hidden first (`model.record.hidden_entries`): this source's part of the history
        (`usecases/history`)."""
        return rules.hidden_entries(self._record)                            # newest first

    async def first_prompt(self, session_id: str) -> str | None:
        """The opening words of the conversation's first prompt, from a bounded read of its start; None with nothing
        written, a history that cannot be read, or no prompt in that read. Never logged, never kept."""
        try:
            return None if self._history is None else await self._history.first_prompt(session_id)  # the start only
        except (OSError, ValueError):                                        # gone, unreadable, not one name
            return None                                                      # nothing said of it

    async def resumable(self, folder: str, held: Collection[str], resolve: Callable[[str], Awaitable[str]],
                        host: str = LINUX) -> ResumeListState:
        """The new-session panel's past conversations of `folder` (`usecases.resumable.listing`, over this record's
        source): the folder and the home each compared as given and as `resolve` gives them (links followed), the
        conversations in `held` (a row of the list holds them) left out, each row with this record's entry for its
        conversation (its label, `hidden`), `since` on this record's clock. Each is named across the sources, as
        `resume` and `trust` take it. Nothing of it is kept or logged. `host`: the system whose paths these are."""
        home, folder = inner(str(self._env.home()), host), inner(folder, host)  # each in the one form of a path
        homes = tuple(dict.fromkeys((home, await resolve(home))))            # and resolved: `/home` is a link here
        spellings = tuple(dict.fromkeys((folder, await resolve(folder))))    # the chosen folder, both ways
        found = await listing(self._history, spellings, homes, self._record.entries, held, self._clock.now(), host)
        rows = [{**row, "session_id": full_key(self._id, row["session_id"])} for row in found["rows"]]  # across the sources
        return {**found, "rows": rows}                                       # with the dim line

    async def unwritten(self, session_id: str, listed: Sequence[str]) -> bool:
        """Whether nothing was ever sent in the conversation (Claude Code writes a transcript at the first message, and
        a resume of a conversation with none fails later in its daemon, «source session <id> not found»): True only
        when its transcript is not found while the transcript of a conversation of `listed` (those listed now) is, so
        that the history read is known to be the one the CLI writes (the prune's rule). False when it is found, and
        when nothing can be proved: a history that cannot be read, an id it refuses, no listed conversation found."""
        if self._history is None:                                            # nothing to look at
            return False                                                     # proves nothing
        try:
            if await self._history.exists(session_id):                       # written: there is a conversation
                return False                                                 # it can be continued
            for other in listed:                                             # a listed conversation's file vouches
                if other != session_id and await self._found(other):         # the reader sees Claude Code's folder
                    return True                                              # so «none» is known
        except (OSError, ValueError):                                        # no config folder, a refused id
            return False                                                     # proves nothing
        return False                                                         # nothing vouched: proves nothing

    async def hide_now(self, session_id: str, listed: bool) -> Entry | None:
        """The person's hide: the entry marked hidden now (`model.record.hidden_by_person`), held while
        `listed`, written at once; the entry as it was before (None: no entry), for a take back."""
        before = self._record.entries.get(session_id)                        # what a take back restores
        self._record = rules.hidden_by_person(self._record, session_id, self._clock.now(), listed)  # marked
        await self._save()                                                   # a state changed: due
        return before                                                        # for the caller

    async def put_back(self, entry: Entry) -> None:
        """A hide taken back (its stop failed): the entry exactly as it was (`model.record.put_back`), written."""
        self._record = rules.put_back(self._record, entry)                   # as before the mark
        await self._save()                                                   # due again

    async def restore(self, session_id: str, listed: bool) -> None:
        """A hidden entry back (`model.record.restored`): open when listed, else lost (drawn asleep); `LookupError`
        in words for an id that names no hidden entry."""
        self._record = rules.restored(self._record, session_id, listed)      # shown, or asleep
        await self._save()                                                   # a state changed: due

    async def label(self, session_id: str, label: str | None) -> None:
        """The conversation's label set, or cleared with None (`model.record.labelled`), written."""
        self._record = rules.labelled(self._record, session_id, label)       # the app's own name for it
        await self._save()                                                   # a field changed: due

    async def pin(self, session_id: str, pinned: bool) -> None:
        """The conversation's pin set now, or cleared (`model.record.pinned`: never on a hidden entry), written."""
        at = self._clock.now() if pinned else None                           # the instant it was pinned at
        self._record = rules.pinned(self._record, session_id, at)            # on top, or back at its place
        await self._save()                                                   # a field changed: due

    def pins(self) -> dict[str, float]:
        """Every drawn conversation's pin, by its id (`model.record.pins`): `model.pin.pinned_first` orders by it."""
        return rules.pins(self._record)                                      # as held now

    def numbers(self) -> Numbers:
        """What the list is ordered by besides the rows' starts (`model.order.in_order`): the numbers put by hand and
        the pins, by conversation."""
        return Numbers(rules.places(self._record), rules.pins(self._record))  # as held now

    def renumber(self, change: Move) -> None:
        """What a move changes of this record (`model.order.by_source`), in memory: a move may change several sources'
        records, and nothing is awaited between them, so that no read ever sees half of it. `save` writes it."""
        self._record = rules.renumbered(self._record, change.places, change.pins)  # the rows it names

    def change(self, rule: Callable[[Record], Record]) -> None:
        """The record as `rule` makes it, in memory, as `renumber`: a session that goes on with another account changes
        two records at once (`usecases/carry`). `save` writes it."""
        self._record = rule(self._record)                                    # nothing is awaited

    async def save(self) -> None:
        """Write what is held now, when it is due (a field `renumber` changed is)."""
        await self._save()                                                   # one write at a time

    async def forget(self, session_id: str) -> None:
        """The entry dropped for good (`model.record.forgotten`), written."""
        self._record = rules.forgotten(self._record, session_id)             # gone from the record
        await self._save()                                                   # an entry removed: due

    async def prune(self) -> None:
        """Drop what `model.record.kept` drops: hidden for thirty days (never while the wall clock was set a moment ago:
        `model.wall_clock`), or a conversation whose file is gone when the check vouches for its folder. The source's
        history is asked, the open entries first (one is enough), then each entry not listed, and only when one was
        found. A folder that cannot be read proves nothing (logged); one the source refuses is not checked."""
        self._pruned_at = self._clock.monotonic()                            # the next one in an hour
        folder = self._folder()                                              # the folder the check reads
        try:
            found = await self._listed_found()                               # a listed session's file, if any
            if any(found.values()) and self._record.folder == folder:        # the check can see that folder
                for entry in self._record.entries.values():                  # each entry not listed
                    if entry.state != OPEN:                                  # lost or hidden
                        found[entry.session_id] = await self._found(entry.session_id)  # its file, or not
        except OSError as error:                                             # no config folder there
            self._log.event("record.unchecked", error=f"{type(error).__name__}: {error}", **self._whose)  # no prune
            found = {}                                                       # nothing known
        now = self._clock.now() if self._check is None or self._check.trusted else 0.0  # 0: nothing is thirty days old
        self._record = rules.kept(self._record, now,
                                  {s: f for s, f in found.items() if f is not None}, folder)  # the rule decides

    async def _listed_found(self) -> dict[str, bool | None]:
        """The open entries' files, checked until one is found."""
        found: dict[str, bool | None] = {}                                   # session id → found
        for entry in self._record.entries.values():                          # each entry
            if entry.state == OPEN:                                          # listed by the last whole read
                found[entry.session_id] = await self._found(entry.session_id)  # its file
                if found[entry.session_id]:                                  # one is enough
                    break                                                    # the check can see
        return found                                                         # what was checked

    async def _found(self, session_id: str) -> bool | None:
        """Whether the conversation is written in the source's history; None when that cannot be read or refuses the id
        (never «gone» on a guess)."""
        try:
            return None if self._history is None else await self._history.exists(session_id)  # off the loop
        except ValueError:                                                   # not one name
            return None                                                      # not known

    async def _save(self) -> None:
        """Write the record when `model.record.due` says so; a disk that refuses is logged, once for each reason, and the
        record kept in memory, which the window says by `unkept` (the next due write tries again)."""
        now = self._clock.now()                                              # the wall clock
        if self._store is None or not self._writable:                        # in memory only, or never over that file
            return                                                           # nothing to write
        if self._written is not None and not rules.due(self._written, self._record, self._written_at, now):
            self.unkept = None; return                                       # not due: the disk holds all that counts
        async with self._writing:                                            # one write at a time
            record = self._record                                            # what is written
            try:
                await self._store.write(record)                              # whole, in a worker thread
            except (OSError, ValueError) as error:                           # the disk refused: kept in memory
                told, self.unkept = self.unkept, words.reason(error)         # for the window
                if told != self.unkept:                                      # not at every try
                    self._log.event("record.unwritten", error=f"{type(error).__name__}: {error}", **self._whose)
                return
            self._written, self._written_at, self.unkept = record, now, None  # as written


def redrawn(record: Recorder | None, rows: Sequence[Row]) -> tuple[Row, ...]:
    """`Recorder.redrawn` of `record`; `rows` as they are with none."""
    return tuple(rows) if record is None else record.redrawn(rows)           # none is drawn without one


def visible(record: Recorder | None, rows: Sequence[Row]) -> tuple[Row, ...]:
    """`Recorder.visible` of `record`, or `rows` as they are when the backend keeps no record (the
    one call `Sessions._publish` makes, so that a hidden row is never drawn, counted, notified or gone to)."""
    return tuple(rows) if record is None else record.visible(rows)          # as given, or without the hidden

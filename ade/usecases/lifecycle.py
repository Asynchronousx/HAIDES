"""Acting on sessions: start, stop, restart, delete, and the optional cap. Split from
`usecases/sessions`, which reads them.

Every command line comes from a source (`adapters/source_port`) with its working directory: an act on a session from
the source it runs on, a start from the one its caller names, else from the default one. A person's start runs in the
pane's pty; an outside caller's runs without one. A start's folder is resolved through the file reader (links followed,
as the list reports a session's `cwd`), launches of one source in one folder run one at a time, a second launch in the
pane is refused, and the new session is the entry that is new in that source's list for that folder. Nothing here
answers a dialog: what the launch shows in the pane is answered there by a person.
"""
from __future__ import annotations

import asyncio                                                               # locks, and the wait for a new entry
from dataclasses import replace                                              # one value of a line changed
from typing import Callable, Collection, Sequence                            # who is told; lists of rows

from ade.adapters.clock import Clock                                         # bounded waits for the new entry
from ade.adapters.fs_reader import FsReader                                  # a start's folder, resolved
from ade.adapters.log import Log                                             # each command run, without its prompt
from ade.adapters.source_port import SessionSource                           # the one a session starts on
from ade.model.acted import Deleted, Started, folder_path, said              # how each act ends; a start's folder
from ade.model.carry import Under, conversation                              # a move to another account
from ade.model.command_line import CliError, CliResult, CommandLine          # a line and its result
from ade.model.driving import PtyKind, in_quiet_period                       # the pane's pty; the person typing
from ade.model.hostile_path import barred                                    # what never reaches the disk
from ade.model.path_form import is_placeless, same                           # a path's written forms
from ade.model.session import Row                                            # a session
from ade.model.settings import AUTO, start_choice                            # a start's model and effort
from ade.model.source import (DEFAULT, DELETE, RESTART, Resume, Source, Start, conversation_of, full_key,
                              own_row, source_of, split_key)                 # what is asked of a source; what a key names
from ade.model.state import TrustOffer                                       # a resume refused for its folder
from ade.model.view import select                                            # selecting the new session
from ade.usecases import launch_card, own, removal                           # not started; the app's own; what may go
from ade.usecases.last_starts import LastStarts                              # what the last ones ran with
from ade.usecases.one_alive import OneAlive, RunsElsewhere                  # a conversation under another account
from ade.usecases.sessions import Sessions                                   # the list, before and after
from ade.usecases.settings import SettingsService                            # the cap; the palette's kind
from ade.usecases.sources import Sources                                     # the CLI a session runs on
from ade.usecases.stop_wins import StopWins                                  # a stop, whatever opens the session then
from ade.usecases.terminal import Terminal                                   # a person's launch runs in the pane
from ade.usecases.view import ViewHub                                        # selecting the new session
from ade.usecases.wanted_start import still_wanted                           # asked right before a launch

NEW_ENTRY_READS, NEW_ENTRY_WAIT_S = 5, 1.0                                   # after a launch: reads until its entry shows
PERSON = "the person"                                                        # who started a session from the pane
UNLISTED = "not started: no new session is listed for {cwd}: read what was said above, then start it again"


class CapReached(RuntimeError):
    """An outside caller's start was refused: the cap of live background sessions is reached."""


def _also(result: CliResult) -> str:
    """What a resume that listed nothing printed, after its words (`: <Claude Code's words>`), or nothing."""
    text = result.stderr.strip() or result.stdout.strip()                    # its own words, if any
    return f": {text}" if result.code != 0 and text else ""                  # only a failure's


class Lifecycle:
    """Starts, stops, restarts and deletes sessions; never answers a dialog."""

    def __init__(self, sources: Sources, clock: Clock, hub: ViewHub, log: Log, sessions: Sessions, terminal: Terminal,
                 settings: SettingsService, fs: FsReader):
        """No launch is running. `fs` resolves a start's folder."""
        self._sources, self._clock, self._hub, self._log, self._fs = sources, clock, hub, log, fs  # the outside world
        self._sessions, self._terminal, self._settings = sessions, terminal, settings  # fellow use cases
        self._folders: dict[tuple[str, str], asyncio.Lock] = {}              # source, folder: one launch at a time
        self._pane = asyncio.Lock()                                          # one launch in the pane at a time
        self.capped = asyncio.Lock()                                         # a caller's cap check with its launch
        self._left: Callable[[str], None] | None = None                      # None: nobody asks who is gone
        self.stops = StopWins(sources, sessions, clock, log)                 # every stop, a move's own too
        self.one_alive = OneAlive(sources, sessions, clock, self.stops.coming)  # asked before a conversation is started
        self.last: LastStarts | None = None                                  # None: the settings alone

    def use_last_starts(self, last: LastStarts) -> None:
        """What the person's last starts ran with, on every account: the launcher gives it, once it is built."""
        self.last = last                                                     # read and kept from the next start on

    async def start_for_person(self, cwd: str, prompt: str | None = None, model: str | None = None,
                               effort: str | None = None, key: str = DEFAULT, own_tree: bool = False,
                               beside: str | None = None) -> Started:
        """A person's start on the source `key` names (`Sources.named`; none given: the default one): its `start_line`
        (folder, palette kind, model, effort, prompt) run with its own environment by `terminal.launch` inside the
        pane's pty; when it ends, `sessions.poll_once` of its list and `find_new_session`; one
        new session is selected and attached (`terminal.attach(row, explicit=True)`); several select none and the
        pane says so; none leaves the launch's output on screen under «not started». Never refused by the cap.
        A list that cannot be read before the launch refuses it: the new session could not be told apart. A person
        who selected or opened any row while the launch ran (which closed its pane) keeps that selection and pane.
        A second start while a launch runs in the pane is refused at once.
        `model` and `effort` each hold a named value, `model.settings.AUTO` (no value: Claude Code's own default) or
        None (left out: the person's last choice, and with none kept, no value), turned into what runs by
        `model.settings.start_choice` right after the folder is resolved; a start is never refused for a missing
        choice. A start that worked (code 0 and at least one new row) keeps what it ran with as the person's last
        choice (`keep`), None for what was auto. `own_tree`: the session is to work in a Git worktree of its own
        (`Start.worktree`; who asks has made sure that it can: `usecases/own_tree`); never kept as a choice. `beside`:
        the conversation of the session it was asked from, whose group it joins (`own.launched`)."""
        source = self._sources.offering("start", key)                        # or refused, nothing run
        cwd = await self._resolved(cwd)                                      # links followed: the list's spelling
        model, effort = await self._choice(source, model, effort)            # named or None from here on
        if self._pane.locked():                                              # a launch waits on its dialog
            raise RuntimeError("a launch is running in the pane: answer it, or select a row to close it")
        async with self._pane, self._folder(cwd, key):                       # the pane's one launch; this folder's
            before = await self._listed("before the launch", key)            # who is there already
            line, whose = self._line(source, cwd, prompt, model, effort, own_tree), source.source.logged()  # the one
            self._log.event("launch", argv=list(line.redacted()), cwd=cwd, caller=PERSON, **whose)  # never the prompt
            try:
                code = await self._terminal.launch(line, source.environment())  # a person answers there
            except OSError as error:                                         # the folder is gone, no `claude`
                return Started(None, error=launch_card.refused(self._terminal, line, error))  # no pty: a card
            new, unread = await self._new_rows(before, cwd, code, key)       # the entries that are new for this folder
            if code == 0 and new:                                            # it worked: one row, or several
                await self.keep(key, cwd, model, effort)                     # the panel opens on it next time
            return await self._settle(new, cwd, unread or f"not started (exit code {code})", True, True, key,
                                      own_tree, beside)

    async def start_for_caller(self, cwd: str, prompt: str | None, select: bool, caller: str,
                               model: str | None = None, effort: str | None = None, key: str = DEFAULT,
                               own_tree: bool = False, beside: str | None = None) -> Started:
        """An outside caller's start, on the source `key` names as a person's: refused with `CapReached` unless
        `cap_allows` (one cap, whatever each session runs on); the same line, run without
        a pty (the source's `run`); the answer is the new row, or the error text as written («Workspace not
        trusted» included). The row is remembered with its caller (`sessions.set_caller`); the selection moves
        only when `select`, never while the person is typing. A `model` or `effort` left out is their last choice."""
        source = self._sources.offering("start", key)                        # or refused, nothing run
        cwd = await self._resolved(cwd)                                      # links followed: the list's spelling
        model, effort = await self._choice(source, model, effort)            # named or None from here on
        async with self._folder(cwd, key), self.capped:                      # the folder first: others are not held
            before = await self._listed("before the launch", key)            # who is there already
            self.within_cap()                                                # or refused
            still_wanted()                                                   # the leading may have ended meanwhile
            line, whose = self._line(source, cwd, prompt, model, effort, own_tree), source.source.logged()  # as theirs
            self._log.event("launch", argv=list(line.redacted()), cwd=cwd, caller=caller, **whose)  # never the prompt
            result = await source.run(line)                                  # no pty: its text comes back
            new, unread = await self._new_rows(before, cwd, result.code, key)  # the entries new for this folder
            if len(new) == 1:                                                # the one new session
                self._sessions.set_caller(new[0].key, caller)                # the window shows who started it
                new = (replace(new[0], caller=caller),)                      # and so does the answer
            return await self._settle(new, cwd, unread or said(result), select, False, key, own_tree, beside)

    async def keep(self, key: str, folder: str, model: str | None, effort: str | None) -> None:
        """A person's start on the source `key` names worked in `folder` (its links followed): what New session starts
        with next time. The default source's model and effort go into the settings, where they always were, another's
        into what is kept of it (`usecases/last_starts`). Nothing here fails the start."""
        if source_of(key) == DEFAULT:                                        # the one the app runs on
            self._settings.keep_last_choice(model, effort)                   # pushed with them
        if self.last is not None:                                            # the folder's account, with two or more
            await self.last.worked(source_of(key), folder, model, effort)

    async def filled(self, key: str, model: str | None, effort: str | None) -> tuple[str | None, str | None]:
        """The two words a start on the source `key` names is given, each that is left out (None) as the person's last
        start there had it (`LastStarts.filled`); left out still when nothing is kept."""
        return (model, effort) if self.last is None else await self.last.filled(source_of(key), model, effort)

    def find_new_session(self, before: Sequence[Row], after: Sequence[Row], cwd: str) -> tuple[Row, ...]:
        """The background rows of `after` whose `cwd` is `cwd` and whose key is not in `before`: one is the new
        session; none or several are told apart by the caller."""
        known, host = {row.key for row in before}, self._hub.host            # who was there already; whose paths
        return tuple(row for row in after if row.kind == "background" and same(row.cwd, cwd, host)
                     and row.key not in known)                               # new in that folder

    def source(self, key: str) -> Source:
        """Who the session `key` runs on: its CLI's name, for the words, and what it offers."""
        return self._sources.of(key).source                                  # the one its key names

    def offers(self, row: Row, what: str) -> bool:
        """Whether the CLI `row` runs on offers `what` (`Capabilities.offers`: an act, or an ability): asked first."""
        return self.source(row.key).can.offers(what)                         # as its source declares it

    async def stop(self, row: Row) -> CliResult:
        """The source's `STOP`: while the process lives. The list is read again (`StopWins.stop`)."""
        return await self.stops.stop(row)                                    # its result as written; nothing wakes it

    async def restart(self, row: Row, person: bool = False) -> CliResult:
        """The source's `RESTART`: for a session that is running or not, in its own folder. One that runs under another
        account too is not started: its result says so, with nothing run."""
        why = await self.one_alive.barred(replace(row, pid=None), person)
        if why is not None:
            return CliResult(CommandLine((), row.cwd), 1, "", why)           # said as a refusal of its CLI's is
        self.stops.wanted(row.key, row.session_id)                           # an earlier stop is over
        result = await self._sources.act(RESTART, row)                       # from another folder: «not trusted»
        self._log.event("restart", session=row.key, code=result.code)        # what ran and how it ended
        await self._sessions.poll_once(row.key)                              # the window shows what it did
        return result                                                        # as written

    async def resume(self, session_id: str, cwd: str, name: str | None = None, key: str = DEFAULT) -> CliResult:
        """A bring's resume and a wake's: the `resume_line` of the source of the row `key` (none given: the default
        one), run without a pty under the folder's launch lock, logged as a start is (the line redacted); `name`, the
        conversation's label, goes with it when there is one. Never bounded by the cap: a bring is a person's. A
        program that cannot start comes back as its result, its words as written; so does a refusal of the app's own,
        with nothing run, when the conversation runs under another account."""
        source = self._sources.of(key)                                       # the one the conversation is of
        line = source.resume_line(self._again(session_id, cwd, name, key))   # checked there
        async with self._folder(cwd, key):                                   # one launch in a folder at a time
            try:
                await self.one_alive.refuse(key, session_id, True)           # never two programs in one conversation
                self.stops.wanted(key, session_id)                           # an earlier stop is over
                result = await source.run(line)                              # no pty: its text comes back
            except RunsElsewhere as why:
                return CliResult(line, 1, "", str(why))
            except CliError as error:                                        # no such program, no such folder
                result = error.result                                        # its words, as a result
        self._log.event("resume", argv=list(result.line.redacted()), cwd=cwd, code=result.code,  # never a prompt
                        **source.source.logged())                            # whose, but the default's
        return result                                                        # as written

    def untrusted(self, result: CliResult, key: str = DEFAULT) -> bool:
        """Whether a resume (`resume`, the same `key`) was refused because nobody has trusted its folder yet."""
        return self._sources.of(key).untrusted(result)                       # its source knows its own words

    def launching(self, cwd: str, key: str) -> asyncio.Lock:
        """The lock of the starts in `cwd` on the source `key` names, for a move (`usecases/carry`)."""
        return self._folder(cwd, key)                                        # a start's own

    def goes_on_as(self, under: Under) -> Resume:
        """What the conversation of a move goes on with as itself: as the account that is left would take it up."""
        return self._again(conversation(under), under.place or under.folder, under.name, under.key)

    async def carry_line(self, under: Under, key: str) -> CommandLine:
        """What goes on with the whole conversation of a move with the account `key` names, in its folder, in the
        palette's kind, under its name."""
        source = self._sources.offering("carry", key)                        # refused before anything runs
        return await source.carry_line(self._again(conversation(under), under.folder, under.name, under.key), under.file)

    async def entered(self, cwd: str) -> str:
        """The folder a session goes on in, with every link followed; `ValueError` in words when it is gone, or cannot be
        entered: asked before the session is stopped."""
        folder = await self._resolved(cwd)                                   # there, or said
        try:
            await self._fs.list_folders(f"{folder}/.")                       # its own dot: only once it is entered
        except OSError as error:
            raise ValueError(f"the folder {cwd!r} cannot be used: {error.strerror or error}") from error
        return folder

    async def in_pane(self, line: CommandLine, source: SessionSource) -> int | None:
        """A move's line run in the pane, where a person answers what its CLI asks about the folder; how it ended.
        Refused while a launch runs there."""
        if self._pane.locked():                                              # one at a time
            raise RuntimeError("a launch is running in the pane: answer it first")
        async with self._pane:                                               # held until it ends
            return await self._terminal.launch(line, source.environment())

    async def refuse_needed(self, conversation: str, tree: str | None = None, kin: Collection[str] = ()) -> None:
        """`KeptFor` when another session needs `conversation`, or stands in the worktree `tree` that would go with it;
        `kin`: its names in other accounts."""
        await removal.refuse_needed(self._sessions, conversation, tree, self.resolve_path, kin)

    async def delete(self, row: Row) -> Deleted:
        """The source's `DELETE`, then one `sessions.poll_once`: a row still in the list means the delete
        was refused; its message is returned as written and nothing more is run. The confirmation is the
        page's, for a person; the override Claude Code may print is never run. A list that cannot be read
        afterwards proves nothing: the answer is then «not known to be deleted», with both texts. An accepted delete
        hides the conversation's entry in the app's record: it never comes back asleep. `KeptFor` when another session
        needs something of it (`usecases/removal`). A conversation that went on between accounts goes in each of them,
        and nothing of it when it runs in another one, or one of them keeps it."""
        kin = await self.one_alive.resting(row.key, own_row(row).session_id)
        await self.refuse_needed(conversation_of(row), row.cwd if self.offers(row, "worktree") else None,
                                 {conversation_of(one) for one in kin})
        for one in kin:                                                      # those that may be kept come first
            done = await self._deleted(one)
            if not done.deleted:
                return Deleted(False, f"{self.source(one.key).label}: {done.message}")
        return await self._deleted(row)

    async def _deleted(self, row: Row) -> Deleted:
        """One account's row, deleted by its CLI; what a read of its list said then."""
        result = await self._sources.act(DELETE, row)                        # the one command of a delete
        self._log.event("delete", session=row.key, code=result.code)         # what ran and how it ended
        await self._sessions.poll_once(row.key)                              # one read: is it still there?
        problem = self._sessions.problem(row.key)                            # a failed or misshapen read
        if result.code == 0 and all(r.key != row.key for r in self._sessions.rows()):  # accepted, and not listed
            self.left(row.key)                                               # whatever the list's problem is
        if problem is not None:                                              # its absence would prove nothing
            return Deleted(False, f"{said(result)}\n(the list could not be read afterwards: {problem['message']})")
        still = any(r.key == row.key for r in self._sessions.rows())         # listed after the delete?
        await self._sessions.hide(None if still else row.session_id, row.key)  # accepted: never back asleep
        return Deleted(not still, said(result))                              # refused when still listed; never retried

    def use_left(self, given: Callable[[str], None]) -> None:
        """Who is told the key of each session that a person hides or deletes here."""
        self._left = given

    def left(self, key: str) -> None:
        """The person has hidden or deleted `key`."""
        return None if self._left is None else self._left(key)

    def within_cap(self) -> None:
        """`CapReached`, in words, unless one more live session is allowed now, whichever CLI each of them runs on.
        Asked under `capped`, which its caller holds until the new one is listed."""
        cap = self._settings.get().cap                                       # a person's setting
        if not self.cap_allows(self._sessions.rows(), cap):                  # that many are live
            raise CapReached(f"the cap of {cap} live background sessions is reached: nothing was started")

    def cap_allows(self, rows: Sequence[Row], cap: int | None) -> bool:
        """True with no cap, or while fewer than `cap` background rows have a live process (`pid` present),
        whoever started them."""
        if cap is None:                                                      # no cap by default
            return True                                                      # never refused
        return sum(1 for r in rows if r.kind == "background" and r.pid is not None) < cap  # live ones only

    async def resolve_path(self, path: str) -> str:
        """`path` with every link followed by the file reader (the spelling the list writes: `/home` is a link on this
        machine), or as given when it cannot be (gone, a loop of links, no access) or must not even be looked up
        (`hostile_path.barred`: the panel asks about a folder while its path is being typed)."""
        if is_placeless(path, self._hub.host) or barred(path, self._hub.host):  # no one place; another machine
            return path                                                      # as given: the disk is not asked
        try:
            return await self._fs.resolve(path)                              # the adapter's `realpath`
        except OSError:                                                      # nothing to follow
            return path                                                      # as given

    def _folder(self, cwd: str, key: str) -> asyncio.Lock:
        """The lock of one resolved folder's launches on the source `key` names (a row is new to one source's list)."""
        return self._folders.setdefault((source_of(key), cwd), asyncio.Lock())  # made at the first launch there

    def starting(self) -> bool:
        """A start made here is under way: a row that it brings is listed, and not the app's own until its end."""
        return any(lock.locked() for lock in self._folders.values())         # each holds its folder's

    async def _resolved(self, cwd: str) -> str:
        """A start's folder with every link followed by the file reader, so that it is the list's spelling
        (`/home` is a link on some machines); a folder that does not exist is refused."""
        try:
            return await self._fs.resolve(folder_path(cwd, self._hub.host))  # absolute, then resolved on disk
        except OSError as error:                                             # missing, a loop of links, no access
            raise ValueError(f"the folder {cwd!r} cannot be used: {error.strerror or error}") from error

    async def _choice(self, source: SessionSource, model: str | None,
                      effort: str | None) -> tuple[str | None, str | None]:
        """What a start runs with (`model.settings.start_choice`), of the models and efforts of its source. The last
        choice in the settings is the default source's: another has its own. While its CLI has said no models, the words
        go as they are and its own line judges them: no start waits for a list, or is refused for want of one."""
        can, settings = source.source.can, self._settings.get()              # where the session starts
        if source.source.id != DEFAULT:                                      # nothing goes from one to another
            model, effort = await self.filled(full_key(source.source.id, ""), model, effort)  # its own last ones
            settings = replace(settings, last_model=None, last_effort=None)  # read above, or none
        if not can.models:                                                   # not asked yet, or it has none
            return None if model == AUTO else model, None if effort == AUTO else effort
        return start_choice(model, effort, settings, can.models, can.efforts)  # a value of its own

    def _line(self, source: SessionSource, cwd: str, prompt: str | None, model: str | None,
              effort: str | None, own_tree: bool) -> CommandLine:
        """The launch line, as its source writes it: in the folder, in the palette's kind, with the model and the
        effort the start runs with, each written only when named (None: no flag), in a worktree of its own or not."""
        kind = self._settings.palette().kind                                 # dark or light
        return source.start_line(Start(cwd, kind, prompt, model, effort, own_tree))  # its source writes it

    def _again(self, session_id: str, cwd: str, name: str | None, key: str) -> Resume:
        """What a past conversation of the source `key` names goes on with: its folder, the palette's kind, its label
        when it has one, and that it is to have a worktree of its own when it was started so (`Recorder.wants_tree`):
        it may not have made it yet. The same without a pty as in the pane."""
        record = self._sessions.record_of(key)                               # that source's, if any
        own_tree = record is not None and record.wants_tree(session_id)      # by the CLI's own id
        return Resume(session_id, cwd, self._settings.palette().kind, name, own_tree)

    async def _listed(self, when: str, key: str = DEFAULT) -> tuple[Row, ...]:
        """The list of the source `key` names (none given: the default one) read now, where a session is about to start;
        one that cannot be read raises with its message (`when` says what waits on it)."""
        await self._sessions.poll_once(key)                                  # a fresh read
        problem = self._sessions.problem(key)                                # failed, or misshapen
        if problem is not None:                                              # the rows could not be compared
            raise RuntimeError(f"the list could not be read {when}: {problem['message']}; nothing was started")
        return self._sessions.rows_of(key)                                   # every session of it listed now

    async def _new_rows(self, before: Sequence[Row], cwd: str, code: int | None,
                        key: str = DEFAULT) -> tuple[tuple[Row, ...], str | None]:
        """Read the list of the source `key` names (none given: the default one) until an entry new for `cwd` shows, a
        few times one second apart (bounded); after a launch that failed, once. The new rows, and, when the last read
        failed, why nothing can be known («not started» is said only of a list that was read)."""
        unread = None                                                        # the last read's failure
        for attempt in range(NEW_ENTRY_READS):                               # bounded
            if attempt:                                                      # not before the first read
                await self._sleep(NEW_ENTRY_WAIT_S)                          # the supervisor may list it a moment later
            await self._sessions.poll_once(key)                              # the list now
            problem = self._sessions.problem(key)                            # failed, or misshapen
            unread = None if problem is None else ("not known whether a session started: the list could not be "
                                                   f"read after the launch: {problem['message']}")
            new = () if problem else self.find_new_session(before, self._sessions.rows_of(key), cwd)  # by difference
            if new or code != 0:                                             # found, or the launch said it failed
                return new, None if new else unread                          # as found
        return (), unread                                                    # none showed, or none could be read

    async def _settle(self, new: tuple[Row, ...], cwd: str, failure: str, select_it: bool, person: bool,
                      key: str, own_tree: bool, beside: str | None) -> Started:
        """First, every new row is marked the app's own and one read shows it, several included; none leaves a claim
        on the folder, for the source `key` names (`usecases.own.launched`: mark, then poll, then select). Then one new
        session: selected and attached when asked (at once for a person's start in the pane, by the rest of the
        attach rule for a caller's); several: none selected; none: not started. A person's start speaks in the pane,
        and takes it, only while its launch still holds it: any selection or attach since the launch opened (the
        same row again included) closed it, and the person's pane is then left alone. A caller's start
        never writes in the pane."""
        await own.launched(self._sessions, new, cwd, key, self._hub.host, own_tree, beside)  # own, drawn; or a claim on
                                                                             # the folder
        holds = person and self._terminal.kind is PtyKind.LAUNCH             # the launch's pty is still the pane's
        if len(new) > 1:                                                     # a session started elsewhere at that moment
            if holds:                                                        # the pane shows this launch
                self._terminal.note(f"{len(new)} new sessions in {cwd}: none was selected")  # said in the pane
            return Started(None, several=new)                                # the caller tells them apart
        if not new:                                                          # nothing new for this folder
            if holds:                                                        # under the launch's output
                self._terminal.note(failure if failure.startswith("not known") else UNLISTED.format(cwd=cwd))  # there
            return Started(None, error=failure)                              # its own text
        if not person:                                                       # its end does not depend on the pane
            return await self.settled_for_caller(new[0], select_it)          # selected when asked
        if not holds:                                                        # the person moved on
            return Started(new[0])                                           # the one new session, unselected
        await self.select_new(new[0], explicit=True)                         # selected, attached at once
        return Started(new[0], selected=True)                                # the one new session

    async def settled_for_caller(self, row: Row, select_it: bool) -> Started:
        """The end of an outside caller's start, `row` being its one new session: selected when it was asked for,
        attached by the rest of the attach rule, and never while the person is typing."""
        if not select_it:                                                    # not asked
            return Started(row)                                              # the pane is as it was
        if self._typing():                                                   # the person comes first
            return Started(row, note="not selected: the person is typing (the quiet period)")  # said to the caller
        await self.select_new(row, explicit=False)                           # selected, attached by the rule
        return Started(row, selected=True)                                   # as asked

    async def select_new(self, row: Row, explicit: bool) -> None:
        """The steps that follow a new row made the app's own and drawn (a start's, a resume's): the old row's panels
        emptied at once, `row` selected, its panels re-rooted with no poll, then the attach rule (`explicit`: at once,
        as a person's own start or pick)."""
        self._sessions.let_go()                                              # the old row's panels empty at once
        self._hub.apply(lambda view: select(view, row.key))                  # the new session is selected
        self._sessions.follow_soon()                                         # its panels, with no poll
        await self._terminal.attach(row, explicit=explicit)                  # attached by the attach rule

    async def resume_for_person(self, session_id: str, cwd: str, name: str | None = None) -> Started:
        """A person's pick of a past conversation in the new-session panel, `session_id` as it is called across the
        sources (`model.source.conversation_of`: it says which CLI and account go on with it): the folder resolved as a
        start's (one that is gone is refused), the list read (one that cannot be read refuses it), a conversation the
        list holds refused (a resume of a listed conversation starts a copy), then the resume line (`resume`), the rows
        new for the folder awaited as a start's and made the app's own (none leaves a claim on the folder), and the
        conversation's row (else the one new row) selected and attached at once, only while the selection is still the
        one of the pick. No row: «not resumed», with the CLI's words when it printed any."""
        self._sources.offering("resume", session_id)                         # or refused, nothing run
        cwd = await self._resolved(cwd)                                      # links followed: the list's spelling
        before = await self._listed("before the resume", session_id)         # who is there already
        if any(conversation_of(row) == session_id for row in before):        # running, here or elsewhere
            raise ValueError(f"the conversation {session_id} is open now: nothing was resumed")
        await self.one_alive.refuse(session_id, split_key(session_id)[1], True)  # nor there: said at once
        selected = self._hub.view.selected                                   # what the person had selected
        result = await self.resume(split_key(session_id)[1], cwd, name, session_id)  # one line, under the folder's lock
        new, unread = await self._new_rows(before, cwd, result.code, session_id)  # the rows new for this folder
        trust = TrustOffer(session_id=session_id, folder=cwd) if self.untrusted(result, session_id) else None
        return await self._resumed(session_id, cwd, new, selected, unread, _also(result), trust)  # the act offered

    async def trust_and_resume(self, session_id: str, cwd: str, name: str | None = None) -> Started:
        """A person's «trust this folder and open it», after a resume its CLI refused for its folder (`session_id` as
        `resume_for_person` takes it): the folder resolved (one that is gone is refused, nothing opened), the list
        read, a conversation it holds refused, then THE resume's line (the source's `resume_line`) run in the pane's
        pty as a person's start (`Terminal.launch`), so that the CLI's own trust dialog shows there and the person
        answers it: the app never answers it, never types into it, never reads the CLI's files. Then the resume's own
        end: the rows new for the folder awaited, own, and the conversation's row selected and attached (a «no» lists
        none: the pane keeps the CLI's words, nothing is selected). Refused at once while a launch holds the pane."""
        source = self._sources.offering("resume", session_id)                # the one that refused it
        cwd = await self._resolved(cwd)                                      # links followed; a gone one refused
        if self._pane.locked():                                              # a launch waits on its dialog
            raise RuntimeError("a launch is running in the pane: answer it, or select a row to close it")
        async with self._pane, self._folder(cwd, session_id):                # the pane's one launch; this folder's
            before = await self._listed("before the resume", session_id)     # who is there already
            if any(conversation_of(row) == session_id for row in before):    # running, here or elsewhere
                raise ValueError(f"the conversation {session_id} is open now: nothing was resumed")
            await self.one_alive.refuse(session_id, split_key(session_id)[1], True)  # nor under another account
            self.stops.wanted(session_id, split_key(session_id)[1])          # an earlier stop is over
            line = source.resume_line(self._again(split_key(session_id)[1], cwd, name, session_id))  # the refused line
            self._log.event("trust", argv=list(line.redacted()), cwd=cwd, caller=PERSON, **source.source.logged())
            selected = self._hub.view.selected                               # what the person had selected
            try:
                code = await self._terminal.launch(line, source.environment())  # in the pane: Claude Code asks there
            except OSError as error:                                         # the folder is gone, no `claude`
                return Started(None, error=launch_card.refused(self._terminal, line, error))  # no pty: a card
            new, unread = await self._new_rows(before, cwd, code, session_id)  # the rows new for this folder
            return await self._resumed(session_id, cwd, new, selected, unread, "", None)

    async def _resumed(self, session_id: str, cwd: str, new: tuple[Row, ...], selected: str | None,
                       unread: str | None, also: str, trust: TrustOffer | None) -> Started:
        """A resume's own end: the new rows own (none leaves a claim on the folder); the conversation's row, else the
        one new row, selected and attached at once while the selection is still `selected`; none: «not resumed»,
        with `also` (its CLI's words) and the trust act when its folder was refused."""
        await own.launched(self._sessions, new, cwd, session_id, self._hub.host)  # own, drawn; or a claim on the folder
        row = next((r for r in new if conversation_of(r) == session_id), new[0] if len(new) == 1 else None)
        if row is None:                                                      # none, or several of other conversations
            words = unread or f"not resumed: no session of it is listed in {cwd}"  # as a start says it
            return Started(None, error=words + also, trust=trust)            # said in the panel
        if self._hub.view.selected not in (selected, row.key):               # the person moved on meanwhile; a row that
            return Started(row)                                              # slept, followed to its new key, did not
        await self.select_new(row, explicit=True)                            # selected and attached now
        return Started(row, selected=True)                                   # the conversation's row

    def _typing(self) -> bool:
        """True inside the quiet period: the person pressed something within `quiet_seconds`."""
        quiet = self._settings.get().quiet_seconds                           # a person's setting
        return in_quiet_period(self._hub.driving, self._clock.monotonic(), quiet)  # the person comes first

    async def _sleep(self, seconds: float) -> None:
        """Wait on the clock (a test advances it)."""
        done = asyncio.get_running_loop().create_future()                    # resolved by the timer
        self._clock.call_later(seconds, lambda: done.done() or done.set_result(None))  # once
        await done                                                           # until then

"""Hide, restore and forget a session.

`hide` takes a row out of the list: a background row whose process lives, or whose CLI goes on with its work though its
terminal is closed, is stopped (`Lifecycle.stop`) after its entry is marked hidden, so that the stop's own read neither
draws nor notifies it, and the mark is taken back if the stop fails; a row of another terminal, a stopped one, an asleep
one and one whose CLI offers no stop are hidden with no stop. The selection then goes to the row under it, only while it
is still on the hidden row. `hide_all` hides every session row the list draws (`usecases.search.drawn_rows`, read once):
a row `hide` would refuse is said and left; every other is marked hidden, all before any stop, and the list is read
once, drawn without them at once; the selection moves then, while it is on one of them; the live background rows are
stopped one after the other, each mark checked first (a row restored or hidden again meanwhile is left alone) and taken
back when its stop fails, or when the run is ended from outside before it; one run at a time.

`restore` brings a hidden entry back: one its CLI no longer lists asleep at its place, selected and woken by its id as a
click on an asleep row does; one it lists shown again and opened as a click opens a row, never resumed (a resume of a
listed entry starts a copy); one it does not list whose row runs another conversation now (its key listed: a `/clear` or
a `/branch`) refused, nothing written: no row could draw it. `forget` drops an entry for good: its CLI's own delete
first for an entry it lists in the background, nothing sent for any other; `forget_all` does so for every entry the
history lists, one after the other, a refusal said and the rest going on.

The rules are `model/record`'s; the record is that of the source of the row, or of the conversation, named
(`Sessions.record_of`): the history names a conversation as it is called across the sources (`usecases/history`).
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace                            # one `hide-all` under way; an outcome

from ade.model.acted import said                                             # Claude Code's words
from ade.model.led import led_keys                                           # those «Leading» draws
from ade.model.command_line import NOT_THERE, CliError, CliResult            # a stop that could not run
from ade.model.record import (HIDDEN, HISTORY_SHOWN, Entry, checked_label, entry_key,  # hidden; the history; a label
                              next_selected)                                 # its row's key; where the selection goes
from ade.model.session import Row, to_stop                                   # a session, and whether it goes on
from ade.model.session_name import shown_name                                # what a session is called
from ade.model.source import (DEFAULT, DELETE, STOP, conversation_of, own_row,  # the acts; a conversation named across
                              split_key)                                     # the sources, and in its own
from ade.model.view import View, select                                      # the selection
from ade.usecases.history import hidden, lives, names                        # every hidden entry; where one is now
from ade.usecases.lifecycle import Lifecycle                                 # stop, delete
from ade.usecases.own import MOVES, NOT_OWN, NotOwn, listed_name                    # a session outside the app
from ade.usecases.record import Recorder                                     # the app's own record
from ade.usecases.search import drawn_rows                                   # the rows the list draws
from ade.usecases.sessions import Sessions                                   # the rows
from ade.usecases.terminal import Terminal                                   # the attach rule
from ade.usecases.view import ViewHub                                        # the view
from ade.usecases.wake import RUNNING, Wake                                  # one bring or wake at a time

NO_RECORD = "{name}: this backend keeps no record of sessions: nothing was done"  # built with no `Recorder`
NO_WAKE = "restore: this backend cannot wake a session that is asleep: it is back in the list, asleep"
TAKEN_RESTORE = ("restore: its session runs another conversation now (after /clear or /branch): type /resume in that "
                 "session to go back to this one")                           # its row's key listed with another one
ALL_RUNNING = "hide-all: one is still running: nothing was done"             # a second while the first stops rows
LISTED_STILL = "forget: {name} is listed still, and its CLI offers no delete: nothing was forgotten"  # it would be back


@dataclass
class _Run:
    """One `hide-all` under way: the marked rows not ended yet, each with its record, its entry before the mark and the
    mark this run wrote; the keys hidden; what failed; the rows whose mark was taken back."""
    left: list[tuple[Recorder, Row, Entry | None, Entry | None]] = field(default_factory=list)  # in the list's order
    hidden: list[str] = field(default_factory=list)                          # by the row's key
    failed: list[dict[str, str]] = field(default_factory=list)               # `{key, error}` each
    back: list[str] = field(default_factory=list)                            # a read of their lists is owed at the end


class Hiding:
    """The record holds what is hidden, the view what is selected; of its own, only whether a `hide-all` runs."""

    def __init__(self, sessions: Sessions, lifecycle: Lifecycle, terminal: Terminal, hub: ViewHub,
                 wake: Wake | None):
        """The rows, the stop and the delete, the attach rule, the view, and the wake (None: none here)."""
        self._sessions, self._lifecycle, self._terminal = sessions, lifecycle, terminal  # fellow use cases
        self._hub, self._wake = hub, wake                                    # the view; the wake, if any
        self._all = False                                                    # a `hide-all` under way

    def _record(self, command: str, key: str = DEFAULT) -> Recorder:
        """The record of the source of the row, or of the conversation, `key`; a refusal in words when the backend
        keeps none."""
        record = self._sessions.record_of(key)                               # built by the launcher
        if record is None:                                                   # none: nothing can be hidden
            raise RuntimeError(NO_RECORD.format(name=command))               # said
        return record                                                        # to act on

    def _busy(self) -> str | None:
        """The conversation a bring or a wake is under way for (`model.source.conversation_of`), or None."""
        return None if self._wake is None else self._wake.busy()             # one at a time

    def _refusal(self, record: Recorder | None, row: Row) -> Exception | None:
        """Why `hide` refuses `row`, as the exception it raises, or None: no record of its source, not the app's, a
        `pid:` row, its wake or bring under way. Shared by `hide` (raised) and `hide_all` (said, the row left)."""
        if record is None:                                                   # its source keeps none
            return RuntimeError(NO_RECORD.format(name=listed_name(row)))     # nothing could keep it hidden
        if not record.owns(row):                                             # no entry, no pending key: not the app's
            return NotOwn(NOT_OWN.format(name=listed_name(row)))             # refused before any stop
        if not row.session_id:                                               # a `pid:` row: no conversation
            return ValueError(f"hide: {row.key} names no conversation (a row known by its process only): nothing "
                              "was hidden")                                  # nothing to record
        if self._busy() == conversation_of(row):                             # its wake or bring runs
            return RuntimeError(RUNNING)                                     # nothing changed
        if row.moving:                                                       # it goes on with another account just now
            return NotOwn(MOVES.format(name=listed_name(row)))
        return None                                                          # it may be hidden

    async def hide(self, row: Row) -> dict[str, object]:
        """`hide session`: `row`, named in what is drawn (an asleep row included), taken out of the list (5.12)."""
        record, before = self._record("hide", row.key), [r.key for r in self._sessions.shown_rows()]  # as drawn now
        refusal = self._refusal(record, row)                                 # not own, a `pid:` row, a wake under way
        if refusal is not None:                                              # refused before any stop
            raise refusal                                                    # in its own words
        stops = self._stops(row)                                             # a live background row
        old = await record.hide_now(row.session_id, listed=not row.recorded)  # marked before the stop's read
        if stops:                                                            # the app started it: stopped
            result = await self._stop(row)                                   # its read publishes without it
            if result.code != 0:                                             # refused, silent, or not run
                await record.put_back(old)                                   # the mark taken back
                await self._sessions.poll_once(row.key)                      # drawn again
                raise RuntimeError(said(result))                             # in Claude Code's words
        else:                                                                # another terminal's, stopped, asleep
            await self._sessions.poll_once(row.key)                          # one publish after the mark
        self._lifecycle.left(row.key)                                        # its orders end
        if self._hub.view.selected == row.key:                               # still on it
            after = [r.key for r in self._sessions.shown_rows()]             # as drawn now
            await self._arrow(next_selected(before, after, row.key))         # the row under it, as an arrow
        return {"hidden": row.key, "session_id": conversation_of(row)}       # what was hidden; what `restore` takes

    def _stops(self, row: Row) -> bool:
        """Whether a hide stops `row`: a background row that goes on (`model.session.to_stop`), listed (never a drawn
        one), of a CLI that offers to stop it. A row of another terminal, a stopped one and an asleep one are hidden
        with no stop."""
        runs = row.kind == "background" and to_stop(row) and not row.recorded  # the app started it and it goes on
        return runs and self._lifecycle.offers(row, STOP)                    # else it goes on, out of the list

    async def _stop(self, row: Row) -> CliResult:
        """`Lifecycle.stop`, a program that could not run as its result (`CliError`'s), never raised. A session with no
        terminal that can be given none, its folder or its CLI gone, counts as stopped: nothing here can end it, and no
        hide would ever take it out of the list."""
        try:
            result = await self._lifecycle.stop(row)                         # `claude stop <id>`, then one read
        except CliError as error:                                            # no `claude`, no such folder
            return error.result                                              # its words, as a result
        beyond = row.pid is None and result.code == NOT_THERE                # it never had a terminal to end it in
        return replace(result, code=0) if beyond else result

    async def hide_all(self) -> dict[str, object]:
        """`hide-all` (the edit mode's head control, pressed twice): every session row the list draws taken out of it as
        `hide` takes one, the stops last. One run at a time: a second while one runs is refused and does nothing. What
        was hidden and what not, each by its row's key."""
        self._record("hide-all")                                             # none: nothing can be hidden
        if self._all:                                                        # one is still stopping rows
            raise RuntimeError(ALL_RUNNING)                                  # nothing changed
        self._all = True                                                     # from here to any ending
        try:
            return await self._hide_all()                                    # the run
        finally:                                                             # answered, failed or cancelled
            self._all = False                                                # the next one may run

    def takes(self) -> tuple[Row, ...]:
        """The rows that `hide_all` would take out of the list now."""
        return tuple(row for row in self._drawn() if self._refusal(self._sessions.record_of(row.key), row) is None)

    def _drawn(self) -> tuple[Row, ...]:
        """The session rows the list draws."""
        led = led_keys(self._hub.state().get("lead"))                        # what «Leading» draws
        return drawn_rows(self._sessions, self._hub.view, led)

    async def _hide_all(self) -> dict[str, object]:
        """The run: the rows the list draws read once and marked; one read (drawn without them); the selection moved
        off them; the stops; whatever ends it, the marks not ended taken back and one read when any was."""
        before = [r.key for r in self._sessions.shown_rows()]                # as drawn before the marks
        run = await self._mark_all(self._drawn())                            # read once, all marked
        marked = {row.key for _record, row, _old, _mark in run.left}         # what this run hides
        try:
            await self._sessions.poll_of(marked)                             # the list without them, at once
            await self._move_off(before, marked)                             # before any stop
            await self._stop_all(run)                                        # one after the other
        finally:                                                             # done, or ended from outside
            await self._end(run)                                             # no row left marked and running
        return {"hidden": run.hidden, "failed": run.failed}                  # by key

    async def _mark_all(self, rows: tuple[Row, ...]) -> _Run:
        """Each row `hide` would refuse said in its words and left as it is; every other marked hidden as `hide` marks
        it, in its source's record, all before any stop, with its entry before the mark and the mark itself."""
        run = _Run()                                                         # nothing marked yet
        for row in rows:                                                     # in the list's order
            record = self._sessions.record_of(row.key)                       # its source's
            refusal = self._refusal(record, row)                             # not own, a `pid:` row, its wake runs
            if refusal is not None:                                          # left as it is, nothing stopped
                run.failed.append({"key": row.key, "error": str(refusal)})   # in the refusal's own words
                continue                                                     # the next row
            old = await record.hide_now(row.session_id, listed=not row.recorded)  # marked, written
            run.left.append((record, row, old, record.entry(row.session_id)))  # before, and the mark written
        return run                                                           # to stop

    async def _move_off(self, before: list[str], marked: set[str]) -> None:
        """The selection, while it is now on a row this run marked, goes where `hide` sends it (the row under it still
        drawn, else above, else none), as an arrow selects; anywhere else it stays."""
        selected = self._hub.view.selected                                   # at this instant
        if selected in marked:                                               # on a row just hidden
            after = [r.key for r in self._sessions.shown_rows()]             # as drawn now
            await self._arrow(next_selected(before, after, selected))        # the row under it, as an arrow

    async def _stop_all(self, run: _Run) -> None:
        """The marked rows one after the other: a row whose mark is no longer this run's (restored, or hidden again)
        left alone and in neither list; a live background row stopped, its mark taken back when the stop fails; every
        other hidden with no stop. A row leaves `run.left` once ended."""
        while run.left:                                                      # until each is ended
            record, row, old, mark = run.left[0]                             # the next one
            if _ours(record, row, mark):                                     # still the mark this run wrote
                error = await self._finish(record, row, old) if self._stops(row) else None  # the stop, if it needs one
                if error is None:                                            # stopped, or no stop to make
                    run.hidden.append(row.key)                               # hidden for good
                    self._lifecycle.left(row.key)                            # its orders end
                else:                                                        # not stopped: back in the list
                    run.failed.append({"key": row.key, "error": error})      # in its own words
                    run.back.append(row.key)                                 # drawn again at the end
            run.left.pop(0)                                                  # ended

    async def _finish(self, record: Recorder, row: Row, old: Entry | None) -> str | None:
        """One live row's stop in its own `try`: None once stopped; else what failed in its words (Claude Code's, or
        whatever was raised), its mark taken back."""
        try:
            result = await self._stop(row)                                   # `claude stop <id>`, then one read
            if result.code == 0:                                             # stopped
                return None                                                  # hidden for good
            error = said(result)                                             # refused, silent, or not run
        except Exception as raised:                                          # noqa: BLE001 — that row's, the rest go on
            error = str(raised) or type(raised).__name__                     # its own words
        await _put_back(record, old)                                         # the mark taken back
        return error                                                         # said

    async def _end(self, run: _Run) -> None:
        """Whatever ended the run: the marks of the live rows not stopped yet (a run ended from outside) taken back, so
        that a row is hidden for good only once its stop succeeded; then one read when any mark was taken back."""
        for record, row, old, mark in run.left:                              # not ended: the run was cut short
            if self._stops(row) and _ours(record, row, mark):                # running still, and marked by this run
                await _put_back(record, old)                                 # back in the list
                run.back.append(row.key)                                     # drawn again
        run.left.clear()                                                     # nothing left marked by this run
        if run.back:                                                         # a mark was taken back
            await self._sessions.poll_of(run.back)                           # drawn again

    async def restore(self, session_id: str, outside: bool) -> View:
        """`restore session_id` (as the history names it): a hidden entry back in the list, selected. Refused with
        nothing written when its CLI does not list it and its row's key is listed with another conversation
        (`TAKEN_RESTORE`): no row could draw it while that row runs."""
        session_id = lives(self._sessions, session_id)                       # it may have gone on with another account
        record, conversation = self._record("restore", session_id), split_key(session_id)[1]  # whose; its name there
        entry = record.entry(conversation)                                   # the hidden entry, if any
        if entry is None or entry.state != HIDDEN:                           # names none
            raise LookupError(f"restore: no hidden session has the id {session_id}")  # said
        rows = [own_row(r) for r in self._sessions.rows_of(session_id)]      # every row its CLI lists now, as it does
        listed = any(r.session_id == conversation for r in rows)             # it lists this one
        if not listed and any(r.key == entry_key(entry) for r in rows):      # its row runs another conversation
            raise RuntimeError(TAKEN_RESTORE)                                # nothing changed, for any caller
        if not listed and not outside and self._busy() is not None:          # one bring or wake at a time
            raise RuntimeError(RUNNING)                                      # nothing changed
        await record.restore(conversation, listed)                           # open, or lost (drawn asleep)
        await self._sessions.poll_once(session_id)                           # drawn at its place
        row = next((r for r in self._sessions.shown_rows() if conversation_of(r) == session_id), None)  # its row now
        if row is None:                                                      # not drawn (its key listed by another)
            raise LookupError(f"restore: {session_id} is back in the record but no row draws it now")  # said
        if outside:                                                          # a wake is a person's, or asked of them
            await self._arrow(row.key)
            return self._hub.view
        return await self._click(row)                                        # selected, and opened as a click

    async def _arrow(self, key: str | None) -> None:
        """Select `key` as an arrow does (no open, no wake: the attach rule after its rest); None: nothing selected.
        The same steps as `commands.arrange._selected` for an arrow: the panels emptied and re-rooted, the view, the
        attach rule."""
        row = next((r for r in self._sessions.shown_rows() if r.key == key), None)  # the row, as drawn
        self._sessions.let_go()                                              # the hidden row's panels empty at once
        self._hub.apply(lambda v: select(v, key))                            # the shared selection
        self._sessions.follow_soon()                                         # re-rooted in the background
        await self._terminal.attach(row, explicit=False)                     # the attach rule, or the words

    async def _click(self, row: Row) -> View:
        """Select `row` and open it as a click on it does (`commands.arrange._selected` with `now`): an asleep row's
        wake (the attach rule first, then `Wake.wake`; where its CLI takes no conversation up again, the card alone), a
        listed row's `attach_now` (an attach restarts a stopped one: never a resume)."""
        if row.key != self._hub.view.selected:                               # another row than the selected one
            self._sessions.let_go()                                          # its panels empty at once
        view = self._hub.apply(lambda v: select(v, row.key))                 # selected
        self._sessions.follow_soon()                                         # re-rooted in the background
        if not row.recorded or not self._lifecycle.offers(row, "resume"):    # listed; or its CLI wakes nothing
            await self._terminal.attach_now(row)                             # from a fresh read; or its card
            return view                                                      # as applied
        await self._terminal.attach(row, explicit=False)                     # the old pty closes; `asleep` shows
        if self._wake is None:                                               # no hang-up adapter: no wake here
            raise RuntimeError(NO_WAKE)                                      # said; it stays asleep, selected
        self._wake.wake(row)                                                 # in a task of its own
        return view                                                          # as applied

    async def rename(self, row: Row, text: str | None) -> dict[str, object]:
        """`rename session [label]`: `row`'s label, the app's own name for it, set from `text`
        (`model.record.checked_label`: none, spaces or its own name give its CLI's name back; refused in words out of
        bounds) and kept in the record; then one read draws it. Nothing is typed into the session."""
        record = self._record("rename", row.key)                             # its source's record
        if not row.session_id:                                               # a `pid:` row: no conversation
            raise ValueError(f"rename: {row.key} names no conversation (a row known by its process only): nothing "
                             "was renamed")                                  # nothing to record
        cli = self._lifecycle.source(row.key).label                          # named by a refusal
        label = checked_label(text, row, self._sessions.shown_rows(), cli)   # bounded, or refused
        await record.label(row.session_id, label)                            # kept, or cleared
        await self._sessions.poll_once(row.key)                              # drawn with it
        return {"key": row.key, "label": label, "name": shown_name(replace(row, label=label))}  # as the list now says

    async def forget(self, session_id: str) -> dict[str, object]:
        """`forget session_id` (as the history names it): a hidden entry dropped for good; its CLI's delete first, by
        its key, for one it lists in the background (a refusal drops nothing); nothing sent for any other. One that went
        on between accounts is forgotten in each of them, and in none while it runs in one."""
        session_id = lives(self._sessions, session_id)                       # where it is now
        record, conversation = self._record("forget", session_id), split_key(session_id)[1]  # whose; its name there
        entry = record.entry(conversation)                                   # the hidden entry, if any
        if entry is None or entry.state != HIDDEN:                           # names none
            raise LookupError(f"forget: no hidden session has the id {session_id}")  # said
        rows = [r for r in self._sessions.rows_of(session_id)
                if r.session_id == conversation and r.kind == "background"]  # its CLI lists it still
        kin = await self._lifecycle.one_alive.resting(session_id, conversation)  # and in other accounts
        if not rows:                                                         # listed: its delete asks this
            await self._lifecycle.refuse_needed(session_id)                  # another session may go on with it
        for row in rows or kin:                                              # listed in the background; each takes its
            if self._gone(row):                                              # kin along
                continue
            if not self._lifecycle.offers(row, DELETE):                      # it would be listed again as the app's own
                raise RuntimeError(LISTED_STILL.format(name=listed_name(row)))  # nothing dropped
            done = await self._lifecycle.delete(row)                         # `claude rm <id>`, one read
            if not done.deleted:                                             # refused, or not known
                raise RuntimeError(done.message)                             # nothing dropped
        for one in names(self._sessions, session_id):                        # in every account that it was in
            await self._sessions.record_of(one).forget(conversation)         # gone from the record
        return {"forgotten": session_id, "deleted": [r.key for r in rows]}   # what was done

    def _gone(self, row: Row) -> bool:
        """Whether its CLI lists it no more."""
        return all(one.key != row.key for one in self._sessions.rows_of(row.key))

    async def forget_all(self, listed: Sequence[str] | None = None) -> dict[str, object]:
        """`forget-all`: the hidden entries of `listed` (as the history named them: what the person saw), or with None
        those the history lists now (the last hidden first, `HISTORY_SHOWN` at most), forgotten for good, one after the other, each as `forget` forgets it; one that fails (its CLI refused the delete, or could
        not run) is kept and said in its own words, and the rest go on. One of `listed` that is
        hidden no more is left alone. What was forgotten, what not, and how many are hidden still."""
        self._record("forget-all")                                           # none: there is no history
        forgotten, failed = [], []                                           # the outcome of each
        every = hidden(self._sessions)                                       # the last hidden first
        seen = None if listed is None else {lives(self._sessions, id) for id in listed}  # each where it is now
        every = every[:HISTORY_SHOWN] if seen is None else [one for one in every if one.session_id in seen]
        for entry in sorted(every, key=lambda one: one.origin is None):      # first those that need another one
            try:
                await self.forget(entry.session_id)                          # Claude Code's delete first, if listed
            except CliError as error:                                        # no `claude`, no such folder
                failed.append({"session_id": entry.session_id, "error": said(error.result)})  # its words
            except (LookupError, RuntimeError, ValueError) as error:                     # refused, or no longer hidden
                failed.append({"session_id": entry.session_id, "error": str(error)})  # in its own words
            else:                                                            # dropped
                forgotten.append(entry.session_id)                           # for good
        return {"forgotten": forgotten, "failed": failed, "left": len(hidden(self._sessions))}  # by conversation


def _ours(record: Recorder, row: Row, mark: Entry | None) -> bool:
    """Whether `row`'s entry is still `mark`, the hide a `hide-all` wrote: hidden, at the same time (neither restored
    nor hidden again since)."""
    now = record.entry(row.session_id) if row.session_id else None           # the entry as held now
    return (mark is not None and mark.state == HIDDEN and now is not None and now.state == HIDDEN
            and now.hidden_at == mark.hidden_at)                             # the same hide


async def _put_back(record: Recorder, old: Entry | None) -> None:
    """A mark taken back: the entry as it was before it (`Recorder.put_back`); nothing when there was none (the mark
    then changed nothing)."""
    if old is not None:                                                      # an entry existed before the mark
        await record.put_back(old)                                           # as it was

"""The person's own shells, at most two a session, drawn in a drawer under the session.

What runs: `Env.shell_line()`, the person's login shell (interactive, its input being a terminal), in a pty of
`Adapters.new_pty` (the fake composition's runs its `cat -v` stand-in), in the folder Files shows for its session when
it starts (`Changes.shown_folder`, read once: a worktree picked later moves nothing), with the environment every pty
of the app gets. The app sets nothing in it and writes no byte of its own into it.

Who starts one: the person only, through `show` (the `shell` command) or `open_beside` (the «+»), both a person's
commands, refused at the control endpoint. A selection, an outside caller's `select` or `start`, and a start of the
app start none; none starts with no page open; at most `SHELLS_MAX` live. Who types: `type_in`, the one caller of
`Pty.feed_pty` here, called by `api/shell_socket` alone (guard): the page that owns the size and has acknowledged the
tail it was sent.

A session may run two shells side by side (`model.shell_pair`): each in a place of its own, 0 or 1, kept for its whole
life. The `shell` command starts the first place's; the «+» (`open_beside`, the `open-shell` command) starts one in
the free place, at most two a session and `SHELLS_MAX` in all; the «✕» (`end_slot`, the `end-shell` command) ends one.

What a page sees: one socket per place (the frozen `join` is the first place's, `join_slot` names the place), each
place with its own pages, owner, size and acknowledgements (`usecases.shell_slot.ShellSlot`). A place shows the
selected session's shell of that place while the view's `shell` is true. When what a place shows changes, its pages
get a numbered `reset`, the shell is told the place's size, then each page gets its tail (`usecases.shell_tail`: the last
of its output, each part after the grid it was drawn on) and a `{type: "tail"}` frame; a page that joins, and a page whose socket
fell behind and drained (`resync`), get the same. A page's bytes reach a shell only once it acknowledged that place's
reset, which it does once its widget wrote the tail: what the widget answers to the queries in a tail is dropped. Page
numbers are unique across the places, so `type_in(page, data)` finds the place of `page`.

What ends one: its session hidden or deleted, seen in a whole read of the list (no problem) where no row holds its
conversation either (a row that changed its key keeps both); the backend's end (`end_all`, all at once);
the person's «✕» (`end_slot`, the same end as the backend's: a hang-up, then TERM, then KILL); its own end (`exit`).
One of two ended leaves the width to the other; the last one closes the drawer when it was shown. A page leaving ends
nothing (a reload never kills a running job): with no page its output goes to its tail only. The log gets
`shell.started` and `shell.ended`, never a byte of a shell.
"""
from __future__ import annotations

import asyncio                                                               # the ends, at once; one start at a time
from dataclasses import dataclass, field                                     # one live shell
from typing import Callable                                                  # the pty's maker

from ade.adapters.clock import Clock                                         # when it started; work after a push
from ade.adapters.env import Env                                             # the program, the environment
from ade.adapters.fs_reader import FsReader                                  # the folder, still there
from ade.adapters.log import Log                                             # two events, never bytes
from ade.adapters.pty_bridge import Pty, PtyClosed                           # the pty
from ade.model.merge import holders                                          # where each conversation is now
from ade.model.paths import program_name                                     # the program's, without its folder
from ade.model.session import Row                                            # a session
from ade.model.settings import SHELLS_MAX                                    # the bound
from ade.model.shell_pair import (FULL_WORDS, NOT_A_SLOT, NOT_THERE, SLOTS, Pair, ended, focused,  # two side by side
                                  free_slot, opened)
from ade.model.shell_state import shell_pair_state                           # the part
from ade.model.source import conversation_of                                 # a conversation, across the sources
from ade.model.unstarted import unstarted                                    # why a shell did not start
from ade.model.view import set_shell                                         # the drawer shown or hidden
from ade.usecases import shell_slot                                          # one place's pages
from ade.usecases.changes import Changes                                     # the folder Files shows
from ade.usecases.sessions import Sessions                                   # the rows, the last read's problem
from ade.usecases.shell_tail import Tail                                     # its last output, kept
from ade.usecases.terminal_types import PageSink                             # a page's sink
from ade.usecases.view import ViewHub                                        # the view, the pushed tree

FRAME_TAIL = shell_slot.FRAME_TAIL                                           # backend → page: the tail ends here
ENDED_AT_ONCE_S = 2.0                                                        # a shell that ends sooner: said in words
NO_SELECTION = "shell: no session is selected"                               # nothing to start a shell for
NO_PAGE = "shell: no page is open: a shell starts from a window"             # never by itself


@dataclass(eq=False)
class _Shell:
    """One live shell: its row's key (it follows its conversation), its place, its pty, its program, its start, its
    tail."""
    key: str                                                                 # the row it belongs to now
    slot: int                                                                # its place in the drawer, for life
    pty: Pty                                                                 # its pty
    program: str                                                             # as run
    started: float                                                           # on the monotonic clock
    tail: Tail                                                               # its last output, bounded


@dataclass(eq=False)
class _Held:
    """One session's live shells: by place, their drawn order and focus, and the conversation they follow."""
    conversation: str | None                                                 # `conversation_of` its row, followed
    shells: dict[int, _Shell] = field(default_factory=dict)                  # place → its shell
    pair: Pair = Pair()                                                      # the order drawn, the focus


class Shells:
    """The live shells, the pages of the drawer, and which shell they show."""

    def __init__(self, new_pty: Callable[[], Pty], env: Env, clock: Clock, hub: ViewHub, sessions: Sessions,
                 changes: Changes, fs: FsReader, log: Log):
        """No shell and no page. The hub is followed for the selection and the view's `shell`."""
        self._new_pty, self._env, self._clock, self._log = new_pty, env, clock, log  # the outside world
        self._hub, self._sessions, self._changes, self._fs = hub, sessions, changes, fs  # fellow use cases
        self._slots = tuple(shell_slot.ShellSlot() for _ in SLOTS)           # each place's pages and shown shell
        self._where: dict[int, tuple[int, int]] = {}                         # page → (its place, the place's number)
        self._next_page = 1                                                  # page numbers, unique across places
        self._shells: dict[str, _Held] = {}                                  # row key → its live shells
        self._note: str | None = None                                        # the last refusal or end, in words
        self._lock = asyncio.Lock()                                          # one start at a time
        self._view = (hub.view.selected, hub.view.shell)                     # what the pages were last shown for
        hub.subscribe(self._seen)                                            # every push: did the view move?

    def join(self, sink: PageSink) -> int:
        """A page opened its shell socket for the first place: told it owns nothing, the size, the current number,
        then the tail (`join_slot` with place 0)."""
        return self.join_slot(sink, 0)                                       # the first place's socket

    def join_slot(self, sink: PageSink, slot: int) -> int:
        """A page opened its shell socket for the place `slot` (0 or 1, else `ValueError`): as `join`, with that
        place's size, number and tail. The page number it returns is unique across the places."""
        if slot not in SLOTS:                                                # a place that does not exist
            raise ValueError(NOT_A_SLOT)                                     # refused before anything is sent
        page, self._next_page = self._next_page, self._next_page + 1         # its number for every call
        self._where[page] = (slot, self._slots[slot].join(sink))             # owner, size, reset, tail
        return page                                                          # to leave with

    def leave(self, page: int) -> None:
        """A page closed its shell socket: its reports end with it; no shell ends."""
        slot, inner = self._where.pop(page, (None, None))                    # its place, if it joined
        if slot is not None:                                                 # a page this module knows
            self._slots[slot].leave(inner)                                   # its owner, size, acknowledgement

    def type_in(self, page: int, data: bytes) -> None:
        """THE person's bytes from a drawer's widget (keys, paste, mouse): handed to the `Pty.feed_pty` of the shell
        its place shows, unchanged, when `page` owns that place's size and has acknowledged the tail it was sent;
        else dropped. A byte of one place never reaches the other's shell."""
        slot, inner = self._where.get(page, (None, None))                    # the page's place
        place = self._slots[slot] if slot is not None else None              # its pages, its shown shell
        if place is None or not place.may_type(inner):                       # unknown, or not its turn
            return                                                           # dropped
        try:
            place.shown.pty.feed_pty(data)                                   # the person's bytes, unchanged
        except PtyClosed:                                                    # it ended a moment ago
            return                                                           # nothing was written

    def resize(self, page: int, cols: int, rows: int) -> None:
        """A page's size: taken from the owner of its place (any page while none owns), told to that place's shell."""
        slot, inner = self._where.get(page, (None, None))                    # the page's place
        if slot is not None:                                                 # a page this module knows
            self._slots[slot].resize(inner, cols, rows)                      # SIGWINCH when taken

    def report(self, page: int, kind: str, value: bool) -> None:
        """A page's report: `input` (a key or a press in a place's widget) makes it that place's owner, and gives the
        place the focus of its session's pair; the others change nothing."""
        slot, inner = self._where.get(page, (None, None))                    # the page's place
        if slot is None or not self._slots[slot].report(inner, kind):        # not the person's act there
            return                                                           # nothing changes
        shown = self._slots[slot].shown                                      # the shell typed in
        held = self._shells.get(shown.key) if shown is not None else None    # its session's shells
        if held is not None and focused(held.pair, slot) != held.pair:       # the keys moved to this place
            held.pair = focused(held.pair, slot)                             # recorded
            self._soon()                                                     # pushed

    def acknowledge(self, page: int, n: int) -> None:
        """A page's widget wrote the tail of its place's reset numbered `n`: its bytes may reach that shell now."""
        slot, inner = self._where.get(page, (None, None))                    # the page's place
        if slot is not None:                                                 # a page this module knows
            self._slots[slot].acknowledge(inner, n)                          # kept for `may_type`

    def resync(self, page: int) -> None:
        """A page whose socket fell behind (its queue emptied) has drained: the reset, the tail and its end again,
        never a close."""
        slot, inner = self._where.get(page, (None, None))                    # the page's place
        if slot is not None:                                                 # a page that left gets nothing
            self._slots[slot].resync(inner)                                  # that place's reset and tail

    async def show(self, shown: bool | None) -> None:
        """The `shell` command: show the drawer (`True`), hide it (`False`), or the other way (None). Showing it for a
        selected session with no shell starts that session's shell in the first place; refused in words with nothing
        selected, with no page open, at the bound, with its folder gone, or when the program cannot start. Hiding it
        ends no shell: shown again, the same shells in the same places."""
        want = (not self._hub.view.shell) if shown is None else bool(shown)  # what is asked
        if want:                                                             # shown: a shell for the selection
            row = self._selected_row()                                       # as the person sees it
            if row is None:                                                  # nothing selected, or not drawn
                raise self._refuse(NO_SELECTION)                             # said
            async with self._lock:                                           # two presses start one shell
                if row.key not in self._shells:                              # none yet
                    await self._start(row, 0)                                # started, or refused in words
            self._note = None                                                # nothing left to say
        self._hub.apply(lambda view: set_shell(view, want))                  # the drawer, kept in the layout
        self._soon()                                                         # shown now, even with the view unchanged

    async def open_beside(self) -> None:
        """The «+» (`open-shell`): a shell for the selected session in its free place, drawn at the right of the one
        that runs, with the focus, in the folder Files shows at its start; the drawer shown. Refused in words with
        nothing selected, with two running for that session (`model.shell_pair.FULL_WORDS`), with no page open, at
        `SHELLS_MAX`, with its folder gone, or when the program cannot start."""
        row = self._selected_row()                                           # as the person sees it
        if row is None:                                                      # nothing selected, or not drawn
            raise self._refuse(NO_SELECTION)                                 # said
        async with self._lock:                                               # one start at a time
            held = self._shells.get(row.key)                                 # its shells, if any
            slot = free_slot(held.pair if held is not None else Pair())      # the first free place
            if slot is None:                                                 # two run already
                raise self._refuse(FULL_WORDS)                               # said, with how to free one
            await self._start(row, slot)                                     # started, or refused in words
        self._note = None                                                    # nothing left to say
        self._hub.apply(lambda view: set_shell(view, True))                  # the drawer shown
        self._soon()                                                         # the places follow

    async def end_slot(self, key: str | None, slot: int) -> None:
        """The «✕» pressed twice (`end-shell`): the shell of the session `key` in the place `slot` ends as the
        backend's end ends every shell (`Pty.close`: a hang-up, then TERM, then KILL to its process group), logged
        `shell.ended`. One of two ended: the other takes the width and the keys; the last one: the drawer closes when
        it shows that session. Refused in words with no session (`key` None), and when no shell runs there (a press
        that came late)."""
        if key is None:                                                      # nothing selected
            raise self._refuse(NO_SELECTION)                                 # said
        if slot not in SLOTS:                                                # a place that does not exist
            raise self._refuse(NOT_A_SLOT)                                   # said
        held = self._shells.get(key)                                         # the session's shells
        shell = held.shells.get(slot) if held is not None else None          # the one in that place
        if shell is None:                                                    # ended already, or never there
            raise self._refuse(NOT_THERE)                                    # nothing ended
        self._forget(shell)                                                  # not live any more
        await self._end(shell)                                               # hung up, then the signals; logged

    def follow(self, left: str, now: str) -> None:
        """The conversation `left` goes on as `now` (another account's: `usecases/carry`): what runs for it is that
        one's from the next read on, in its row, and no read ends it."""
        for held in self._shells.values():
            if held.conversation == left:
                held.conversation = now

    async def polled(self, row: Row | None) -> None:
        """After every poll of any source (`Sessions.on_read`): a whole read ends the shells of its source whose
        session is gone from the rows the person sees (hidden or deleted) and whose conversation no row holds; shells
        whose conversation is held by another row follow it to that key, both of a pair together. A read with a problem
        (a list that timed out) ends nothing of its source."""
        rows = self._sessions.shown_rows()                                   # hidden ones left out
        keys = {r.key for r in rows}                                         # the rows' keys
        holder = holders(rows)                                               # conversation → its row now
        gone, moved = [], False                                              # to end; whether a key changed
        for key, held in list(self._shells.items()):                         # every session with shells
            if self._sessions.problem(key) is not None:                      # not a whole read of its source
                continue                                                     # nothing ends
            new = holder.get(held.conversation) if key not in keys else key  # where they belong now
            if new is None or (new != key and new in self._shells):          # gone, or its new key has shells
                gone += self._shells.pop(key).shells.values()                # they end
            elif new != key:                                                 # the same conversation, a new key
                for shell in held.shells.values():                           # both of a pair
                    shell.key = new                                          # follow it
                self._shells[new], moved = self._shells.pop(key), True       # kept under its new key
        if gone or moved:                                                    # what the pages show may change
            self._soon()                                                     # after this poll
        await asyncio.gather(*(self._end(shell) for shell in gone))          # hung up together

    def at_work(self, key: str) -> bool:
        """Whether a program runs in a shell beside the row `key`: it would end with the row."""
        held = self._shells.get(key)                                         # None: it has no shell
        return held is not None and any(shell.pty.busy() for shell in held.shells.values())

    async def end_all(self) -> None:
        """The backend ends: every shell hung up at once."""
        shells = [s for held in self._shells.values() for s in held.shells.values()]  # both of every pair
        self._shells = {}                                                    # none from now on
        await asyncio.gather(*(self._end(shell) for shell in shells))        # all at once

    async def _start(self, row: Row, slot: int) -> None:
        """Start a shell of `row` in the place `slot`, in the folder Files shows for it now, or raise the refusal."""
        if not self._slots[slot].pages.count:                                # no window: no shell
            raise self._refuse(NO_PAGE)                                      # said
        if self._live() >= SHELLS_MAX:                                       # the bound, both of a pair counted
            raise self._refuse(f"shell: {SHELLS_MAX} shells run already: `exit` in one, or hide its session, to "
                               "free one")                                   # how to free one
        folder = self._changes.shown_folder(row)                             # read once
        try:
            await self._fs.resolve(folder)                                   # still there
        except OSError:                                                      # gone, or not readable
            raise self._refuse(f"shell: the folder {folder} is gone: no shell started") from None
        line = self._env.shell_line()                                        # the person's shell, as a login shell
        program = line[0]                                                    # `$SHELL`, the account's, or the last resort
        pty, size = self._new_pty(), self._slots[slot].pages.size            # unopened; its place's widget's grid
        shell = _Shell(row.key, slot, pty, program, self._clock.monotonic(), Tail(*size))  # not open yet
        pty.on_output(lambda data: self._output(shell, data))                # its bytes
        pty.on_exit(lambda code: self._exited(shell, code))                  # its end
        try:
            await pty.open(line, folder, self._env.pty_environment(), *size)  # the whole line, as the host gives it
        except (OSError, ValueError) as error:                               # the program is not there, or refused
            raise self._refuse(f"shell: {unstarted(program, folder, error)}") from None  # no other program tried
        held = self._shells.setdefault(row.key, _Held(conversation_of(row)))   # the session's shells
        held.conversation, held.shells[slot] = conversation_of(row), shell   # live, following its conversation
        held.pair = opened(held.pair, slot)                                  # drawn at the right, with the keys
        name = program_name(program, self._hub.host)                         # its name alone
        self._log.event("shell.started", session=row.key, name=name)         # no folder, no bytes

    def _live(self) -> int:
        """How many shells run, every session's together."""
        return sum(len(held.shells) for held in self._shells.values())       # both of each pair

    def _output(self, shell: _Shell, data: bytes) -> None:
        """A shell's bytes: into its tail, and to its place's pages when shown."""
        shell.tail.add(data)                                                 # kept
        self._slots[shell.slot].output(shell, data)                          # its place's pages draw it when shown

    def _exited(self, shell: _Shell, code: int | None) -> None:
        """A shell ended by itself: forgotten, logged, said when it ended at once; the other of a pair takes the
        width, and the drawer closes when it was the last one shown. A shell this module ended is logged by `_end`."""
        held = self._shells.get(shell.key)                                   # its session's shells
        if held is None or held.shells.get(shell.slot) is not shell:         # ended here, or replaced
            return                                                           # nothing more to say
        self._log.event("shell.ended", session=shell.key, code=code)         # the key, the code
        if self._clock.monotonic() - shell.started < ENDED_AT_ONCE_S:        # a `nologin`, a program that failed
            name = program_name(shell.program, self._hub.host)               # its name alone
            self._note = f"shell: {name} ended at once (exit code {code})"   # said
        self._forget(shell)                                                  # not live; the drawer follows

    def _forget(self, shell: _Shell) -> None:
        """A shell is no longer live: out of its session's pair, whose other shell takes the width and the keys; the
        last one of the session shown closes the drawer, as an `exit` does; the places follow."""
        held = self._shells[shell.key]                                       # its session's shells
        del held.shells[shell.slot]                                          # its place is free
        held.pair = ended(held.pair, shell.slot)                             # the other takes the width
        view = self._hub.view                                                # as it is now
        if not held.shells:                                                  # it was the last one
            del self._shells[shell.key]                                      # the session runs no shell
            if view.shell and view.selected == shell.key:                    # its drawer is shown (or about to be)
                self._hub.apply(lambda v: set_shell(v, False))               # closed; the next opening starts anew
        self._soon()                                                         # the pages follow

    async def _end(self, shell: _Shell) -> None:
        """Hang a shell up (then TERM, then KILL, as `Pty.close` does) and log its end."""
        code = await shell.pty.close()                                       # its job gets the hang-up
        self._log.event("shell.ended", session=shell.key, code=code)         # the key, the code

    def _seen(self, state: object) -> None:
        """Every push: when the selection or the view's `shell` moved, the pages are shown what follows, on the clock
        and never inside this push."""
        now = (self._hub.view.selected, self._hub.view.shell)                # what decides what is shown
        if now != self._view:                                                # moved
            self._view = now                                                 # once
            self._soon()                                                     # after this push

    def _soon(self) -> None:
        """Show the pages what they should see, on the clock's next turn."""
        self._clock.call_later(0, self._reshow)                              # outside any push

    def _reshow(self) -> None:
        """What each place shows: the selected session's shell of that place while the drawer is shown (a change is
        that place's numbered reset, the size, then each page's tail); the part is pushed either way."""
        view = self._hub.view                                                # as it is now
        held = self._shells.get(view.selected) if view.selected else None    # the selected session's shells
        for slot, place in enumerate(self._slots):                           # each place
            place.show(held.shells.get(slot) if held is not None and view.shell else None)  # wanted there
        pair = held.pair if held is not None else Pair()                     # their order and focus, or none
        self._hub.put("shell", shell_pair_state(pair, view.selected, self._note))  # drawn by every page

    def _selected_row(self) -> Row | None:
        """The selected row as the person sees it, or None."""
        key = self._hub.view.selected                                        # the shared view's selection
        return next((r for r in self._sessions.shown_rows() if r.key == key), None) if key else None  # by key

    def _refuse(self, words: str) -> RuntimeError:
        """A refusal: kept as the part's note and pushed, then raised by the caller (the table answers it)."""
        self._note = words                                                   # the drawer and the key menu say it
        self._soon()                                                         # pushed
        return RuntimeError(words)                                           # raised there

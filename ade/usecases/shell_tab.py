"""The Shell tab's shells: one a session, drawn over the pane's whole height when the Shell tab is shown, beside the
drawer's (`usecases.shell`), never one of them.

What runs: as the drawer's, `Env.shell_line()` (a login shell) in a pty of `Adapters.new_pty`, in the folder Files
shows for its session when it starts (`Changes.shown_folder`, read once), with the environment every pty of the app
gets; the app writes no byte of its own into it.

Who starts one: a page's click on «Shell», ↵ or a press on the tab's words, through `open` (the `tab` command names
`shell` and comes from a page), and the account row's switch (`usecases.account`), through `open_line`, which runs a
line of its own in place of the login shell, in the same folder and environment; never the `tab` key, an outside caller, a
selection, a kept layout or a start of the app, and none with no page open; at most `SHELLS_MAX` live, apart from the drawer's. `open` never raises: a refusal is
said in the session's words. Who types: `type_in`, called by `api/shell_socket` alone (guard): the page that owns the
size and has acknowledged the tail it was sent.

What a page sees: one socket (`api/shell_socket.TAB_ROUTE`), one place (`usecases.shell_slot.ShellSlot`), which shows
the selected session's shell on every tab: only a change of the selection resets the widget (a reset per tab switch
would cut the history and draw a running program again from its tail). The part `shell_tab` is pushed when the
selection moves or a shell starts, ends or is refused: whether one runs, its words, and its session's note.

What ends one: as the drawer's, its session hidden or deleted in a whole read where no row holds its conversation
(a row that changed its key keeps it), the backend's end (`end_all`), its own end (`exit`), which is said in its
session's note; no control ends one. A page leaving ends nothing. The log gets `shell_tab.started` and
`shell_tab.ended`, never a byte of a shell.

`_start`, `_output`, `_exited`, `polled`, `end_all` and `_reshow` copy `usecases.shell.Shells`' for one place: a fix
to either copy is made in both, until one per-shell module serves both.
"""
from __future__ import annotations

import asyncio                                                               # the ends, at once; one start at a time
from dataclasses import dataclass                                            # one live shell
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
from ade.model.shell_state import shell_state                                # the part
from ade.model.source import conversation_of                                 # a conversation, across the sources
from ade.model.unstarted import unstarted                                    # why a shell did not start
from ade.usecases.changes import Changes                                     # the folder Files shows
from ade.usecases.sessions import Sessions                                   # the rows, the last read's problem
from ade.usecases.shell_slot import ShellSlot                                # the tab's one place
from ade.usecases.shell_tail import Tail                                     # its last output, kept
from ade.usecases.terminal_types import PageSink                             # a page's sink
from ade.usecases.view import ViewHub                                        # the view, the pushed tree

PART = "shell_tab"                                                           # the pushed part
NO_PAGE = "shell: no page is open: a shell starts from a window"             # never by itself
AT_BOUND = (f"shell: {SHELLS_MAX} shells run in Shell tabs already: `exit` in one, or hide its session, to free "
            "one")                                                           # how to free one
ALREADY = "shell: a shell already runs in this session's Shell tab: run `{line}` there"  # a line given, a shell running


@dataclass(eq=False)
class _Shell:
    """One live shell: its row's key, the conversation it follows, its pty, its program, its start, its tail."""
    key: str                                                                 # the row it belongs to now
    conversation: str | None                                                 # `conversation_of` its row, followed
    pty: Pty                                                                 # its pty
    program: str                                                             # as run
    started: float                                                           # on the monotonic clock
    tail: Tail                                                               # its last output, bounded


class _Refused(Exception):
    """A start refused: its words, kept as the session's note."""


class TabShells:
    """The Shell tab's live shells, its pages, and which shell they show."""

    def __init__(self, new_pty: Callable[[], Pty], env: Env, clock: Clock, hub: ViewHub, sessions: Sessions,
                 changes: Changes, fs: FsReader, log: Log):
        """No shell and no page. The hub is followed for the selection only."""
        self._new_pty, self._env, self._clock, self._log = new_pty, env, clock, log  # the outside world
        self._hub, self._sessions, self._changes, self._fs = hub, sessions, changes, fs  # fellow use cases
        self._slot = ShellSlot()                                             # the pages and the shell they show
        self._shells: dict[str, _Shell] = {}                                 # row key → its live shell
        self._notes: dict[str, str] = {}                                     # row key → its last refusal or end
        self._lock = asyncio.Lock()                                          # one start at a time
        self._selected = hub.view.selected                                   # what the pages were last shown for
        hub.subscribe(self._seen)                                            # every push: did the selection move?

    def join(self, sink: PageSink) -> int:
        """A page opened the tab's socket: told it owns nothing, the size, the current number, then the tail."""
        return self._slot.join(sink)                                         # its number

    def leave(self, page: int) -> None:
        """A page closed the tab's socket: its reports end with it; no shell ends."""
        self._slot.leave(page)                                               # its owner, size, acknowledgement

    def type_in(self, page: int, data: bytes) -> None:
        """THE person's bytes from the tab's widget (keys, paste, mouse): handed to the `Pty.feed_pty` of the shell
        shown, unchanged, when `page` owns the size and has acknowledged the tail it was sent; else dropped."""
        if not self._slot.may_type(page):                                    # unknown, or not its turn
            return                                                           # dropped
        try:
            self._slot.shown.pty.feed_pty(data)                              # the person's bytes, unchanged
        except PtyClosed:                                                    # it ended a moment ago
            return                                                           # nothing was written

    def resize(self, page: int, cols: int, rows: int) -> None:
        """A page's size: taken from the owner (any page while none owns), told to the shell shown."""
        self._slot.resize(page, cols, rows)                                  # SIGWINCH when taken

    def report(self, page: int, kind: str, value: bool) -> None:
        """A page's report: `input` (a key or a press in the tab's widget) makes it the owner; others change
        nothing."""
        self._slot.report(page, kind)                                        # the owner, when it is the person's act

    def acknowledge(self, page: int, n: int) -> None:
        """A page's widget wrote the tail of the reset numbered `n`: its bytes may reach the shell now."""
        self._slot.acknowledge(page, n)                                      # kept for `may_type`

    def resync(self, page: int) -> None:
        """A page whose socket fell behind has drained: the reset, the tail and its end again, never a close."""
        self._slot.resync(page)                                              # the reset and the tail

    async def open(self) -> None:
        """A page's «Shell»: a shell for the selected session when none runs, in the folder Files shows now. Never
        raises: with no page open, at the bound, with its folder gone or a program that cannot start, the words go
        to that session's note; with nothing selected, nothing happens. A start clears the session's note."""
        await self._open(None)                                               # the person's login shell

    async def open_line(self, argv: tuple[str, ...]) -> None:
        """As `open`, but the pty runs the line `argv` (its program first) in place of the person's login shell, in
        the same folder and environment (the account row's login); a shell already running for the session is kept,
        nothing starts, and its note says to run the line there. Never raises."""
        await self._open(tuple(argv))                                        # the line, as given

    async def _open(self, argv: tuple[str, ...] | None) -> None:
        """`open` (`argv` None) and `open_line`: started, refused in the session's words, or, for a line over a running
        shell, said; pushed either way."""
        row = self._selected_row()                                           # as the person sees it
        if row is None:                                                      # nothing selected, or not drawn
            return                                                           # no tab is drawn for none
        async with self._lock:                                               # two clicks start one shell
            if row.key not in self._shells:                                  # none yet
                try:
                    await self._start(row, argv)                             # started
                    self._notes.pop(row.key, None)                           # nothing left to say
                except _Refused as refusal:                                  # said in words
                    self._notes[row.key] = str(refusal)                      # on its session
            elif argv is not None:                                           # a line asked over a running shell
                self._notes[row.key] = ALREADY.format(line=" ".join(argv))   # where to run it
        self._soon()                                                         # pushed either way

    def follow(self, left: str, now: str) -> None:
        """The conversation `left` goes on as `now` (another account's: `usecases/carry`): what runs for it is that
        one's from the next read on, in its row, and no read ends it."""
        for held in self._shells.values():
            if held.conversation == left:
                held.conversation = now

    async def polled(self, row: Row | None) -> None:
        """After every poll of any source (`Sessions.on_read`): a whole read ends the shells of its source whose
        session is gone from the rows the person sees and whose conversation no row holds, and drops their notes; a
        shell whose conversation another row holds follows it to that key. A read with a problem ends nothing of its
        source."""
        rows = self._sessions.shown_rows()                                   # hidden ones left out
        keys = {r.key for r in rows}                                         # the rows' keys
        holder = holders(rows)                                               # conversation → its row now
        gone, moved = [], False                                              # to end; whether a key changed
        for key, shell in list(self._shells.items()):                        # every live shell
            if self._sessions.problem(key) is not None:                      # not a whole read of its source
                continue                                                     # nothing ends
            new = holder.get(shell.conversation) if key not in keys else key  # where it belongs now
            if new is None or (new != key and new in self._shells):          # gone, or its new key has one
                gone.append(self._shells.pop(key))                           # it ends
            elif new != key:                                                 # the same conversation, a new key
                shell.key, self._shells[new], moved = new, self._shells.pop(key), True  # follows it
        dropped = [k for k in self._notes if k not in keys and self._sessions.problem(k) is None]  # a gone key's words
        for key in dropped:                                                  # each
            del self._notes[key]                                             # kept no more
        if gone or moved or dropped:                                         # what the pages show may change
            self._soon()                                                     # after this poll
        await asyncio.gather(*(self._end(shell) for shell in gone))          # hung up together

    def at_work(self, key: str) -> bool:
        """Whether a program runs in the tab's shell of the row `key`: it would end with the row."""
        shell = self._shells.get(key)                                        # None: it has none
        return shell is not None and shell.pty.busy()

    async def end_all(self) -> None:
        """The backend ends: every shell hung up at once."""
        shells, self._shells = list(self._shells.values()), {}               # none from now on
        await asyncio.gather(*(self._end(shell) for shell in shells))        # all at once

    async def _start(self, row: Row, argv: tuple[str, ...] | None = None) -> None:
        """Start the shell of `row` (`Env.shell_line()`, or the line `argv`) in the folder Files shows for it now, or raise
        `_Refused` with the words."""
        if not self._slot.pages.count:                                       # no window: no shell
            raise _Refused(NO_PAGE)                                          # said
        if len(self._shells) >= SHELLS_MAX:                                  # the bound, the tab's alone
            raise _Refused(AT_BOUND)                                         # how to free one
        folder = self._changes.shown_folder(row)                             # read once
        try:
            await self._fs.resolve(folder)                                   # still there
        except OSError:                                                      # gone, or not readable
            raise _Refused(f"shell: the folder {folder} is gone: no shell started") from None
        line = self._env.shell_line() if argv is None else tuple(argv)       # the person's login shell, or the line as given
        program = line[0]                                                    # `$SHELL`, the account's, the last resort; or given
        pty, size = self._new_pty(), self._slot.pages.size                   # unopened; the tab's widget's grid
        shell = _Shell(row.key, conversation_of(row), pty, program, self._clock.monotonic(), Tail(*size))  # not open yet
        pty.on_output(lambda data: self._output(shell, data))                # its bytes
        pty.on_exit(lambda code: self._exited(shell, code))                  # its end
        try:
            await pty.open(line, folder, self._env.pty_environment(), *size)
        except (OSError, ValueError) as error:                               # the program is not there, or refused
            raise _Refused(f"shell: {unstarted(program, folder, error)}") from None  # no other program tried
        self._shells[row.key] = shell                                        # live, following its conversation
        name = program_name(program, self._hub.host)                         # its name alone
        self._log.event("shell_tab.started", session=row.key, name=name)     # no folder, no bytes

    def _output(self, shell: _Shell, data: bytes) -> None:
        """A shell's bytes: into its tail, and to the pages when shown."""
        shell.tail.add(data)                                                 # kept
        self._slot.output(shell, data)                                       # the pages draw it when shown

    def _exited(self, shell: _Shell, code: int | None) -> None:
        """A shell ended by itself: forgotten, logged, and said in its session's note, whenever it ended. A shell
        this module ended is logged by `_end`."""
        if self._shells.get(shell.key) is not shell:                         # ended here, or replaced
            return                                                           # nothing more to say
        del self._shells[shell.key]                                          # not live
        self._log.event("shell_tab.ended", session=shell.key, code=code)     # the key, the code
        name = program_name(shell.program, self._hub.host)                   # its name alone
        self._notes[shell.key] = f"shell: {name} ended (exit code {code})"   # said
        self._soon()                                                         # the pages follow

    async def _end(self, shell: _Shell) -> None:
        """Hang a shell up (then TERM, then KILL, as `Pty.close` does) and log its end."""
        code = await shell.pty.close()                                       # its job gets the hang-up
        self._log.event("shell_tab.ended", session=shell.key, code=code)     # the key, the code

    def _seen(self, state: object) -> None:
        """Every push: when the selection moved, the pages are shown what follows, on the clock and never inside
        this push. A tab switch changes nothing here."""
        if self._hub.view.selected != self._selected:                        # moved
            self._selected = self._hub.view.selected                         # once
            self._soon()                                                     # after this push

    def _soon(self) -> None:
        """Show the pages what they should see, on the clock's next turn."""
        self._clock.call_later(0, self._reshow)                              # outside any push

    def _reshow(self) -> None:
        """The selected session's shell shown, on every tab (a change is the place's numbered reset, the size, then
        each page's tail); the part pushed either way."""
        key = self._hub.view.selected                                        # as it is now
        shell = self._shells.get(key) if key else None                       # its shell, if one runs
        self._slot.show(shell)                                               # unchanged: nothing sent
        self._hub.put(PART, shell_state(shell is not None, key, self._notes.get(key) if key else None))

    def _selected_row(self) -> Row | None:
        """The selected row as the person sees it, or None."""
        key = self._hub.view.selected                                        # the shared view's selection
        return next((r for r in self._sessions.shown_rows() if r.key == key), None) if key else None  # by key

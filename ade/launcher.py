"""The composition root: the one place that builds every object, and the one module that names the optional
layer's package (`LAYER_PACKAGE`, given to `usecases.layer_seam` at start, never imported here).

`build` wires the use cases over a set of adapters, real or fake (an optional layer is not built there: `start`
gives the seam its package once the settings are loaded); `run` binds 127.0.0.1 on the port its adapters
ask for (`model.settings.APP_PORT` for the real app, so that its address, and a browser's permission kept for it, stay
the same from one start to the next), on a free one when that port is taken (said once in the log), writes the
control file (a folder that cannot be written leaves the backend without outside control, said, never ended), opens
the window on a one-time code, says so in one line on standard output (`window_line`: the port, never the secret
nor the code) and serves until Ctrl+C, SIGTERM or a hang-up (closing the last page never ends the backend).
When the backend ends it closes its ptys, removes its control file even when that fails, and stops no session.

For a backend that starts with the desktop: before it binds, `run` claims the runtime folder (one backend per
person: a second start says so and ends with `ANOTHER_RUNS`); it logs the config folder it reads and whether `claude`
is on its PATH; with `Adapters.window` False it opens no window and writes `no_window_line` instead, and a backend
with no window whose control file could not be written ends at once (nothing could reach it), with exit code 1.
"""
from __future__ import annotations

import asyncio                                                               # the event loop
import os                                                                    # the PATH's folders, at the start
import re                                                                    # an address in a browser's error
import signal                                                                # Ctrl+C and SIGTERM end the backend
import sys                                                                   # the line on standard output
from dataclasses import dataclass, field                                     # the two bundles; a default reader
from typing import Callable, TextIO                                          # the pty's maker; where the line goes

from aiohttp import web                                                      # the server

from ade.adapters.attach_clients import AttachClients                        # who else attaches
from ade.adapters.browser import Browser, BrowserError                       # every adapter, built here; no window
from ade.adapters.claude_cli import EXECUTABLE, ClaudeCli                    # `claude`, looked for at the start
from ade.adapters.clock import Clock
from ade.adapters.control_file import Claim, ControlFile, claim              # the claim: one backend per person
from ade.adapters.default_app import DefaultApp                             # a file opened by the desktop
from ade.adapters.diff_seen_store import DiffSeenStore                      # `diff_seen.json`
from ade.adapters.env import Env
from ade.adapters.file_manager import FileManager                           # a path shown in its folder
from ade.adapters.folder_dialog import FolderDialog
from ade.adapters.font_lister import FontLister
from ade.adapters.fork_source import ForkSource                              # a fork's job file
from ade.adapters.fs_reader import FsReader
from ade.adapters.fs_watch import FsWatch
from ade.adapters.git_reader import GitReader
from ade.adapters.highlighter import Highlighter
from ade.adapters import hosted                                              # the host's halves, chosen in one place
from ade.adapters.log import Log
from ade.adapters.parent_link import ParentLink                              # the shell's mode
from ade.adapters.peer import PeerReader                                     # who owns a connection's client end
from ade.adapters.process_end import ProcessEnd                              # a hang-up, for a bring
from ade.adapters.pty_bridge import Pty
from ade.adapters.ready_store import ReadyStore                              # `ready.json`
from ade.adapters.record_store import RecordStore                            # `record.json`
from ade.adapters.seen_store import SeenStore
from ade.adapters.settings_store import SettingsStore
from ade.adapters.terminal_profiles import TerminalProfiles
from ade.adapters.transcript_reader import TranscriptReader
from ade.api.access import Access, new_access, new_code                      # the page's way in
from ade.api.server import (LAYER_FILES, add_account_check, add_shell_socket, add_shell_tab_socket,  # the routes;
                            build_app)                                       # their checks
from ade.api.socket_log import add_socket_log                                # each page socket's close, said
from ade.model.own import Policy, claimed                                    # which rows are own
from ade.model.session import shown_path                                     # the config folder, as `~/…`
from ade.model.settings import APP_PORT                                      # the real app's port
from ade.usecases.account import Account                                     # the account's menu in the top bar
from ade.usecases.changes import Changes                                     # every use case, built here
from ade.usecases.clients import Clients
from ade.usecases.commands import register_all
from ade.usecases.commands.table import Deps, Table
from ade.usecases.diff_seen import DiffSeen                                  # the Diff numbers once seen
from ade.usecases.file_back import FileBack                                  # the file a pick brings back
from ade.usecases.filepane import pane_for                                   # a file left open, back in its pane
from ade.usecases.folders import FolderPicker                                # the folder dialog's use case
from ade.usecases import layer_seam                                         # an optional layer, through its one seam
from ade.usecases.lifecycle import Lifecycle
from ade.usecases.notify import Notices
from ade.usecases import own                                                 # the start «as left»
from ade.usecases.readiness import Readiness                                 # Claude Code absent, old, signed out
from ade.usecases.ready_mark import ReadyMarks                               # «ready»: finished, not looked at yet
from ade.usecases.record import Recorder                                     # the app's own record
from ade.usecases.search import Search                                       # the filter's rows, put again
from ade.usecases.seen import Seen
from ade.usecases.sessions import Sessions
from ade.usecases.settings import SettingsService
from ade.usecases.shell import Shells                                        # the person's own shells
from ade.usecases.shell_tab import TabShells                                 # the Shell tab's shells
from ade.usecases.terminal import Terminal
from ade.usecases.transcripts import Transcripts
from ade.usecases.tree import Tree
from ade.usecases.view import ViewHub
from ade.usecases.wake import Wake                                           # a bring here
from ade.usecases.worktree import Worktrees                                  # the worktree switch

HOST = "127.0.0.1"                                                           # loopback only; one backend per user
SHUTDOWN_S = 3.0                                                             # handlers still running at the end
ADDRESS = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s'\"]+")                 # any address in a message: never printed
LAYER_PACKAGE = "ade_layer"                                                  # an optional layer's package: absent, no layer
ANOTHER_RUNS = 3                                                             # `run`'s code: another backend holds the folder
ANOTHER = ("another haides backend already runs for this account (it holds the runtime folder): this one starts "
           "nothing.")                                                       # said by the start that found it held


@dataclass
class Adapters:
    """Every outside-world object the app uses: the real ones, or fakes with the same names (`tests/fakes/`)."""
    clock: Clock
    env: Env
    log: Log
    browser: Browser
    file_manager: FileManager                                                # a link shown in its folder
    cli: ClaudeCli
    new_pty: Callable[[], Pty]                                               # one unopened pty per attach or launch
    store: SettingsStore
    transcripts: TranscriptReader
    git: GitReader
    fs: FsReader
    watch: FsWatch
    highlighter: Highlighter
    fonts: FontLister
    profiles: TerminalProfiles
    control: ControlFile
    clients: AttachClients | None = None                                     # who else attaches; None: no detection
    seen: SeenStore | None = None                                            # `seen.json`; None: marks kept in memory only
    record: RecordStore | None = None                                        # `record.json`; None: kept in memory only
    dialog: FolderDialog | None = None                                       # the system's folder dialog; None: none
    port: int = 0                                                            # the loopback port `run` asks for; 0: any
                                                                             # free one (the fakes); `APP_PORT`
    window: bool = True                                                      # `run` opens the window; False: none until
                                                                             # `ade` asks (`--no-window`)
    process_end: ProcessEnd | None = None                                    # the hang-up of a bring; None: no bring here
    claim: Policy = claimed                                                  # the record's claim policy: the real
                                                                             # rule; the fakes give `all_but`
    parent: ParentLink | None = None                                         # the shell's mode's parent; None: none
    peer: PeerReader = field(default_factory=hosted.peer)                    # the account check's reader: the host's
                                                                             # always, never None (no switch)
    diff_seen: DiffSeenStore | None = None                                   # `diff_seen.json`; None: in memory only
    default_app: DefaultApp | None = None                                    # a file's default program; None: none
    forks: ForkSource | None = None                                          # the forks' job files; None: no fork
                                                                             # joins (`Recorder.use_forks`)
    ready: ReadyStore | None = None                                          # `ready.json`; None: in memory only


@dataclass
class Backend:
    """Everything `build` made: the adapters, the use cases, the table, the access state and the application."""
    adapters: Adapters
    hub: ViewHub
    settings: SettingsService
    transcripts: Transcripts
    changes: Changes
    tree: Tree
    sessions: Sessions
    terminal: Terminal
    lifecycle: Lifecycle
    table: Table
    access: Access
    app: web.Application
    clients: Clients | None = None                                           # the pane's other attach clients
    seen: Seen | None = None                                                 # «needs you» is what was not seen
    shells: Shells | None = None                                             # the person's own shells
    tab_shells: TabShells | None = None                                      # the Shell tab's shells
    readiness: Readiness | None = None                                       # the first-run words
    diff_seen: DiffSeen | None = None                                        # the Diff numbers once seen
    ready: ReadyMarks | None = None                                          # «ready»: finished, not looked at yet

    def open_window(self) -> None:
        """Mint a one-time code and open a window on it: the secret is never on a command line."""
        code = new_code(self.access, self.adapters.clock.monotonic())        # works once, for a few seconds
        self.adapters.browser.open_window(f"http://{HOST}:{self.access.port}/{code}")  # traded for the secret


def real_adapters() -> Adapters:
    """The real adapters, over the process's own environment."""
    return adapters_over(hosted.env())                                       # the only reader of the environment


def adapters_over(env: Env) -> Adapters:
    """The real adapters over `env`: the process's own, or the shell's mode's merged with its login shell's."""
    log = Log(env)                                                           # one log for every adapter that says things
    return Adapters(clock=Clock(), env=env, log=log, browser=hosted.browser(), cli=ClaudeCli(env), new_pty=Pty,
                    file_manager=hosted.file_manager(str(env.home())),     # `~/…` read from the home, as given
                    store=SettingsStore(env), transcripts=TranscriptReader(env), git=GitReader(), fs=FsReader(),
                    watch=FsWatch(), highlighter=Highlighter(), fonts=FontLister(), profiles=TerminalProfiles(),
                    control=ControlFile(env), clients=AttachClients(log),
                    seen=SeenStore(env), dialog=FolderDialog(log),           # one of each; the dialog checked at start
                    record=RecordStore(env), diff_seen=DiffSeenStore(env),   # the app's own record; the Diff seen
                    port=APP_PORT, process_end=ProcessEnd(log),              # one address; a bring's hang-up
                    default_app=hosted.default_app(), forks=ForkSource(env),  # a Files row's file; forks
                    ready=ReadyStore(env))                                   # «ready», kept across a start


def build(adapters: Adapters | None = None) -> Backend:
    """Build every use case over `adapters` (the real ones with None), the command table with its five families,
    the access state and the application. Nothing is read, started or served here."""
    a = real_adapters() if adapters is None else adapters                    # real, unless a test gives fakes
    hub = ViewHub(a.clock, a.store, a.log)                                   # the one view state
    settings = SettingsService(a.store, a.fonts, a.profiles, hub, a.log)     # settings and palettes
    transcripts = Transcripts(a.transcripts, hub, a.log, a.clock)            # what the transcripts say; a mark's now
    changes = Changes(a.git, a.fs, a.watch, transcripts, a.clock, hub, a.log, a.highlighter)  # diff, counts, pieces
    tree = Tree(a.fs, a.highlighter, changes, hub, a.log)                    # files
    changes.feed_to(tree.on_events)                                          # the tree hears the diff's watcher
    worktrees = Worktrees(a.git, a.fs, hub, str(a.env.home()), a.log)        # the worktree switch: `~/…` pushed
    tree.use_worktrees(worktrees.head)                                       # its list and note, with Files
    worktrees.use_worked(transcripts.worked, (str(a.env.config_dir() / "projects"),))  # and the checkouts worked in
    terminal = Terminal(a.cli, a.new_pty, a.env, a.clock, hub, settings, a.log,  # the pane; a page's return:
                        on_visible=lambda shown: (sessions.set_visible(shown), clients.visible(shown),  # the poll, the
                                                  diff_seen.visible(shown)),  # size told again; the Diff seen
                        on_input=lambda in_terminal: clients.returned(in_terminal))
    seen = Seen(a.seen, transcripts, terminal, hub, a.clock, a.log)          # when a question was looked at
    sessions = Sessions(a.cli, a.clock, a.env, hub, a.log, transcripts, changes, a.fs, layer=None, seen=seen,
                        followers=({"worktrees": worktrees, "files": tree},  # two groups side by side; the second's
                                   {"artifacts": transcripts, "diff": changes, "file": FileBack(hub, changes)}),  # file last
                        notices=Notices(hub, a.clock), record=_recorder(a))  # the events; the record, forks attached
    clients = Clients(a.clients, terminal, hub, a.clock)                     # the other attach clients
    diff_seen, ready = _row_marks(a, hub, sessions, terminal)                # the Diff numbers seen; «ready»
    sessions.on_selected(terminal.selected_row)                              # the pane follows its row's process
    lifecycle = Lifecycle(a.cli, a.clock, hub, a.log, sessions, terminal, settings, a.fs)  # start, stop, restart, delete
    table, access = Table(hub, settings, a.clock, a.log), new_access()       # the commands; who may ask
    shells = Shells(a.new_pty, a.env, a.clock, hub, sessions, changes, a.fs, a.log)  # the shell's drawer
    sessions.on_selected(shells.polled)                                      # a whole read ends a hidden row's shell
    sessions.on_selected(worktrees.polled)                                   # the checkouts worked in, read again
    backend = Backend(a, hub, settings, transcripts, changes, tree, sessions, terminal, lifecycle, table, access,
                      build_app(access, table, hub, terminal, a.clock, sessions=sessions), clients, seen, shells)
    add_shell_socket(backend.app, access, shells)                            # its socket, under the secret
    backend.tab_shells = tab_shells = TabShells(a.new_pty, a.env, a.clock, hub, sessions, changes, a.fs, a.log)
    sessions.on_selected(tab_shells.polled)                                  # a whole read ends a hidden row's
    add_shell_tab_socket(backend.app, access, tab_shells)                    # the Shell tab's socket
    _guarded(backend.app, a)                                                 # accounts checked, closes said
    backend.readiness = _readiness(a, hub, sessions, terminal)               # first-run words, wired
    backend.diff_seen = diff_seen                                            # loaded at start, flushed at the end
    backend.ready = ready                                                    # «ready»: loaded and flushed as well
    picker = None if a.dialog is None else FolderPicker(a.dialog, a.fs, a.env)  # the folder dialog, where there is one
    wake = None if a.process_end is None else Wake(sessions, lifecycle, terminal, hub, a.process_end, a.clock)  # a bring
    register_all(table, Deps(hub, sessions, lifecycle, terminal, transcripts, changes, tree, settings, a.cli,
                             a.browser, a.file_manager, a.clock, a.log, open_window=backend.open_window, dialog=picker,
                             wake=wake, worktrees=worktrees, shells=shells, tab_shells=tab_shells,
                             account=Account(a.cli, terminal, sessions, a.env, hub), default_app=a.default_app))  # the opener
    return backend                                                           # ready for `run`


def _readiness(a: Adapters, hub: ViewHub, sessions: Sessions, terminal: Terminal) -> Readiness:
    """The first-run words: a verdict in the bar and in the card of nothing selected, a check asked after a failed read
    and at once when the login's own pane ends."""
    readiness = Readiness(a.cli, a.env, a.clock, hub, sessions, terminal, a.log)  # what a first run says
    sessions.use_pushed_problem(readiness.pushed_problem)                    # a verdict in the bar
    terminal.use_cards(readiness.card)                                       # and in the card of nothing selected
    sessions.on_selected(readiness.polled)                                   # a failed read asks a check
    terminal.on_view_ended(readiness.view_ended)                             # the login's end asks one at once
    return readiness                                                         # kept on the backend


def _recorder(a: Adapters) -> Recorder:
    """The app's own record over `a` (its constructor frozen), with the forks' source attached (`Recorder.use_forks`;
    None: no fork joins)."""
    record = Recorder(a.record, a.transcripts, a.env, a.clock, a.log, a.claim)  # the record, its claim policy
    record.use_forks(a.forks)                                                # an own session's forks, or none
    return record                                                            # for `Sessions`


def _row_marks(a: Adapters, hub: ViewHub, sessions: Sessions, terminal: Terminal) -> tuple[DiffSeen, ReadyMarks]:
    """The two marks every push of the rows carries: the Diff numbers once seen (`usecases/diff_seen`) and «ready»
    (`_ready`), both returned: loaded at start, flushed at the end."""
    diff_seen = DiffSeen(a.diff_seen, hub, a.clock, a.log)                   # the Diff numbers once seen
    sessions.use_diff_seen(diff_seen)                                        # on every push of the rows
    return diff_seen, _ready(a, hub, sessions, terminal)                     # «ready» on every push, cleared by a look


def _ready(a: Adapters, hub: ViewHub, sessions: Sessions, terminal: Terminal) -> ReadyMarks:
    """The «ready» marks (`usecases/ready_mark`), kept in `a.ready`: handed every read of the list and stamped on
    every push of the rows (`Sessions.use_ready`); asked for the look each time `Terminal.on_look` tells, and when a
    mark went the rows are stamped and pushed again (`Sessions.order_again`) and the filter's put again
    (`Search.refresh`), at once: never waiting for the next poll (the pin's own pair, `usecases/pinning`)."""
    ready = ReadyMarks(hub, terminal)                                        # the marks
    ready.use_store(a.ready, a.log)                                          # kept in `ready.json`
    search = Search(hub, sessions, a.clock)                                  # the filter's results

    def looked() -> None:
        """What a look reads may have changed: the row looked at loses its mark, pushed at once."""
        if ready.look():                                                     # a mark went
            sessions.order_again()                                           # the rows stamped and pushed again
            search.refresh()                                                 # the filter's list follows

    sessions.use_ready(ready)                                                # read at every poll, stamped at every push
    terminal.on_look(looked)                                                 # told after a report or a push of the pane
    return ready                                                             # for the backend


def _guarded(app: web.Application, a: Adapters) -> None:
    """What the app keeps beside its routes, stored after `build_app` (whose frozen signature stays): each
    connection's account checked first (`add_account_check`), each page socket's close said (`add_socket_log`)."""
    add_account_check(app, a.peer, a.log)                                    # each connection's account, first
    add_socket_log(app, a.log)                                               # each page socket's close, said


async def start(backend: Backend) -> None:
    """Start what runs behind the routes: the folder dialog checked once (bounded), the settings, an
    optional layer through its seam (once, said once in the log), the view as «Open on» says (never the keys switch;
    with nothing selected, the start card, nothing attached until the person picks), the
    marks of «seen», of the Diff sums seen and of «ready» kept by the last run, one read of the list, the selection left attached by the attach
    rule (never a restart: a session not running is only noted, and no pty opens before a page does), then the poll on
    the clock."""
    if backend.adapters.dialog is not None:                                  # the system's folder dialog
        backend.settings.folder_dialog = await backend.adapters.dialog.available()  # checked once, bounded
    backend.settings.load()                                                  # the settings and the key map, pushed
    await backend.settings.load_terminal_font()                              # the terminal's own font
    layer_seam.install(backend, LAYER_PACKAGE, backend.app[LAYER_FILES])     # an optional layer, or none
    backend.hub.restore(start=backend.settings.get().start)                  # the start card, as left, or alone
    if backend.seen is not None:                                             # built by `build`
        await backend.seen.load()                                            # the marks the last run kept
    if backend.diff_seen is not None:                                        # built by `build`
        await backend.diff_seen.load()                                       # the Diff sums the last run saw
    if backend.ready is not None:                                            # built by `build`
        await backend.ready.load()                                           # the «ready» marks the last run kept
    await backend.sessions.load_record()                                     # what was open when it stopped
    await backend.sessions.poll_once()                                       # the rows; a selection not listed is said
    if backend.hub.view.file is not None:                                    # a file left open (its Diff tab now read)
        backend.hub.put("panels.file", pane_for(backend.hub, backend.hub.view.file))  # its pane, in its mode
    key = backend.hub.view.selected                                          # the row left selected, if any
    left, key = own.as_left(backend.sessions, backend.hub), backend.hub.view.selected  # own, or let go
    if left is not None or key is None:                                      # listed, or nothing selected
        await backend.terminal.attach(left, explicit=False)                  # the attach rule, «as left»; or the words
    # otherwise the poll told the pane why (`Terminal.selected_row`): the list unread, or the row gone,
    # and a later poll that lists it runs the attach rule for it
    backend.readiness.start()                                                # Claude Code checked, in a task
    backend.sessions.start()                                                 # then on the clock


async def stop(backend: Backend) -> None:
    """Stop what runs behind the routes: the poll (then the Diff sums seen and the «ready» marks not kept yet are
    written), the Diff tab's watcher (its helper process ends with it, or it lives until the process ends), the pty
    (its session keeps running) and a folder dialog still open."""
    backend.readiness.stop()                                                 # a check under way ends
    backend.sessions.stop()                                                  # no more polls, no re-root under way
    if backend.diff_seen is not None:                                        # built by `build`
        await backend.diff_seen.flush()                                      # the Diff sums seen and not written yet
    if backend.ready is not None:                                            # built by `build`
        await backend.ready.flush()                                          # the «ready» marks not written yet
    await backend.changes.follow(None)                                       # the watcher, or the slow poll, stopped
    await backend.terminal.detach()                                          # the attach client gets its hangup
    if backend.shells is not None:                                           # built by `build`
        await backend.shells.end_all()                                       # every shell hung up at once
    if backend.tab_shells is not None:                                       # built by `build`
        await backend.tab_shells.end_all()                                   # the Shell tab's too
    if backend.adapters.dialog is not None:                                  # a folder dialog still open
        await backend.adapters.dialog.close()                                # ended, reaped


def window_line(port: int, reason: str | None = None, control_off: str | None = None) -> str:
    """The line `python -m ade` writes once its window was asked for: that ade runs, on which port of the loopback
    address, whether its window was opened (`reason` says why not), whether outside callers can reach it
    (`control_off` says why not), how it ends. No address: one without the secret opens nothing, and one with it
    must never be printed."""
    where = f"haides runs on {HOST}, port {port}"                            # the loopback and its port
    if reason is not None:                                                   # the browser refused
        return f"{where}, but its window could not be opened: {reason}. It ends now; the sessions keep running."
    off = f"; outside control is off: {control_off}" if control_off else ""  # `ade <command>` finds nothing
    return f"{where}; its window was opened{off}. Ctrl+C here ends haides; the sessions keep running."  # the usual case


def no_window_line(port: int, control_off: str | None = None) -> str:
    """The line of a backend served without a window: that ade runs, on which port of the loopback
    address, that `ade` opens its window and `ade --stop` ends it; with `control_off`, why outside callers cannot
    reach it, and that it therefore ends now. No address."""
    where = f"haides runs on {HOST}, port {port}, without a window"         # the loopback and its port
    if control_off is not None:                                              # nothing could ever reach it
        return (f"{where}, but outside control is off: {control_off}. Nothing could reach it: it ends now; the "
                "sessions keep running.")                                    # then it ends
    return f"{where}; `haides` opens its window, `haides --stop` ends it; the sessions keep running."  # the usual case


def open_window_and_say(backend: Backend, out: TextIO | None = None, control_off: str | None = None) -> None:
    """Open the window on a one-time code, then write `window_line` on standard output (`out`), with why outside
    control is off when it is. A window that could not be opened is said with the reason, cut of the secret, the
    token and every one-time code, and its `BrowserError` still ends the start, as before."""
    try:
        backend.open_window()                                                # `/<one-time code>` in the browser
    except BrowserError as error:                                            # no window
        reason = ADDRESS.sub("the address", str(error))                      # what the adapter said, no address in it
        for value in (backend.access.secret, backend.access.token, *backend.access.codes):  # never printed
            reason = reason.replace(value, "…")                              # cut out, the rest kept
        print(window_line(backend.access.port, reason), file=out or sys.stdout, flush=True)  # said, then
        raise                                                                # the backend's fate is today's
    print(window_line(backend.access.port, control_off=control_off), file=out or sys.stdout, flush=True)  # after ADDRESS


def _control_on(backend: Backend) -> str | None:
    """Write the control file, by which `ade <command>` finds this backend: None when written, else why outside
    control is off (a runtime folder that cannot be written never ends the backend). Never the token in it."""
    try:
        backend.adapters.control.write(f"http://{HOST}:{backend.access.port}", backend.access.token)  # `ade` finds it
    except OSError as error:                                                 # the folder cannot be made or written
        where = f": {error.filename}" if error.filename else ""              # the path the system named
        return f"the control file could not be written ({error.strerror or type(error).__name__}{where})"
    except ValueError as error:                                              # a value that would not read back
        return f"the control file could not be written ({error})"            # its words name no value
    return None                                                              # written


async def serve(backend: Backend) -> int:                                    # public: the shell's mode awaits it
    """Claim the runtime folder (one backend per person), serve, then let the claim go: `ANOTHER_RUNS` at once when
    another backend holds it (said on standard output and in the log), else `_serve_claimed`'s code. A folder that
    cannot be claimed (it cannot be written) is said in the log and the start goes on, as for the control file."""
    log = backend.adapters.log                                               # where the start is said
    try:
        held: Claim | None = claim(backend.adapters.env)                     # `<runtime>/ade.lock`
    except OSError as error:                                                 # a folder that cannot be made or written
        log.event("server.unclaimed", error=str(error))                      # said once; served all the same
        return await _serve_claimed(backend)                                 # with no claim
    if held is None:                                                         # another backend holds it
        log.event("server.another_runs")                                     # said in the log
        print(ANOTHER, flush=True)                                           # and to whoever started this one
        return ANOTHER_RUNS                                                  # nothing bound, nothing started
    try:
        return await _serve_claimed(backend)                                 # its whole life
    finally:
        held.release()                                                       # the next backend may start


async def _serve_claimed(backend: Backend) -> int:
    """Say the start, bind, start, write the control file, open the window (or say there is none), wait for a
    signal, stop, then release the port; the control file is removed even when the window or the stop raises. The
    exit code: 0, or 1 for a backend with no window whose control file could not be written (it ends at once)."""
    _say_start(backend.adapters)                                             # the config folder, `claude` found
    stop_now, loop = asyncio.Event(), asyncio.get_running_loop()             # set by a signal
    for sig in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):               # Ctrl+C, a kill, a closed terminal
        loop.add_signal_handler(sig, stop_now.set)                           # each ends the backend cleanly
    if backend.adapters.parent is not None: await backend.adapters.parent.listen(stop_now.set, backend.open_window)  # its input's end; `address`
    runner = web.AppRunner(backend.app, access_log=None, shutdown_timeout=SHUTDOWN_S)  # no access log: the secret
    await runner.setup()                                                     # the application's start
    backend.access.port = await _bind(runner, backend.adapters)              # from here the Host check can pass
    await start(backend)                                                     # the first state, before any page
    off, code = _control_on(backend), 0                                      # None: outside callers can reach it
    try:
        if not stop_now.is_set():                                            # not told to end meanwhile
            code = _shown(backend, off)                                      # the window, or the line without one
        if code == 0:                                                        # reachable
            await stop_now.wait()                                            # until told to end
        await stop(backend)                                                  # no session is stopped
    finally:
        if off is None:                                                      # this backend wrote one
            backend.adapters.control.remove()                                # no stale file once it has ended
    await runner.cleanup()                                                   # the port is released
    return code                                                              # `run`'s


def _shown(backend: Backend, off: str | None) -> int:
    """Open the window and say so (`open_window_and_say`), or, with `Adapters.window` False, write `no_window_line`:
    0, or 1 when there is no window and no control file (said in the log too: nothing could reach it)."""
    if backend.adapters.window:                                              # `ade` alone, the fake app
        open_window_and_say(backend, control_off=off)                        # `/<one-time code>`; then one line
        return 0                                                             # served
    print(no_window_line(backend.access.port, off), flush=True)              # no window until `ade` asks
    if off is None:                                                          # reachable by `ade` and `ade --stop`
        return 0                                                             # served
    backend.adapters.log.event("server.unreachable", reason=off)             # why it ends
    return 1                                                                 # not a clean end


def _say_start(adapters: Adapters) -> None:
    """One log event at the start: the config folder this backend reads, as `~/…` under the
    home, and whether `claude` was found on its PATH; never the PATH, never a value of a conversation."""
    env = adapters.env                                                       # the only reader of the environment
    home = str(env.home())                                                   # as given, and as found on disk
    folder = shown_path(str(env.config_dir()), [home, os.path.realpath(home)])  # `~/…`, or whole outside the home
    path = env.pty_environment().get("PATH", "")                             # what every `claude` it runs gets
    found = any(os.path.isfile(os.path.join(f, EXECUTABLE)) and os.access(os.path.join(f, EXECUTABLE), os.X_OK)
                for f in path.split(os.pathsep) if os.path.isabs(f))        # as a shell would look, absolute only
    adapters.log.event("start.environment", path=folder, state="claude found" if found else "claude not found")


async def _bind(runner: web.AppRunner, adapters: Adapters) -> int:
    """Bind the loopback on `adapters.port`, or on a free port when it is 0 or taken (a second app,
    another program): the move is said once in the log, with the port asked for and the system's words. The port
    actually bound is returned (the control file and the line on standard output carry it)."""
    site = web.TCPSite(runner, HOST, adapters.port)                          # the port asked for
    try:
        await site.start()                                                   # bound and listening
    except OSError as error:                                                 # taken, or refused
        if not adapters.port:                                                # any free port failed: nothing to fall to
            raise                                                            # the start fails as before
        await site.stop()                                                    # the site that never bound, unregistered
        adapters.log.event("server.port_taken", port=adapters.port, error=str(error))  # said once
        await web.TCPSite(runner, HOST, 0).start()                           # a free port on the loopback
    return runner.addresses[0][1]                                            # the port actually bound


def run(backend: Backend) -> int:
    """Serve `backend` until Ctrl+C, SIGTERM or a hang-up; the exit code: 0 a clean end, `ANOTHER_RUNS` when another
    backend of this person holds the runtime folder, 1 when a backend with no window could not be reached."""
    return asyncio.run(serve(backend))                                       # one event loop for everything

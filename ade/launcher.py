"""The composition root: the one place that builds every object, and the one module that names the optional
layer's package (`LAYER_PACKAGE`, given to `usecases.layer_seam` at start, never imported here).

`build` wires the use cases over a set of adapters, real or fake: a new object is built there, in the order in which
the ones it needs are made, and kept on `Backend`. (An optional layer is not built there: `start` gives the seam its
package once the settings are loaded.) What starts, serves and stops them is `ade/serving.py`; `run`, `serve`, `start`
and `stop` are asked here, by the entry points and the tests, and its other names stay importable from here.
"""
from __future__ import annotations

import asyncio                                                               # the event loop
from dataclasses import dataclass, field                                     # the two bundles; a default reader
from typing import Callable                                                  # the pty's maker

from aiohttp import web                                                      # the server

from ade import serving
from ade.adapters.parents import Parents                                     # who started a program
from ade.adapters.attach_clients import AttachClients                        # who else attaches
from ade.adapters.browser import Browser                                     # every adapter, built here
from ade.adapters.carry_file import CarryFile                                # a move that an app's end cut short
from ade.adapters.clock import Clock
from ade.adapters.control_file import ControlFile
from ade.adapters.default_app import DefaultApp                              # a file opened by the desktop
from ade.adapters.diff_seen_store import DiffSeenStore                       # `diff_seen.json`
from ade.adapters.env import Env
from ade.adapters.file_manager import FileManager                            # a path shown in its folder
from ade.adapters.folder_dialog import FolderDialog
from ade.adapters.font_lister import FontLister
from ade.adapters.fs_reader import FsReader
from ade.adapters.fs_watch import FsWatch
from ade.adapters.git_place import GitPlaces                                 # which repository a folder is in
from ade.adapters.git_reader import GitReader
from ade.adapters.first_offer_file import FirstOfferFile                     # `first_offer.json`
from ade.adapters.lines_file import LinesFile                                # what is still to be seen
from ade.adapters.lead_file import LeadFile                                  # that one session led the others
from ade.adapters.own_command import finds, own_command                      # the whole path of `haides`
from ade.adapters.groups_file import GroupsFile                              # `groups.json`
from ade.adapters.highlighter import Highlighter
from ade.adapters import hosted                                              # the host's halves, chosen in one place
from ade.adapters.claude.cli import ClaudeCli                                # `claude`, behind its port
from ade.adapters.claude.fork_source import ForkSource                       # a fork's job file
from ade.adapters.claude.transcript_reader import TranscriptReader           # what its conversations say
from ade.adapters.log import Log
from ade.adapters.parent_link import ParentLink                              # the shell's mode
from ade.adapters.peer import PeerReader                                     # who owns a connection's client end
from ade.adapters.process_end import ProcessEnd                              # a hang-up, for a bring
from ade.adapters.pty_bridge import Pty
from ade.adapters.ready_store import ReadyStore                              # `ready.json`
from ade.adapters.record_store import RecordStore                            # `record.json`
from ade.adapters.seen_store import SeenStore
from ade.adapters.settings_store import SettingsStore
from ade.adapters.source_port import AccountMaker, SessionSource             # a coding CLI, as the app sees it
from ade.adapters.sources import ClaudeAccounts, sources as built            # the coding CLIs the app runs over
from ade.adapters.sources_store import SourcesStore                          # `sources.json`
from ade.adapters.starts_store import StartsStore                            # `starts.json`
from ade.adapters.terminal_profiles import TerminalProfiles
from ade.api.access import Access, new_access, new_code                      # the page's way in
from ade.api.server import (add_account_check, add_own_windows, add_shell_socket, add_shell_tab_socket,  # the routes
                            build_app)
from ade.api.socket_log import add_socket_log                                # each page socket's close, said
from ade.model.own import Policy, all_listed, claimed                        # which rows are own
from ade.model.terminal.program_status import BLOCKED                        # its program asks the person something
from ade.model.path_form import LINUX, WINDOWS                               # whose paths
from ade.model.settings import APP_PORT                                      # the real app's port
from ade.model.source import DEFAULT, full_key                               # the source the app runs on; a key
from ade.model.start_lines import HOST, no_window_line                       # the loopback; the line without a window
from ade.serving import ADDRESS, ANOTHER, ANOTHER_RUNS, SHUTDOWN_S, Steps, open_window_and_say, stop
from ade.usecases.account import Account                                     # the account's menu in the top bar
from ade.usecases.accounts import Accounts                                   # the accounts a person added
from ade.usecases.carry import Around, Carrying                              # a session with another account
from ade.usecases.apart import Apart                                         # sessions in windows of their own
from ade.usecases.apart_start import ApartStart                              # one that does not run, started there
from ade.usecases.called import Called                                       # who waits, told to the window's process
from ade.usecases.changes import Changes                                     # every use case, built here
from ade.usecases.clients import Clients
from ade.usecases.commands import register_all
from ade.usecases.commands.table import Deps, Table
from ade.usecases.diff_seen import DiffSeen                                  # the Diff numbers once seen
from ade.usecases.file_back import FileBack                                  # the file a pick brings back
from ade.usecases.first_offer import FirstOffer                              # the sessions elsewhere, offered once
from ade.usecases.folders import FolderPicker                                # the folder dialog's use case
from ade.usecases.hiding import Hiding                                       # Hide, for a window its person closes
from ade.usecases.held_build import Held, HeldAdapters, ask_before_closing, held_adapters, held_over  # described CLIs
from ade.usecases.last_starts import LastStarts                              # what New session begins with
from ade.usecases.own import begun_outside                                   # a session begun outside the app
from ade.usecases.own_tree import OwnTrees                                   # a session in a worktree of its own
from ade.usecases.closing import Closing                                     # what closing the app would end
from ade.usecases.hands import Hands                                         # the person's last key
from ade.usecases.kept_lines import KeptLines                                # what is still to be seen beside a terminal
from ade.usecases.lead import Lead                                           # the session that leads the others
from ade.usecases.lead_row import LeadRow                                    # its row, while the person is asked
from ade.usecases.order_parts import Parts                                   # what its orders need
from ade.usecases.thrown_away import ThrownAway                              # what an act on a session would lose
from ade.usecases.typing_rule import ENTER_S, Typist                         # the one place that types
from ade.usecases.unsent import Unsent                                       # words typed and not sent
from ade.usecases.unseen import Unseen                                       # a terminal nobody sees
from ade.usecases.lifecycle import Lifecycle
from ade.usecases.model_lists import ModelLists                              # what a start can be given
from ade.usecases.notify import Notices
from ade.usecases.places import PLACES_FILE, Places                          # accounts that were taken out of the app
from ade.usecases.readiness import Readiness, first_run                      # Claude Code absent, old, signed out
from ade.usecases.ready_mark import ReadyMarks                               # «ready»: finished, not looked at yet
from ade.usecases.record import Recorder                                     # the app's own record
from ade.usecases.row_marks import row_marks                                 # both on every push of the rows
from ade.usecases.seen import Seen
from ade.usecases.sessions import Sessions
from ade.usecases.settings import SettingsService
from ade.usecases.shell import Shells                                        # the person's own shells
from ade.usecases.shell_tab import TabShells                                 # the Shell tab's shells
from ade.usecases.sources import Sources                                     # the CLI each session runs on
from ade.usecases.stopped import Stopped                                     # what a person stopped
from ade.usecases.terminal import Terminal
from ade.usecases.transcripts import Transcripts
from ade.usecases.tree import Tree
from ade.usecases.view import ViewHub
from ade.usecases.who_calls import WhoCalls                                  # a session, or the person's own program
from ade.usecases.wake import Wake                                           # a bring here
from ade.usecases.worktree import Worktrees                                  # the worktree switch

LAYER_PACKAGE = "ade_layer"                                                  # an optional layer's package: absent, no layer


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
                                                                             # joins
    ready: ReadyStore | None = None                                          # `ready.json`; None: in memory only
    carry: CarryFile | None = None                                           # `carry.json`; None: no session moves
    lines: LinesFile | None = None                                           # `lines.json`; None: in memory only
    groups: GroupsFile | None = None                                         # `groups.json`; None: in memory only
    lead: LeadFile | None = None                                             # `lead.json`; None: the next start says nothing
    accounts: AccountMaker | None = None                                     # one more account; None: none can be added
    held: HeldAdapters | None = None                                         # the CLIs a file describes; None: none
    added: SourcesStore | None = None                                        # `sources.json`; None: none is kept
    places: SourcesStore | None = None                                       # `places.json`; None: none is kept
    first: FirstOfferFile | None = None                                      # `first_offer.json`; None: never offered
    parents: Parents | None = None                                           # who started a caller; None: only what it says
    starts: StartsStore | None = None                                        # `starts.json`; None: in memory only
    host: str = LINUX                                                        # whose paths and keys these are; the fakes: the
                                                                             # first system's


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
    notices: Notices | None = None                                           # the notifications' events
    ready: ReadyMarks | None = None                                          # «ready»: finished, not looked at yet
    sources: Sources | None = None                                           # the coding CLIs the app runs over
    held: Held | None = None                                                 # the CLIs that a file describes
    accounts: Accounts | None = None                                         # those a person added among them
    places: Places | None = None                                             # those that were taken out again
    models: ModelLists | None = None                                         # the models of each
    last_starts: LastStarts | None = None                                    # what New session begins with
    apart: Apart | None = None                                               # sessions in windows of their own
    closing: Closing | None = None                                           # what closing the app would end
    lead: Lead | None = None                                                 # the session that leads the others
    first_offer: FirstOffer | None = None                                    # the sessions elsewhere, at a first start
    unsent: Unsent | None = None                                             # words typed in a session and not sent
    carrying: Carrying | None = None                                         # a session with another account
    called: Called | None = None                                             # who waits, on the app's icon; None: no window
                                                                             # started this backend

    def open_window(self) -> None:
        """Mint a one-time code and open a window on it: the secret is never on a command line."""
        code = new_code(self.access, self.adapters.clock.monotonic())        # works once, for a few seconds
        self.adapters.browser.open_window(f"http://{HOST}:{self.access.port}/{code}")  # traded for the secret


def real_adapters() -> Adapters:
    """The real adapters, over the process's own environment."""
    return adapters_over(hosted.env())                                       # the only reader of the environment


def adapters_over(env: Env) -> Adapters:
    """The real adapters over `env`: the process's own, or the shell's mode's merged with its login shell's. Those that
    ask something of the system are the host's (`hosted`); the others are the same on every host."""
    log, host = Log(env), hosted.name()                                      # one log for every adapter; the system
    run, installed = hosted.run(), hosted.installed()                        # its own way to start a program, to find one
    cli, git = ClaudeCli(env, run, installed), GitReader(run, hosted.git_program())  # each program so
    return Adapters(clock=Clock(), env=env, log=log, browser=hosted.browser(), cli=cli, new_pty=hosted.new_pty(),
                    file_manager=hosted.file_manager(str(env.home())),       # `~/…` read from the home, as given
                    store=SettingsStore(env), transcripts=TranscriptReader(env), git=git, fs=hosted.fs(),
                    watch=FsWatch(start=hosted.stream(), host=host),         # its helper, its paths
                    highlighter=Highlighter(), fonts=hosted.fonts(), profiles=hosted.profiles(),
                    control=ControlFile(env), clients=hosted.clients(log), parents=hosted.parents(log),
                    seen=SeenStore(env), dialog=hosted.dialog(log),          # one of each; the dialog checked at start
                    record=RecordStore(env), diff_seen=DiffSeenStore(env),   # the app's own record; the Diff seen
                    port=APP_PORT, process_end=hosted.process_end(log),      # one address; a bring's hang-up
                    default_app=hosted.default_app(), forks=ForkSource(env),  # a Files row's file; forks
                    accounts=ClaudeAccounts(env, host, run, installed), added=SourcesStore(env),  # one more; those added
                    places=SourcesStore(env, PLACES_FILE),                   # and those taken out again
                    starts=StartsStore(env),                                 # what New session begins with
                    ready=ReadyStore(env), groups=GroupsFile(env), lead=LeadFile(env), carry=CarryFile(env), host=host,
                    lines=LinesFile(env),                                    # what nobody has seen yet
                    first=FirstOfferFile(env), held=held_adapters(env))      # the first start's offer; other CLIs


def build(adapters: Adapters | None = None) -> Backend:
    """Build every use case over `adapters` (the real ones with None), the command table with its families,
    the access state and the application. Nothing is read, started or served here."""
    a = real_adapters() if adapters is None else adapters                    # real, unless a test gives fakes
    hub = ViewHub(a.clock, a.store, a.log)                                   # the one view state
    hub.use_host(a.host)                                                     # before anything is read or restored
    sources = Sources(built(a.cli, a.env, a.transcripts, a.forks, a.host))   # Claude Code behind its port
    settings = SettingsService(a.store, a.fonts, a.profiles, hub, a.log, sources.default.source.can)  # and palettes
    transcripts = Transcripts(sources, hub, a.log, a.clock)                  # what the conversations say; a mark's now
    changes = Changes(a.git, a.fs, a.watch, transcripts, a.clock, hub, a.log, a.highlighter)  # diff, counts, pieces
    tree = Tree(a.fs, a.highlighter, changes, hub, a.log)                    # files
    changes.feed_to(tree.on_events)                                          # the tree hears the diff's watcher
    worktrees = Worktrees(a.git, a.fs, hub, str(a.env.home()), a.log)        # the worktree switch: `~/…` pushed
    tree.use_worktrees(worktrees.head)                                       # its list and note, with Files
    worktrees.use_worked(transcripts.worked,                                 # and the checkouts worked in, but for
                         lambda: (*sources.own_folders(), *a.env.temp_folders()))  # a CLI's own files, scratch files
    terminal = Terminal(sources, a.new_pty, a.clock, hub, a.log,             # the pane; a page's return:
                        on_visible=lambda shown: (sessions.set_visible(shown or backend.apart.visible),  # the poll,
                        clients.visible(shown), diff_seen.visible(shown), changes.visible(shown or backend.apart.visible)),
                        on_input=lambda in_terminal: clients.returned(in_terminal))
    seen = Seen(a.seen, transcripts, terminal, hub, a.clock, a.log)          # when a question was looked at
    notices = Notices(hub, a.clock)                                          # the notifications' events
    sessions = Sessions(sources, a.clock, a.env, hub, a.log, transcripts, changes, a.fs, layer=None, seen=seen,
                        followers=({"worktrees": worktrees, "files": tree},  # two groups side by side; the second's
                                   {"artifacts": transcripts, "diff": changes, "file": FileBack(hub, changes)}),  # file last
                        notices=notices, recorder=lambda source: _recorder(a, source))  # events; records
    sessions.groups.use_file(a.groups)                                       # the groups made by hand
    clients = Clients(a.clients, terminal, hub, a.clock, sessions.rows, sources.by_line)  # the other attach clients
    diff_seen, ready = row_marks(a.diff_seen, a.ready, hub, sessions, terminal, a.clock, a.log)  # Diff seen; «ready»
    for hears in (terminal.selected_row, worktrees.polled, changes.polled):  # the pane follows its row's process; the
        sessions.on_selected(hears)                                          # checkouts worked in, the files written
    terminal.use_unread(sessions.unread)                                     # a row not listed, told from one not read
    lifecycle = Lifecycle(sources, a.clock, hub, a.log, sessions, terminal, settings, a.fs)  # start, stop, delete…
    table, access = Table(hub, settings, a.clock, a.log), new_access()       # the commands; who may ask
    shells = Shells(a.new_pty, a.env, a.clock, hub, sessions, changes, a.fs, a.log)  # the shell's drawer
    sessions.on_read(shells.polled)                                          # a whole read ends a hidden row's shell
    backend = Backend(a, hub, settings, transcripts, changes, tree, sessions, terminal, lifecycle, table, access,
                      build_app(access, table, hub, terminal, a.clock, who=WhoCalls(sessions, a.parents)), clients, seen, shells,
                      sources=sources)                                       # kept for what looks at them later
    add_shell_socket(backend.app, access, shells)                            # its socket, under the secret
    backend.tab_shells = tab_shells = TabShells(a.new_pty, a.env, a.clock, hub, sessions, changes, a.fs, a.log)
    sessions.on_read(tab_shells.polled)                                      # a whole read ends a hidden row's
    add_shell_tab_socket(backend.app, access, tab_shells)                    # the Shell tab's socket
    _guarded(backend.app, a)                                                 # accounts checked, closes said
    backend.readiness = first_run(sources.default, a.clock, hub, sessions, terminal, a.log)  # first-run words, wired
    _accounts(backend)                                                       # the others; what each can start with
    backend.diff_seen, backend.ready, backend.notices = diff_seen, ready, notices  # loaded at start, flushed at the end
    _windows(backend)                                                        # a session in one of its own
    _commands(backend, worktrees)                                            # every family, entered in the table
    return backend                                                           # ready for `run`


def _recorder(a: Adapters, source: SessionSource) -> Recorder:
    """The app's own record of `source`'s sessions: a file of its own, and which of the sessions it lists are the app's
    own: all of them when it lists nothing that was started elsewhere."""
    store = None if a.record is None else a.record.of(source.source.id)      # `record.json` for the default one
    claim = a.claim if source.source.can.elsewhere else all_listed           # the real rule, or everything
    return Recorder(store, source, a.env, a.clock, a.log, claim)             # read before its first list


def _accounts(b: Backend) -> None:
    """The accounts beside the one the app runs on, of Claude Code and of the CLIs that a file describes: each joins the
    sources at the start, and none before. Then what a session of any of them can start with."""
    a, first = b.adapters, b.readiness                                       # the outside world; the default's check
    b.held = held_over(a.held, a.env, a.clock, a.log, a.new_pty, b.hub, b.settings, b.sources)  # none of them yet
    b.accounts = added = Accounts(b.sources, b.sessions, b.terminal, b.hub, a.clock, a.log, a.added, a.accounts,
                                  a.record, b.held)                          # none until it is loaded
    b.places = Places(b.sources, a.places, a.accounts, a.clock, a.log)       # accounts taken out: a session may run there
    b.lifecycle.one_alive.use_places(b.places.of)                            # asked before a conversation is started
    added.use_first(first)                                                   # asked again after a sign-out
    first.use_others(added.others)                                           # the first screen without Claude Code
    b.closing = ask_before_closing(b.held, b.sessions, b.hub, a.parent)      # which of their sessions end with the app
    b.called = None if a.parent is None else Called(b.hub, a.parent.say_need_you)  # and who waits, for the icon
    b.first_offer = FirstOffer(a.first, b.sessions, b.hub, lambda: first.settled, b.lifecycle.starting, a.log)  # once
    verdict = lambda id: first.said if id == DEFAULT else added.verdict(id)  # why one cannot be used now
    b.models = ModelLists(b.sources, b.sessions, verdict)                    # asked of a CLI when somebody asks
    b.last_starts = LastStarts(a.starts, GitPlaces(a.fs), b.sources, b.settings, b.models, verdict, b.hub, a.clock,
                               a.log)                                        # read when there are two accounts
    b.last_starts.use_list(b.sessions.lacking, b.sessions.put_sources)       # the default account, told with the others
    added.use_gone(b.last_starts.forgotten)                                  # which a forgotten one is no longer
    b.lifecycle.use_last_starts(b.last_starts)                               # kept when a person's start worked


def _windows(b: Backend) -> None:
    """The sessions shown in windows of their own: a pane for each, over the same sources, pty and settings as the main
    one; what is on such a screen counts as looked at; an account that leaves waits for its own."""
    a, sessions, terminal = b.adapters, b.sessions, b.terminal               # what more than one of them needs

    def pane(view, seen) -> Terminal:
        """The pane of one such window: it attaches no session that goes on with another account just now either."""
        own = Terminal(b.sources, a.new_pty, a.clock, view, a.log, on_visible=seen)
        own.use_stops(b.lifecycle.stops)                                     # nor one that is being stopped
        if b.carrying is not None:                                           # none moves otherwise
            own.use_moving(b.carrying.leaves)                                # asked at every attach
            own.use_barred(b.lifecycle.one_alive.barred)                     # as the pane of the main window
            own.use_going(b.carrying.going.of)                               # until its terminal has drawn
            own.use_kept(terminal.kept)                                      # what stays till it is pressed away
            own.use_renewal(b.carrying.renews, b.carrying.renew)             # one that its CLI would open empty
        return own
    b.notices.use_before(lambda: b.ready.worked)                             # what ended while the app was closed
    b.apart = apart = Apart(b.hub, sessions, terminal, a.clock, a.log, pane, a.parent)  # none is out
    terminal.use_stops(b.lifecycle.stops)
    b.lifecycle.stops.use_panes(lambda: (terminal, *apart.panes()))          # each lets go of what is stopped
    apart.on_visible = lambda: sessions.set_visible(terminal.visible or apart.visible)  # any window at all
    b.seen.use_apart(apart.looked)                                           # a question seen there
    b.accounts.use_windows(apart.let_go)                                     # before an account leaves
    if a.parent is not None:                                                 # who makes the windows
        a.parent.use_closed(apart.closed)                                    # one that is gone gives its session back
        a.parent.use_hide(apart.put_away)                                    # one its person closed hides it
    add_own_windows(b.app, apart)                                            # their pages' socket and commands


def _leading(b: Backend) -> None:
    """One session may lead the others: the one place that types into a session, and what it has to know of the person's
    own keys and of the size of the pane that shows it."""
    a, terminal, stopped = b.adapters, b.terminal, Stopped()                 # what a person stopped
    asks = lambda key: any(row.key == key and row.state == BLOCKED for row in b.sessions.shown_rows())  # its CLI, now
    hands = Hands(a.clock, lambda key: (stopped.wakes(key), typist.entered(key)), asks)  # when a key was pressed
    terminal.use_keyed(hands.typed)                                          # in the main window
    b.apart.use_keyed(hands.typed)                                           # and in a session's own
    unseen = Unseen(a.new_pty, a.clock, a.log, b.settings.palette)           # a terminal nobody sees

    async def refuse(row, id: str) -> None:
        """Never two in one conversation there either; one that is opened was stopped long enough."""
        await b.lifecycle.one_alive.refuse(full_key(id, row.key), row.session_id)
        b.lifecycle.stops.wanted(full_key(id, row.key))
    unseen.refuse, unseen.stops = refuse, b.lifecycle.stops
    b.lifecycle.stops.use_panes(lambda: (terminal, *b.apart.panes(), unseen))  # it lets go as well

    def beside(source, row):
        """The pane that shows it, its own window's or the main one's: that one's terminal may end of it. On Windows
        Claude Code lets one alone show a session."""
        key = full_key(source.source.id, row.key)
        return (b.apart.pane(key) or terminal).beside(key, a.host == WINDOWS)
    unseen.beside = beside
    typist = Typist(b.sources, b.sessions, unseen, a.clock, a.log, hands.last,
                    lambda key: (b.apart.pane(key) or terminal).size, hands.stands, ENTER_S if a.host == WINDOWS else 0.0)
    b.unsent = Unsent(hands, unseen, b.sources, lambda key: (b.apart.pane(key) or terminal).size)  # asked before a move
    b.lead = Lead(Parts(b.sessions, b.sources, typist, a.clock, a.log, lambda: own_command(a.env, a.host), lambda: None,
                        stopped, hands, lambda row: finds(
                            a.env, own_command(a.env, a.host), a.host, begun_outside(b.sessions, row))),
                  b.hub, a.lead, lambda: b.settings.get().control)           # the person's setting, read at each call
    LeadRow(b.hub, b.sessions, a.clock)                                      # its row says when the person is asked
    b.settings.use_mark(a.lead)                                              # the press that lets any session lead
    b.table.use_leading(b.lead)                                              # who may give orders
    b.lifecycle.use_left(b.lead.left)                                        # hidden or deleted: its orders end
    b.closing.use_lead(b.lead)                                               # it ends with the app


def _commands(b: Backend, worktrees: Worktrees) -> None:
    """The table's commands, over everything `build` made."""
    _leading(b)                                                              # one session gives the others work
    a, hub, sessions, terminal = b.adapters, b.hub, b.sessions, b.terminal   # what more than one of them needs
    picker = None if a.dialog is None else FolderPicker(a.dialog, a.fs, a.env)  # the folder dialog, where there is one
    if picker is not None:                                                   # its paths, in this system's form
        picker.use_host(a.host)                                              # before its first use
    end, account = a.process_end, Account(b.sources, terminal, sessions, hub, b.accounts)  # a hang-up; sign-ins
    wake = None if end is None else Wake(sessions, b.lifecycle, terminal, hub, end, a.clock)  # a bring here
    worktrees.use_anew(lambda: (sessions.let_go(), sessions.follow_soon()))  # one shown that is gone: all read again
    terminal.use_kept(KeptLines(a.lines, a.log))                             # what stays beside it, until it was seen
    if a.carry is not None:                                                  # kept while it lasts, or none is begun
        b.carrying = Carrying(Around(sessions, b.lifecycle, terminal, b.sources, hub, a.clock, a.log, a.carry,
                                     b.accounts.unsigned, wake, b.apart, (b.shells, b.tab_shells),
                                     lambda key, to, own: b.lead.follows(key, to, own),  # the control goes along
                                     b.unsent, lambda pid: hosted.alive(pid, a.host)))  # a session's own process
        terminal.use_barred(b.lifecycle.one_alive.barred)                    # never two in one conversation
        terminal.use_moving(b.carrying.leaves)                               # no pane attaches it meanwhile
        terminal.use_going(b.carrying.going.of)                              # and says how far it is
        terminal.use_renewal(b.carrying.renews, b.carrying.renew)            # one that its CLI would open empty
        if wake is not None:
            wake.use_renewal(b.carrying.renews, b.carrying.renew)            # or could not resume
    thrown = ThrownAway(b.unsent, (b.shells, b.tab_shells), a.clock)         # asked before an act that loses something
    b.apart.use_hide(thrown.only_safe(Hiding(sessions, b.lifecycle, terminal, hub, wake).hide))  # its window, closed
    b.apart.use_start(ApartStart(b.lifecycle.offers, a.fs.kind_of, wake))    # one asleep starts in its own window
    register_all(b.table, Deps(hub, sessions, b.lifecycle, terminal, b.transcripts, b.changes, b.tree, b.settings,
                               b.sources, a.browser, a.file_manager, a.clock, a.log, open_window=b.open_window,
                               dialog=picker, wake=wake, carrying=b.carrying, worktrees=worktrees, shells=b.shells,
                               account=account, tab_shells=b.tab_shells, default_app=a.default_app,
                               accounts=b.accounts,                          # all of them
                               models=b.models, last_starts=b.last_starts, first_offer=b.first_offer, lead=b.lead,
                               stopped=b.lead.stopped, thrown=thrown,
                               apart=b.apart,                                # and who is out
                               own_trees=OwnTrees(GitPlaces(a.fs), worktrees.folders_of, lambda: hub.host, a.log)))


def _guarded(app: web.Application, a: Adapters) -> None:
    """What the app keeps beside its routes, stored after `build_app` (whose frozen signature stays): each
    connection's account checked first (`add_account_check`), each page socket's close said (`add_socket_log`)."""
    add_account_check(app, a.peer, a.log)                                    # each connection's account, first
    add_socket_log(app, a.log)                                               # each page socket's close, said


async def start(backend: Backend) -> None:
    """Start what runs behind the routes (`serving.start`), an optional layer by its package's name among them."""
    await serving.start(backend, LAYER_PACKAGE)


async def serve(backend: Backend) -> int:                                    # public: the shell's mode awaits it
    """Claim the runtime folder, serve, stop (`serving.serve`), with the steps as this module has them now."""
    return await serving.serve(backend, Steps(start, stop, open_window_and_say, no_window_line))


def run(backend: Backend) -> int:
    """Serve `backend` until Ctrl+C, SIGTERM or a hang-up; the exit code: 0 a clean end, `ANOTHER_RUNS` when another
    backend of this person holds the runtime folder, 1 when a backend with no window could not be reached."""
    return asyncio.run(serve(backend))                                       # one event loop for everything

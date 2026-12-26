"""The life of a backend that `ade/launcher.py` built: what starts it, serves it and stops it.

`serve` binds 127.0.0.1 on the port its adapters ask for (`model.settings.APP_PORT` for the real app, so that its
address, and a browser's permission kept for it, stay the same from one start to the next), on a free one when that
port is taken (said once in the log), writes the control file (a folder that cannot be written leaves the backend
without outside control, said, never ended), opens the window on a one-time code, says so in one line on standard
output (`window_line`: the port, never the secret nor the code) and serves until Ctrl+C, SIGTERM or a hang-up (closing
the last page never ends the backend). When the backend ends it closes its ptys, removes its control file even when
that fails, and stops no session.

For a backend that starts with the desktop: before it binds, `serve` claims the runtime folder (one backend per
person: a second start says so and ends with `ANOTHER_RUNS`); it logs the config folder it reads and whether `claude`
is on its PATH; with `Adapters.window` False it opens no window and writes `no_window_line` instead, and a backend
with no window whose control file could not be written ends at once (nothing could reach it), with exit code 1.

Nothing is built here. The launcher imports this module, never the other way, and gives `serve` its `Steps`; its two
types are therefore known here by their names alone.
"""
from __future__ import annotations

import asyncio                                                               # the event loop
import os                                                                    # the PATH's folders, at the start
import re                                                                    # an address in a browser's error
import sys                                                                   # the line on standard output; the turns
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, TextIO

from aiohttp import web                                                      # the server

from ade.adapters import hosted                                              # the host's halves, chosen in one place
from ade.adapters.browser import BrowserError                                # no window
from ade.adapters.control_file import Claim                                  # the claim: one backend per person
from ade.api.server import LAYER_FILES, STATE_ROUTE                         # a layer's files; a page's first socket
from ade.model import record_words                                           # what is said of a file of the list's
from ade.model.path_form import inner                                        # the one form of a path
from ade.model.session import shown_path                                     # the config folder, as `~/…`
from ade.model.start_lines import HOST, window_line                          # the loopback; a start's one line
from ade.usecases import layer_seam                                          # an optional layer, through its one seam
from ade.usecases import own                                                 # the start «as left»
from ade.usecases.filepane import pane_for                                   # a file left open, back in its pane
from ade.usecases.in_time import ended_within                                # a wait with an end
from ade.usecases.readiness import ANSWER_S                                  # how long the page waits for the list

BEGUN: "web.AppKey[float]" = web.AppKey("begun", float)                      # when a served start said its first line
Adapters = Backend = Any                                                     # `ade.launcher`'s, which imports this module
PAGE_S = 3.0                                                                 # how long the records wait for a page
TURN_S = 0.0001                                                              # a worker's turn while the loop waits
SHUTDOWN_S = 3.0                                                             # handlers still running at the end
ADDRESS = re.compile(r"[A-Za-z][A-Za-z0-9+.-]*://[^\s'\"]+")                 # any address in a message: never printed
ANOTHER_RUNS = 3                                                             # `run`'s code: another backend holds the folder
ANOTHER = ("another haides backend already runs for this account (it holds the runtime folder): this one starts "
           "nothing.")                                                       # said by the start that found it held


@dataclass(frozen=True)
class Steps:
    """What `serve` runs at its turns, as the launcher has them when it asks."""
    start: Callable[[Backend], Awaitable[None]]
    stop: Callable[[Backend], Awaitable[None]]
    open_window_and_say: Callable[..., None]
    no_window_line: Callable[..., str]


async def start(backend: Backend, layer_package: str | None) -> None:
    """Start what runs behind the routes: the folder dialog checked once (bounded), the settings, an optional layer (the
    package `layer_package`) through its seam (once, said once in the log), the view as «Open on» says (never the keys
    switch; with nothing selected, the start card, nothing attached until the person picks), the
    marks of «seen», of the Diff sums seen and of «ready» kept by the last run, the accounts a person added, one read of
    the list, the selection left attached by the attach rule (never a restart: a session not running is only noted, and
    no pty opens before a page does), then the poll on the clock and the terminals kept open for other CLIs.

    The read of the list is waited for `ANSWER_S` at most: a CLI that hangs, or is slow, holds no window back. The start
    then goes on without it, the pane says that nothing was read yet, and the read goes on (`Readiness.start` has it):
    what it lists comes as any poll's does, and with it the attach rule for the selection left."""
    if backend.first_offer is not None:                                      # before anything is kept in the data folder
        await backend.first_offer.load()                                     # a first start, or not
    if backend.adapters.dialog is not None:                                  # the system's folder dialog
        backend.settings.folder_dialog = await backend.adapters.dialog.available()  # checked once, bounded
    backend.settings.load()                                                  # the settings and the key map, pushed
    await backend.settings.load_terminal_font()                              # the terminal's own font
    layer_seam.install(backend, layer_package, backend.app[LAYER_FILES])     # an optional layer, or none
    backend.hub.restore(start=backend.settings.get().start)                  # the start card, as left, or alone
    for marks in (backend.seen, backend.diff_seen, backend.ready):           # `seen.json`, `diff_seen.json`, `ready.json`
        if marks is not None:                                                # a backend that keeps them
            await marks.load()                                               # as the last run left them
    for kept in (backend.accounts, backend.places, backend.last_starts, backend.terminal.kept):  # sources from here on;
        await kept.load()                                                    # where one runs still; a default; words unseen
    await backend.sessions.load_record()                                     # what was open when it stopped
    await _troubles(backend)                                                 # one that was damaged is said, not hidden
    backend.sessions.on_read(lambda _row: _troubles(backend))                # also of an account that joins later
    await backend.lead.load()                                                # whether one session led the others then
    if backend.carrying is not None:
        await backend.carrying.load()                                        # a move that an end of the app cut short
    listed = await _listed(backend)                                          # the rows; a selection not listed is said
    if backend.hub.view.file is not None and "diff" not in backend.hub.state()["panels"]["pending"]:  # else it follows
        backend.hub.put("panels.file", pane_for(backend.hub, backend.hub.view.file))  # its pane, in its mode
    key = backend.hub.view.selected                                          # the row left selected, if any
    left, key = own.as_left(backend.sessions, backend.hub), backend.hub.view.selected  # own, or let go
    if listed is not None and key is not None:                               # selected, and no list yet
        await backend.terminal.selected_row(None)                            # the pane says so; a later read attaches
    elif left is not None or key is None:                                    # listed, or nothing selected
        await backend.terminal.attach(left, explicit=False)                  # the attach rule, «as left»; or the words
    # otherwise the poll told the pane why (`Terminal.selected_row`): the list unread, or the row gone,
    # and a later poll that lists it runs the attach rule for it
    backend.readiness.start(listed)                                          # Claude Code checked, in a task
    backend.accounts.start()                                                 # and each account added, in its own
    backend.sessions.start()                                                 # then on the clock
    if backend.carrying is not None and listed is None:
        backend.carrying.begin()                                             # ended, or taken back
    elif backend.carrying is not None:                                       # it asks the list who runs
        listed.add_done_callback(lambda read: read.cancelled() or backend.carrying.begin())  # so after it
    backend.held.reopen(backend.hub.view.selected)                           # terminals the app kept, in the background
    _took(backend, "start.state_pushed")                                     # a page finds everything it draws first


async def _troubles(backend: Backend) -> None:
    """Say what was damaged of the list of accounts, the groups' file and each account's record, once, where the app's
    other files are said; and that the disk does not take what the person changes in the list, while it is so."""
    if backend.accounts.trouble is not None:                                 # `sources.json`: accounts that are missing
        backend.settings.tell("accounts", backend.accounts.trouble)
    if backend.sessions.groups.trouble is not None:                          # `groups.json`
        backend.settings.tell("groups", backend.sessions.groups.trouble)
    unkept = [backend.sessions.groups.unkept]                                # why it cannot be written, or None
    for id, record in backend.sessions.records():                            # each account's
        unkept.append(record.unkept)
        if record.trouble is not None:
            backend.settings.tell(f"record:{id}", record.trouble)
    why = next(filter(None, unkept), None)                                   # one reason is enough: one folder holds all
    backend.settings.tell("unkept", None if why is None else record_words.unkept(why))  # until it can be again


async def _listed(backend: Backend) -> asyncio.Task | None:
    """The first read of the list, waited for `ANSWER_S` at most. None once it ended, with its CLI's own time in the log;
    else the read, which goes on: whoever takes it ends it with the backend."""
    read = asyncio.get_running_loop().create_task(backend.sessions.poll_once())  # every row, or why there is none
    in_time = await ended_within(backend.adapters.clock, read, ANSWER_S)     # by the app's clock
    _took(backend, "start.list_read" if in_time else "start.list_late")      # what the start waited for
    if not in_time:                                                          # a CLI that hangs, or a slow one
        return read
    read.result()                                                            # a fault of the app's own ends the start
    return None


def _took(backend: Backend, kind: str) -> None:
    """One line in the log: the milliseconds since the start's first line (`_say_start`), so that a slow start says by
    itself what it waited for. Nothing for a backend that is not served (`_serve_claimed`)."""
    begun = backend.app.get(BEGUN)                                           # when it said that line
    if begun is not None:                                                    # it did
        backend.adapters.log.event(kind, ms=round((backend.adapters.clock.monotonic() - begun) * 1000))  # whole


def _time_the_start(backend: Backend) -> None:
    """The start begins now; its third line comes when the first page opens its state socket (`start.page_joined`). What
    only the panels show of a record is read after that, or after `PAGE_S` with no page (`Transcripts.after_page`)."""
    clock, joined = backend.adapters.clock, asyncio.get_running_loop().create_future()  # done once
    backend.app[BEGUN] = clock.monotonic()                                   # before the application is frozen
    backend.transcripts.after_page(joined)                                   # the records wait for it
    clock.call_later(PAGE_S, lambda: joined.done() or joined.set_result(None))  # none came: a start with no window
    said = []                                                                # the line, once
    backend.notices.wait_for_page()                                          # what ended meanwhile is told to a page

    async def seen(request: web.Request, response: web.StreamResponse) -> None:
        """Before each answer: the first handshake of a page's state socket."""
        if not said and response.status == 101 and request.path.endswith("/" + STATE_ROUTE):  # accepted
            said.append(True)                                                # not at the next page
            _took(backend, "start.page_joined")                              # the window's own time in it
            joined.done() or joined.set_result(None)                         # the records' turn
            backend.notices.page_joined()                                    # and the notices'
    backend.app.on_response_prepare.append(seen)                             # beside the routes, not in them


async def stop(backend: Backend) -> None:
    """Stop what runs behind the routes: the poll (then the Diff sums seen and the «ready» marks not kept yet are
    written), the Diff tab's watcher (its helper process ends with it, or it lives until the process ends), the pty
    (its session keeps running), the terminals kept open for other CLIs (what their servers run goes on) and a folder
    dialog still open."""
    if backend.called is not None:                                           # a window started this backend
        backend.called.end()                                                 # nothing on its icon from here on
    backend.readiness.stop(), backend.accounts.stop()                        # a check under way ends
    backend.sessions.stop()                                                  # no more polls, no re-root under way
    await backend.lead.close()                                               # nothing is typed any more
    if backend.diff_seen is not None:                                        # built by `build`
        await backend.diff_seen.flush()                                      # the Diff sums seen and not written yet
    if backend.ready is not None:                                            # built by `build`
        await backend.ready.flush()                                          # the «ready» marks not written yet
    await backend.terminal.kept.flushed()                                    # the lines that nobody saw yet
    await backend.changes.follow(None)                                       # the watcher, or the slow poll, stopped
    if backend.apart is not None:                                            # built by `build`
        await backend.apart.end()                                            # those in windows of their own
    await backend.terminal.detach()                                          # the attach client gets its hangup
    await backend.held.end()                                                 # so do the terminals the app keeps
    if backend.shells is not None:                                           # built by `build`
        await backend.shells.end_all()                                       # every shell hung up at once
    if backend.tab_shells is not None:                                       # built by `build`
        await backend.tab_shells.end_all()                                   # the Shell tab's too
    if backend.adapters.dialog is not None:                                  # a folder dialog still open
        await backend.adapters.dialog.close()                                # ended, reaped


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


async def serve(backend: Backend, steps: Steps) -> int:
    """Claim the runtime folder (one backend per person), serve, then let the claim go: `ANOTHER_RUNS` at once when
    another backend holds it (said on standard output and in the log), else `_serve_claimed`'s code. A folder that
    cannot be claimed (it cannot be written) is said in the log and the start goes on, as for the control file."""
    log = backend.adapters.log                                               # where the start is said
    try:
        held: Claim | None = hosted.claim(backend.adapters.env)              # `<runtime>/ade.lock`
    except OSError as error:                                                 # a folder that cannot be made or written
        log.event("server.unclaimed", error=str(error))                      # said once; served all the same
        return await _serve_claimed(backend, steps)                          # with no claim
    if held is None:                                                         # another backend holds it
        log.event("server.another_runs")                                     # said in the log
        print(ANOTHER, flush=True)                                           # and to whoever started this one
        return ANOTHER_RUNS                                                  # nothing bound, nothing started
    try:
        return await _serve_claimed(backend, steps)                          # its whole life
    finally:
        held.release()                                                       # the next backend may start


async def _serve_claimed(backend: Backend, steps: Steps) -> int:
    """Say the start, bind, start, write the control file, open the window (or say there is none), wait for a
    signal, stop, then release the port; the control file is removed even when the window or the stop raises. The
    exit code: 0, or 1 for a backend with no window whose control file could not be written (it ends at once)."""
    _say_start(backend)                                                      # the config folder, `claude` found
    _time_the_start(backend)                                                 # counted from that line
    sys.setswitchinterval(TURN_S)                                            # a long record parsed never slows a page
    stop_now = asyncio.Event()                                               # set by a signal
    hosted.on_stop_signal(stop_now.set)                                      # Ctrl+C, a kill, a closed terminal: a clean end
    if backend.adapters.parent is not None: await backend.adapters.parent.listen(stop_now.set, backend.open_window)  # its input's end; `address`
    runner = web.AppRunner(backend.app, access_log=None, shutdown_timeout=SHUTDOWN_S)  # no access log: the secret
    await runner.setup()                                                     # the application's start
    backend.access.port = await _bind(runner, backend.adapters)              # from here the Host check can pass
    await steps.start(backend)                                               # the first state, before any page
    off, code = _control_on(backend), 0                                      # None: outside callers can reach it
    try:
        if not stop_now.is_set():                                            # not told to end meanwhile
            code = _shown(backend, off, steps)                               # the window, or the line without one
        if code == 0:                                                        # reachable
            await stop_now.wait()                                            # until told to end
        await steps.stop(backend)                                            # no session is stopped
    finally:
        if off is None:                                                      # this backend wrote one
            backend.adapters.control.remove()                                # no stale file once it has ended
    await runner.cleanup()                                                   # the port is released
    return code                                                              # `run`'s


def _shown(backend: Backend, off: str | None, steps: Steps) -> int:
    """Open the window and say so (`open_window_and_say`), or, with `Adapters.window` False, write `no_window_line`:
    0, or 1 when a window could not be opened (said by its line, and by nothing else: no traceback of a refusal), or
    when there is no window and no control file (said in the log too: nothing could reach it)."""
    if backend.adapters.window:                                              # `ade` alone, the fake app
        try:
            steps.open_window_and_say(backend, control_off=off)              # `/<one-time code>`; then one line
        except BrowserError:                                                 # said by that line, with its reason
            return 1                                                         # it ends as any other: stopped, reaped
        return 0                                                             # served
    print(steps.no_window_line(backend.access.port, off), flush=True)        # no window until `ade` asks
    if off is None:                                                          # reachable by `ade` and `ade --stop`
        return 0                                                             # served
    backend.adapters.log.event("server.unreachable", reason=off)             # why it ends
    return 1                                                                 # not a clean end


def _say_start(backend: Backend) -> None:
    """One log event at the start: the config folder this backend reads, as `~/…` under the home, and whether the
    default source's CLI was found on its PATH; never the PATH, never a value of a conversation."""
    env, source, host = backend.adapters.env, backend.sources.default, backend.adapters.host  # the folder's; the PATH's
    name = source.source.cli                                                 # the program, as a person types it
    home = str(env.home())                                                   # as given, and as found on disk
    config, *homes = (inner(p, host) for p in (str(env.config_dir()), home, os.path.realpath(home)))  # in one form
    folder = shown_path(config, homes, host)                                 # `~/…`, or whole outside the home
    found = hosted.installed()(name, source.environment())                   # where every line of it is looked for
    backend.adapters.log.event("start.environment", path=folder, state=f"{name} {'found' if found else 'not found'}")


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

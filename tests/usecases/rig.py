"""The rig of the use-case tests: the real wiring of `launcher.build` over the fakes of `tests/fakes/`, with every
pty the terminal opens kept in order, and made-up list entries in the recorded shape (Claude Code 2.1.322).

Nothing here runs `claude` or opens a real pty: the CLI replays entries, the pty records what it was given.
"""
from __future__ import annotations

import asyncio                                                               # the tests' one event loop
from pathlib import Path                                                     # the test's folder

from ade import launcher                                                     # the real composition
from tests.fakes.app import fake_adapters                                    # a fake for every adapter
from tests.fakes.pty_bridge import FakePty                                   # records lines and bytes

DROP = object()                                                              # marks a field left out of an entry
KEPT = object()                                                              # a keyword not given: the fake as built
JOIN_SIZE = (120, 36)                                                         # the size held before any page told one:
                                                                             # told, it changes no pty and no pushed size
FOLDERS = ("/home/user/project-1", "/home/user/project-2", "/home/user/project-3", "/home/user/project-9",
           "/home/user/p", "/home/user/elsewhere")                           # folders the fake disk has


def entry(id: str, pid: "int | None | object" = 4242, cwd: str = "/home/user/project-1", **fields) -> dict:
    """A background entry in the recorded shape; `pid=None` (or DROP) leaves the process out: not running."""
    base = {"pid": pid, "id": id, "cwd": cwd, "kind": "background", "startedAt": 1794508000000 + int(id, 16),
            "sessionId": f"00000000-0000-4000-8000-{int(id, 16):012x}", "name": f"made-up text {id}",
            "status": "idle", "state": "done"}                               # the fixture's field order
    base.update(fields)                                                      # the case's own values
    return {k: v for k, v in base.items() if v is not DROP and v is not None}  # dropped and None fields left out


def interactive(pid: int = 5151, cwd: str = "/home/user/project-2", **fields) -> dict:
    """An interactive entry: no `id`, no `state`."""
    base = {"pid": pid, "cwd": cwd, "kind": "interactive", "startedAt": 1794508100000,
            "sessionId": "00000000-0000-4000-8000-0000000000b1"}             # what such an entry carries
    base.update(fields)                                                      # the case's own values
    return {k: v for k, v in base.items() if v is not DROP}                  # the dropped ones left out


class Rig:
    """The backend over the fakes. `ptys` holds every pty the terminal made, in order; `cli`, `clock`, `store`,
    `log`, `browser`, `file_manager`, `default_app`, `transcripts_reader` are the fakes themselves."""

    def __init__(self, root: Path, entries: "list[dict] | None" = None, claim=None, record=None, diff_seen=None,
                 forks=KEPT, ready=None, held=None, parent=None, host=None):
        """Build everything; nothing is read or started (as `launcher.build`). `entries` replaces the fixture's;
        `claim` the fakes' claim policy (`model.own.claimed`: the real rule), `record` the fake `record.json` (two
        starts over one file); both of the own rule. `diff_seen` replaces the fake `diff_seen.json` (two starts over
        one file, or the real store in the test's folder). `forks` replaces the fake job files (None: no source), set only when given.
        `ready` replaces the fake `ready.json` (two starts over one file, or the real store in the test's folder).
        `held` gives, from these adapters, what the CLIs that a file describes need (None: there is none of them).
        `parent` is the fake process that makes the windows (None: there is none). `host`: the system it stands on, when
        it is not the first."""
        self.ptys: list[FakePty] = []                                        # every pty made, in order
        adapters = fake_adapters(root)                                       # one fake per adapter
        adapters.new_pty = self._new_pty                                     # kept as they are made
        adapters.claim = adapters.claim if claim is None else claim          # the real rule, when asked
        adapters.record = adapters.record if record is None else record      # a file another start wrote
        adapters.diff_seen = adapters.diff_seen if diff_seen is None else diff_seen  # the case's own store
        adapters.ready = adapters.ready if ready is None else ready          # the case's own `ready.json`
        adapters.parent = parent                                             # the window's process; None: a browser
        adapters.host = adapters.host if host is None else host              # whose rules hold
        adapters.held = None if held is None else held(adapters)             # the described CLIs' own
        if forks is not KEPT:                                                # the case's own job files, or none
            adapters.forks = forks                                           # the forks' parents
        if entries is not None:                                              # the case's own list
            adapters.cli.entries = entries                                   # what the next `list_raw` returns
        for folder in FOLDERS:                                               # a start's folder is resolved on disk
            adapters.fs.add_dir(folder)                                      # so these exist
        self.fs = adapters.fs                                                # links and folders a case adds
        self.adapters, self.backend = adapters, launcher.build(adapters)     # the real wiring
        self.cli, self.clock, self.store = adapters.cli, adapters.clock, adapters.store  # the fakes by name
        self.log, self.browser, self.transcripts_reader = adapters.log, adapters.browser, adapters.transcripts
        self.file_manager = adapters.file_manager                            # what a link would show in its folder
        self.default_app = adapters.default_app                              # what a Files row would open
        b = self.backend                                                     # the use cases by name
        self.hub, self.sessions, self.terminal, self.lifecycle = b.hub, b.sessions, b.terminal, b.lifecycle
        self.table, self.transcripts, self.settings = b.table, b.transcripts, b.settings

    def _new_pty(self) -> FakePty:
        """One unopened fake pty, kept."""
        pty = FakePty()                                                      # records its line and bytes
        self.ptys.append(pty)                                                # in order
        return pty                                                           # to the terminal

    @property
    def pty(self) -> "FakePty | None":
        """The last pty made, or None."""
        return self.ptys[-1] if self.ptys else None                          # the current one, if any

    def fed(self) -> list[bytes]:
        """Every byte written to any pty, in the order the ptys were made."""
        return [chunk for pty in self.ptys for chunk in pty.fed]             # the whole record

    def row(self, key: str):
        """The row of the last poll with this key."""
        return next(r for r in self.sessions.rows() if r.key == key)         # raises when absent: a test error

    def join(self, sink: "Sink | None" = None, visible: bool = True, on_screen: bool = True,
             size: "tuple[int, int] | None" = JOIN_SIZE) -> "tuple[int, Sink]":
        """A page opens its terminal socket and acknowledges every new pty, as `js/terminal` does; it tells `size`
        (its first fit, as the page does after the join's frames; None: no size, for the checks of the wait), then
        reports visible and on screen unless told otherwise."""
        sink = sink or Sink()                                                # what the page is sent
        page = self.terminal.join(sink)                                      # its number
        sink.attach(self.terminal, page)                                     # acknowledges from now on
        if size is not None:                                                 # a page that fitted its widget
            self.terminal.resize(page, *size)                                # its grid, told
        self.terminal.report(page, "visible", visible)                       # its window
        self.terminal.report(page, "on_screen", on_screen)                   # its terminal laid out in sight
        return page, sink                                                    # for the test

    async def settle(self) -> None:
        """Let tasks the loop holds run (some turns, no time passes on the fake clock)."""
        for _ in range(40):                                       # enough for a chain of tasks that wait in a row
            await asyncio.sleep(0)                                           # one turn


class Sink:
    """A page's terminal socket as the terminal sees it: what it was sent, in order. Once `attach`ed (by
    `Rig.join`) it acknowledges each `reset` at once, as a page does after clearing its widget; `auto=False`
    leaves the acknowledgement to the test."""

    def __init__(self, auto: bool = True):
        """Nothing sent yet."""
        self.out: list[bytes] = []                                           # binary frames
        self.frames: list[dict] = []                                         # text frames
        self.auto, self.terminal, self.page = auto, None, None               # who to acknowledge to

    def attach(self, terminal, page: int) -> None:
        """Acknowledge to `terminal` as `page`: the last reset seen now, and every later one."""
        self.terminal, self.page = terminal, page                            # known from now on
        if self.auto and self.resets():                                      # one was sent while joining
            terminal.acknowledge(page, self.resets()[-1])                    # acknowledged

    def resets(self) -> list[int]:
        """The numbers of the `reset` frames received, in order."""
        return [f.get("n") for f in self.frames if f["type"] == "reset"]     # each new pty's (None: not numbered)

    def output(self, data: bytes) -> None:
        """Bytes the pty wrote."""
        self.out.append(bytes(data))                                         # kept

    def frame(self, message) -> None:
        """A text frame; a `reset` is acknowledged at once when the sink acknowledges."""
        self.frames.append(dict(message))                                    # kept
        if message["type"] == "reset" and self.auto and self.terminal is not None and "n" in message:  # a new pty
            self.terminal.acknowledge(self.page, message["n"])               # the widget is clear

    def kinds(self) -> list[str]:
        """The text frames' types, in order."""
        return [f["type"] for f in self.frames]                              # e.g. ["owner", "size", "reset"]

"""The scene `pane` (`--scene pane`): the rows a pane meets on real sessions,
made up. Ten rows: an attached background row whose screen is full of text and ends in a prompt; a background row
with no process (asleep); an interactive row (started with plain `claude` elsewhere); a row whose folder is gone (its
attach cannot start); a row whose words change every second while it runs, its place in the list kept (`stop` stops
it, `restart` runs it again: pushes while the person clicks); a row that needs approval («2 need you» with it); a row
whose attach ends at once with its last screen; three plain running rows, so that the list scrolls in a small window,
the first of which takes `SLOW_OPEN_S` to attach (keys pressed between a click and its answer). The list is read
every second.

A person's start in `/home/user/pane-nolaunch` cannot start (no pty: «not started»); one in `/home/user/pane-fail`
prints a line and fails (its output stays). The terminal socket and the pty are real (`sh`, `cat -v`), as in the app.
The attached row is attached in another terminal too (a made-up pid, from the fake process list): its note says so.
"""
from __future__ import annotations

import asyncio                                                               # a slow attach
import time                                                                  # the flipping row's second
from pathlib import Path                                                     # the app's folder

from ade.adapters.pty_bridge import Pty                                      # the real pty, opened on a line
from ade.model.command_line import CliResult                                 # a scripted answer
from tests.fakes.app import CatPty                                           # `cat -v` for every other line
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME = "/home/user"                                                          # the fake app's home
ATTACHED, ASLEEP, GONE, FLIPPER, NEEDS, ENDS = "0000000a", "0000000b", "0000000c", "0000000d", "0000000e", "0000000f"
PLAIN = ("00000011", "00000012", "00000013")                                 # three more running rows
SLOW_OPEN_S = 1.5                                                            # the first plain row's attach takes so long
INTERACTIVE_SID = "00000000-0000-4000-8000-0000000000b1"                     # the interactive row's key
ONE, TWO, GONE_DIR = f"{HOME}/pane-1", f"{HOME}/pane-2", f"{HOME}/pane-gone"  # folders; the last is never made
NO_LAUNCH, FAIL_LAUNCH = f"{HOME}/pane-nolaunch", f"{HOME}/pane-fail"        # a start cannot start; one fails
SCREEN = ("stty raw -echo; i=1; while [ $i -le 80 ]; do printf 'made-up line %s of the attached screen\\r\\n' $i; "
          "i=$((i+1)); done; printf '> '; exec cat -v")                      # a full screen, then a prompt
ENDED = "printf 'made-up last screen of an attach that ended\\r\\n'"         # prints, then ends (code 0)
FAILED = "printf 'made-up launch failure\\r\\n'; exit 1"                     # a launch that ran and failed
REFUSED = (1, "", "the fake app stops no session\n")                         # the app's own `stop` answer


PLACE = (NEEDS, FLIPPER, *reversed(PLAIN), ENDS, GONE, ATTACHED, ASLEEP)     # newest first: the order by
                                                                             # group, the interactive row last (oldest)


def _entry(id: str, cwd: str, name: str, pid: "int | None" = 4242, state: str = "done", status: str = "idle",
           **fields) -> dict:
    """A background entry in the recorded shape (Claude Code 2.1.322); `pid=None`: not running."""
    started = 1794508000000 + 1000 * (len(PLACE) - PLACE.index(id))          # its place in the list, kept by its start
    entry = {"pid": pid, "id": id, "cwd": cwd, "kind": "background", "startedAt": started,
             "sessionId": f"00000000-0000-4000-8000-{int(id, 16):012x}", "name": name, "status": status,
             "state": state, **fields}                                       # the fixture's field order
    return {k: v for k, v in entry.items() if v is not None}                 # no pid: the field left out


def entries(flipping: bool, second: int) -> list[dict]:
    """The list as read at a whole second: while it runs the flipping row waits on a permission prompt on odd
    seconds and on a question on even ones (its words change, its group and its place in the list do not); stopped,
    it is listed with no process."""
    flip = (_entry(FLIPPER, ONE, "made-up flipping words", state="blocked", status="waiting",
                   waitingFor="permission prompt" if second % 2 else "input needed") if flipping
            else _entry(FLIPPER, ONE, "made-up flipping words", pid=None, state="stopped", status=None))
    return [_entry(ATTACHED, ONE, "made-up attached screen"),
            _entry(ASLEEP, TWO, "made-up asleep session", pid=None, state="stopped", status=None),
            {"pid": 5151, "cwd": TWO, "kind": "interactive", "startedAt": 1794507000000, "sessionId": INTERACTIVE_SID},
            _entry(GONE, GONE_DIR, "made-up folder gone"), flip,
            _entry(NEEDS, ONE, "made-up needs approval", state="blocked", status="waiting",
                   waitingFor="permission prompt"),
            _entry(ENDS, TWO, "made-up attach that ends"),
            *(_entry(key, ONE, f"made-up plain row {n}") for n, key in enumerate(PLAIN, 1))]


class PaneCli(FakeClaudeCli):
    """The fake `claude` of the scene: the list above, read at the second it is asked; `stop` and `respawn` of the
    flipping row stop and run it again; any other `stop` is refused, as the app's is."""

    def __init__(self):
        """The flipping row runs."""
        super().__init__(entries=[])                                         # replaced at every read
        self.flipping = True                                                 # it runs and flips

    async def list_raw(self, cwd: str) -> list[dict[str, object]]:
        """The list as it stands this second."""
        self.entries = entries(self.flipping, int(time.monotonic()))         # the flipping row's words now
        return await super().list_raw(cwd)                                   # recorded, as copies

    async def stop(self, session: str, cwd: str) -> CliResult:
        """The flipping row stops; any other is refused."""
        self.outcomes["stop"] = (0, "", "") if session == FLIPPER else REFUSED  # the answer of this one
        if session == FLIPPER:                                               # stopped: listed with no process
            self.flipping = False                                            # its words stay
        return await super().stop(session, cwd)                              # recorded with its line

    async def respawn(self, session: str, cwd: str) -> CliResult:
        """The flipping row runs again."""
        if session == FLIPPER:                                               # runs: it flips again
            self.flipping = True                                             # from the next read
        return await super().respawn(session, cwd)                           # recorded with its line


class PanePty(CatPty):
    """The scene's pty: the attached row's full screen, an attach that ends, a gone folder that cannot start, two
    launches that do not start a session; `cat -v` (and the app's launch line) for every other line."""

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """Open the stand-in for `argv`, or refuse as the system refuses a child in a folder that is not there."""
        launch = "--bg" in argv                                              # a person's start
        if (launch and cwd == NO_LAUNCH) or (not launch and argv[2] == GONE):  # the folder is not there
            raise FileNotFoundError(2, "No such file or directory", cwd)     # the system's words
        line = FAILED if launch and cwd == FAIL_LAUNCH else None if launch else {ATTACHED: SCREEN, ENDS: ENDED}.get(argv[2])
        if not launch and argv[2] == PLAIN[0]:                               # a slow attach
            await asyncio.sleep(SLOW_OPEN_S)                                 # the click's answer waits for it
        if line is None:                                                     # the app's own stand-ins
            return await super().open(argv, cwd, env, cols, rows)            # `cat -v`, or the launch that ends
        await Pty.open(self, ("sh", "-c", line), str(self._root), env, cols, rows)  # the scene's line


def prepare(adapters, root: Path) -> None:
    """The scene's `claude`, its pty, its folders, and a poll every second."""
    adapters.cli = PaneCli()                                                 # the ten rows
    adapters.new_pty = lambda: PanePty(root)                                 # the lines above
    for folder in (ONE, TWO, NO_LAUNCH, FAIL_LAUNCH):                        # every folder but the gone one
        adapters.fs.add_dir(folder)                                          # on the fake disk
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second while it flips
    adapters.clients.clients[ATTACHED] = [9001]                              # another `claude attach` of it

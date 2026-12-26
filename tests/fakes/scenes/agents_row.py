"""The scene `agents_row` (`--scene agents_row`): the row under New session's «or resume one» that opens
Claude Code's agent view in the pane. Every name, id, line and folder is made up.

- Two own sessions, both running: `WORKS` in `GARDEN` (listed first, so the panel opens on `GARDEN`) and `LEDGER` in
  `BOOKS`. `PLAIN` is a folder with no session.
- `GARDEN` has two past conversations (under «or resume one»); `BOOKS` and `PLAIN` have none.
- No session runs elsewhere: the scene `elsewhere`, given after this one, adds three.
- The pane's pty: the agent view's line (`claude agents …`) draws a made-up list, then echoes what it is sent as `cat
  -v` does (the person's keys reach it); a line opened in `GONE` cannot start, as when the folder is gone. Every other
  line is the fake app's own stand-in.

The list is read every second.
"""
from __future__ import annotations

import json                                                                  # transcript lines
import time                                                                  # the files' instants
from pathlib import Path                                                     # the app's folder

from ade.adapters.pty_bridge import Pty                                      # the real pty adapter
from tests.fakes.app import CatPty                                           # the fake app's stand-in pty
from tests.fakes.claude_cli import FakeClaudeCli                             # replays a list

HOME = "/home/user"                                                          # the fake app's home
GARDEN, BOOKS, PLAIN, GONE = (f"{HOME}/garden", f"{HOME}/books", f"{HOME}/plain",  # three folders on the fake disk,
                              f"{HOME}/gone")                                # and one no pty opens in
WORKS, LEDGER = "0000a0d1", "0000a0d2"                                       # the own rows' short ids
T = 1794990000000                                                            # a made-up start, milliseconds
PASTS = (("6a1f0c3a-1b6f-4c52-9a0e-5d3f8a1b2c01", "made-up question about the roses' summer pruning"),
         ("6a1f0c3a-1b6f-4c52-9a0e-5d3f8a1b2c02", "made-up question about the pond's pump"))  # `GARDEN`'s, oldest first
VIEW_TEXT = "made-up agent view: every background session"                  # what the view's stand-in draws first
VIEW = ("sh", "-c", "stty raw -echo && printf '\\033[0m%s\\r\\n' \"$0\" && exec cat -v", VIEW_TEXT)  # then echoes


def own(key: str, cwd: str, start: int, pid: int) -> dict:
    """A running background entry in the recorded shape."""
    return {"pid": pid, "id": key, "cwd": cwd, "kind": "background", "startedAt": T + 1000 * start,
            "sessionId": f"6a1f0c3a-1b6f-4c52-9a0e-5d3f8a1b2d{start:02x}", "name": f"made-up {key}",
            "status": "idle", "state": "done"}                               # as listed


class AgentsPty(CatPty):
    """The fake app's stand-in, with the agent view's own: its line draws `VIEW_TEXT`, then echoes; nothing starts in
    `GONE` (`FileNotFoundError`, as the real pty raises when the folder is gone)."""

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """Refused in `GONE`; the view's stand-in for `claude agents`; else the fake app's stand-in."""
        if cwd == GONE:                                                      # the folder is gone
            raise FileNotFoundError(2, "No such file or directory", GONE)    # as `create_subprocess_exec` raises
        if tuple(argv[1:2]) != ("agents",):                                  # an attach or a launch line
            return await super().open(argv, cwd, env, cols, rows)            # the fake app's stand-in
        await Pty.open(self, VIEW, str(self._root), env, cols, rows)         # the real adapter runs the stand-in


def line(cwd: str, text: str) -> bytes:
    """One transcript line: a person's prompt run in `cwd`."""
    return json.dumps({"type": "user", "cwd": cwd, "message": {"role": "user", "content": text}}).encode() + b"\n"


def prepare(adapters, root: Path) -> None:
    """The two own rows, the folders, `GARDEN`'s past conversations, the view's pty, a read every second."""
    now = time.time()                                                        # the fake app runs on the real clock
    adapters.cli = FakeClaudeCli(entries=[own(WORKS, GARDEN, 9, 7601), own(LEDGER, BOOKS, 8, 7602)])  # garden first
    for folder in (GARDEN, BOOKS, PLAIN):                                    # each exists
        adapters.fs.add_dir(folder)                                          # on the fake disk
    for n, (session, text) in enumerate(PASTS):                              # oldest first
        path = adapters.transcripts.write(session, line(GARDEN, text), project="-home-user-garden")
        adapters.transcripts.written_at[path] = now - 3600 * (len(PASTS) - n)  # an hour apart, the newest an hour ago
    adapters.new_pty = lambda: AgentsPty(root)                               # the view's stand-in beside the app's
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second

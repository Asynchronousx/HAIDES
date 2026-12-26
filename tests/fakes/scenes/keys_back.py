"""The scene `keys_back` (`--scene keys_back`): a loader over the pane in every way one comes, slow enough to be typed
under, so that a check sees where the keys are while it stands and once it went.

- `ONE` and `TWO` rest in `FOLDER`. A session's terminal says nothing for `HOLD_S`, then `first screen of <key>`, and
  gives back what reaches it (`cat -v`): a key that was dropped is never seen there.
- A start's launch prints a line and waits for Enter (the scene `start_choice`); the session it lists is as slow.
- A `restart` ends the session's terminal, lists it once with no process, as a poll between the old one and the new
  finds it, then with another: the pane says that the attach ended, that it rests, then attaches again by itself.

The pty and the terminal socket are real (`sh`, `cat -v`). The list is read every second. Every name is made up.
"""
from __future__ import annotations

import asyncio                                                               # the time a restart takes
import os                                                                    # the end of a restarted session's program
import signal                                                                # how it ends
from pathlib import Path                                                     # the app's folder

from ade.adapters.pty_bridge import Pty                                      # the real pty, opened on a line
from tests.fakes.scenes.start_choice import FOLDER, ChoicePty, started       # a start that works; its entry's shape

ONE, TWO = "000000c8", "000000c9"                                            # the two rows' keys
HOLD_S = 1.6                                                                 # how long a terminal says nothing
FIRST = "first screen of "                                                   # then the row's key


class SlowPty(ChoicePty):
    """The pane's pty: a launch and a shell as in `start_choice`; an attach that holds its first bytes back."""
    shown: "list[tuple[str, SlowPty]]" = []                                  # each attach: its session, itself; the pane's
                                                                             # and those that look for words not sent

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """An attach: a silence, its first screen, then what it is given; anything else as the other scene's."""
        if "attach" not in argv:                                             # a start, a person's shell
            return await super().open(argv, cwd, env, cols, rows)            # its line and a wait for Enter; `cat -v`
        line = f"stty raw -echo; sleep {HOLD_S}; printf '{FIRST}{argv[2]}\\r\\n'; exec cat -v"  # one session's
        SlowPty.shown.append((argv[2], self))                                # a restart ends it
        await Pty.open(self, ("sh", "-c", line), str(self._root), env, cols, rows)


def prepare(adapters, root: Path) -> None:
    """The two rows, the folder on the fake disk, the pty above, a restart in two reads, a read every second."""
    cli = adapters.cli                                                       # the app's `claude`
    cli.entries = [{**started(8, FOLDER), "name": "made-up first"}, {**started(9, FOLDER), "name": "made-up second"}]
    cli.launched = 0                                                         # launches so far
    read, ran = cli.list_raw, cli.respawn                                    # the fake's own
    owed: dict[str, int] = {}                                                # a restarted session → its next process

    async def list_raw(cwd: str) -> list[dict]:
        """The list; a session just restarted is there once with no process, then with its new one."""
        said = await read(cwd)                                               # copies, as it stands
        for entry in cli.entries:                                            # its next process, from the next read on
            entry["pid"] = owed.pop(entry["id"], entry["pid"])
        return said                                                          # as this one found it

    async def respawn(session: str, cwd: str):
        """The old process ends, and the terminal that showed it; the new one is not listed yet."""
        entry = next(entry for entry in cli.entries if entry["id"] == session)  # the one restarted
        owed[session], entry["pid"] = entry["pid"] + 100, None               # gone, and what comes
        for one in [one for key, one in SlowPty.shown if key == session and not one._exited.is_set()]:  # a look is over
            os.kill(one.pid, signal.SIGTERM)                                 # wherever it is shown
        await asyncio.sleep(0.3)                                             # its end is seen before the command's
        return await ran(session, cwd)                                       # recorded with its line

    cli.list_raw, cli.respawn = list_raw, respawn                            # this scene's `claude` only
    adapters.fs.add_dir(FOLDER)                                              # a start's folder, a shell's
    adapters.new_pty = lambda: SlowPty(root, cli)                            # the lines above
    adapters.store.settings = {"poll_visible_s": 1.0}                        # a push every second

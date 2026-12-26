"""`--scene tests.fakes.clis.two_sources`, with the scene that gives Claude Code's rows: a second coding CLI beside
Claude Code, one with nothing behind it (`tests/fakes/source`). It can stop and restart a session and take one up
again, and nothing else the page draws. It lists two sessions in `THERE`: `HELD_BACK`, in the background with a
process, and `OUTSIDE`, open in another terminal. Its pane runs the fake app's own stand-in. Every name is made up.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

import ade.launcher as launcher                                              # where the sources are built
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.source import BACKGROUND, LINE, RESTART, STOP, Capabilities, full_key  # what it offers; its rows' keys
from tests.fakes.source import FakeSource                                    # the CLI with nothing behind it

OTHER, LABEL, THERE = "made-up", "Made-up CLI", "/home/user/other"           # its id and its name; its sessions' folder
T = 1794970000000                                                            # a made-up start, milliseconds
HELD_BACK = full_key(OTHER, "0000b0d1")                                      # its background row's key, in the app
OUTSIDE = full_key(OTHER, "sid:00000000-0000-4000-8000-0000000b0d02")        # and the other's
CAN = Capabilities(LINE, resume=(BACKGROUND,), acts=frozenset({STOP, RESTART}))  # all it can do
ENTRIES = ({"id": "0000b0d1", "pid": 7401, "cwd": THERE, "kind": "background", "startedAt": T + 2000, "state": "done",
            "status": "idle", "sessionId": "00000000-0000-4000-8000-0000000b0d01", "name": "made-up other session"},
           {"pid": 7402, "cwd": THERE, "kind": "interactive", "startedAt": T + 1000, "status": "idle",
            "sessionId": "00000000-0000-4000-8000-0000000b0d02", "name": "made-up other terminal"})  # its list


def prepare(adapters, root: Path) -> None:
    """The second source, built with the first one, and its folder on the fake disk."""
    other, alone = FakeSource(OTHER, CAN), launcher.built                    # its rows; how the one source is built
    other.rows = tuple(row_from_entry(entry) for entry in ENTRIES)           # as it lists them
    launcher.built = lambda *given: {**alone(*given), OTHER: other}          # both, the default one first
    adapters.fs.add_dir(THERE)                                               # the folder exists

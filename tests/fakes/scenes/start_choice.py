"""The scene `start_choice` (`--scene start_choice`, a start's model and effort): a person's start from the panel
that works on the fake app, which is another process, so that a check reads what the launch ran (its flags, or none)
from the pane itself.

- The fixture's folder `/home/user/project-1` is on the fake disk (a start's folder is resolved there).
- A launch (`claude --bg …` in the pane's pty) prints its own line, redacted as the log writes it (the prompt is
  `<prompt>`), then waits for one line typed in the pane (Enter) and ends with code 0: a check reads the line with
  `window.__ade.screen()` while it waits, and no wait on the clock decides anything.
- Each launch makes the scene's `claude` list one new background session, with a process, in the launch's folder,
  from the next read on: the start then «works» (code 0 and one new row), is selected and attached (`cat -v`).

Every name and id is made up; nothing else changes.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.adapters.pty_bridge import Pty                                      # the real pty adapter
from ade.model.command_line import CommandLine                               # the redacted line
from tests.fakes.app import CatPty                                           # the app's own stand-ins

FOLDER = "/home/user/project-1"                                              # the fixture's sessions' folder
WAITS = 'printf "%s\\r\\n" "$1"; read -r answer'                             # the line, then one line typed


def started(n: int, cwd: str) -> dict:
    """The background entry the n-th launch gives, in the recorded shape, with a process."""
    return {"pid": 7100 + n, "id": f"{0xc0 + n:08x}", "cwd": cwd, "kind": "background",  # a live session
            "startedAt": 1794700000000 + n, "sessionId": f"00000000-0000-4000-8000-{0xc000 + n:012x}",
            "name": f"made-up started session {n}", "status": "idle", "state": "done"}  # waiting for its first prompt


class ChoicePty(CatPty):
    """The pane's pty: a launch prints its line, waits for Enter and lists its session; anything else is `cat -v`."""

    def __init__(self, root: Path, cli):
        """`cli` is the scene's `claude`, whose list a launch adds to."""
        super().__init__(root)                                               # the app's stand-ins
        self._cli = cli                                                      # the fake list

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """A launch: its redacted line printed in the pane, then a wait for one typed line; its entry listed."""
        if "--bg" not in argv:                                               # an attach: `cat -v`
            return await super().open(argv, cwd, env, cols, rows)           # the app's own
        shown = " ".join(CommandLine(tuple(argv), cwd).redacted())           # as the log writes it
        self._cli.launched += 1                                              # one more launch
        self._cli.entries = [*self._cli.entries, started(self._cli.launched, cwd)]  # listed from the next read
        await Pty.open(self, ("sh", "-c", WAITS, "sh", shown), str(self._root), env, cols, rows)  # the line, a wait


def prepare(adapters, root: Path) -> None:
    """The folder on the fake disk; the pty above over the app's `claude`."""
    adapters.fs.add_dir(FOLDER)                                              # a start's folder is resolved there
    adapters.cli.launched = 0                                                # launches so far
    adapters.new_pty = lambda: ChoicePty(root, adapters.cli)                 # the pane's pty

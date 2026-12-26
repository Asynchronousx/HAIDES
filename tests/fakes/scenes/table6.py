"""The scene `table6` (`--scene table6`): six folders sessions run in, one session each, all of
which New session's list of folders shows (no `… n more`). The folders are on the fake disk
under the fake app's home. Every name and path is made up. Nothing else changes.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from tests.fakes.scenes.field import HOME, entries                           # the home; the rows' shape

FOLDERS = tuple(f"{HOME}/six/made-up-{n}" for n in range(1, 7))             # six folders


def prepare(adapters, root: Path) -> None:
    """The six folders on the fake disk; one session listed in each."""
    for cwd in FOLDERS:                                                      # each folder
        adapters.fs.add_dir(cwd)                                             # in memory, its parents too
    adapters.cli.entries = entries(tuple((cwd, (n,)) for n, cwd in enumerate(FOLDERS, 1)))  # one session each

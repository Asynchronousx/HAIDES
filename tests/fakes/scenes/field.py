"""The scene `field` (`--scene field`): the field in New session's list of folders as a
shell's line, on made-up folders under the fake app's home `/home/user`, as the task's table of the field writes them.

- Seven sessions, none running, in four folders: `~/code/billing` (three, one of them the latest start of all),
  `~/old-docs/notes` (two), `~/code/shop-app` (one, started after the next one), `~/work/billing-docs` (one). The
  folders sessions run in are therefore, in the field's one order (the most sessions, then the latest start, then the
  path): `~/code/billing`, `~/old-docs/notes`, `~/code/shop-app`, `~/work/billing-docs`.
- On the fake disk, under the home: `code/` (`billing`, `billing-old`, `Docs-site`, `shop-app`), `Documents/`
  (`Notebooks`, `notes`), `Downloads/`, `old-docs/` (`notes`), `tmp-a/`, `tmp-b/`, `work/` (`billing-docs`), `eight/`
  (eight folders) and `nine/` (nine folders), and a file beside them that the field must never name.

No folder dialog: no browse control. Every name and path is made up. Nothing else changes.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

HOME = "/home/user"                                                          # the fake app's home (FIXTURE_HOME)
USED = ((f"{HOME}/work/billing-docs", (1,)), (f"{HOME}/code/shop-app", (2,)), (f"{HOME}/old-docs/notes", (3, 4)),
        (f"{HOME}/code/billing", (5, 6, 7)))                                 # (folder, its sessions' starts, seconds)
EIGHT = tuple(f"eight/made-up-{n}" for n in range(1, 9))                     # eight folders: the list fits
NINE = tuple(f"nine/made-up-{n}" for n in range(1, 10))                      # nine: the list says `… 1 more`
DISK = ("code/billing", "code/billing-old", "code/Docs-site", "code/shop-app", "Documents/Notebooks",
        "Documents/notes", "Downloads", "old-docs/notes", "tmp-a", "tmp-b", "work/billing-docs") + EIGHT + NINE
FILE = "made-up-file.txt"                                                    # a file beside them, never named
FIRST_START_MS = 1794950000000                                               # the first start, made up


def entries(used: tuple = USED) -> list[dict]:
    """The rows as `claude agents --json --all` lists them: background sessions, none with a process, one per
    start given, each started that many seconds after `FIRST_START_MS`."""
    out = []                                                                 # the entries
    for cwd, starts in used:                                                 # each folder
        for second in starts:                                                # each of its sessions
            n = len(out) + 1                                                 # a running number
            out.append({"id": f"{0x2c0 + n:08x}", "cwd": cwd, "kind": "background",
                        "startedAt": FIRST_START_MS + 1000 * second,         # when it started
                        "sessionId": f"00000000-0000-4000-8000-{0x2c0000 + n:012x}",
                        "name": f"made-up field task {n}", "state": "done"})  # ended, its conversation kept
    return out                                                               # in the order given


def prepare(adapters, root: Path) -> None:
    """The folders and the file on the fake disk, under the home; the sessions listed."""
    for rel in DISK:                                                         # each folder, its parents too
        adapters.fs.add_dir(f"{HOME}/{rel}")                                 # in memory
    adapters.fs.add_file(f"{HOME}/{FILE}", "made-up\n")                      # a file: never named
    adapters.cli.entries = entries()                                         # what the next read of the list says

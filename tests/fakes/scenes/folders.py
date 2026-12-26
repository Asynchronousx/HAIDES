"""The scene `folders` (`--scene folders`): made-up folders under the
fake app's home `/home/user`, for New session.

- On the fake disk: `ab`, `alpha`, `alpine`, `beta` (with `inner` under it), `Gamma`, a hidden `.hidden-one`, and a
  file `a-file.txt` that the list must never name.
- Fifteen folders that sessions run in, under `~/work/` (twenty rows, none running: more than the
  list of them shows): two names that differ by case only (`notes`, `Notes`), two that share only a middle part (`team-ledger-api`,
  `old-ledger-tools`), and one long folder, over ninety characters as shown. Each is on the fake disk too.
- A folder dialog (made up: no window): its first opening, held 1.5 s, chooses `~/work/zephyr`; the
  second is cancelled, the third and every later one fails; each held 0.6 s.

Every name and path is made up. Nothing else changes.
"""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.adapters.folder_dialog import COULD_NOT_OPEN                        # a failed opening's words

HOME = "/home/user"                                                          # the fake app's home
FOLDERS = ("ab", "alpha", "alpine", "beta/inner", "Gamma", ".hidden-one")    # made up
FILE = "a-file.txt"                                                          # a file beside them, never listed
WORK = f"{HOME}/work"                                                        # where the sessions run
LONG = (f"{WORK}/a-made-up-folder-with-a-rather-long-name/holding-another-long-segment-below-it/"
        "and-the-session-folder-at-the-end")                                 # over ninety characters as shown
SESSIONS = ((f"{WORK}/billing", 3), (f"{WORK}/shop-api", 3), (f"{WORK}/docs-site", 2), (f"{WORK}/notes", 1),
            (f"{WORK}/Notes", 1), (f"{WORK}/team-ledger-api", 1), (f"{WORK}/old-ledger-tools", 1),
            (f"{WORK}/kiln", 1), (f"{WORK}/orbit", 1), (f"{WORK}/quill", 1), (f"{WORK}/relay", 1),
            (f"{WORK}/sprout", 1), (f"{WORK}/tundra", 1), (f"{WORK}/zephyr", 1), (LONG, 1))  # (folder, sessions)


def entries() -> list[dict]:
    """The rows as `claude agents --json --all` lists them: background sessions, none with a process."""
    out, n = [], 0                                                           # the entries; a running number
    for cwd, count in SESSIONS:                                              # each folder
        for _ in range(count):                                               # its sessions
            n += 1                                                           # the next one
            out.append({"id": f"{0xf0 + n:08x}", "cwd": cwd, "kind": "background", "startedAt": 1794600000000 + n,
                        "sessionId": f"00000000-0000-4000-8000-{0xf0000 + n:012x}", "name": f"made-up folder task {n}",
                        "state": "done"})                                    # ended, its conversation kept
    return out                                                               # twenty


def prepare(adapters, root: Path) -> None:
    """The folders and the file on the fake disk, under the home; the sessions' folders listed and on the disk."""
    for rel in FOLDERS:                                                      # each folder, its parents too
        adapters.fs.add_dir(f"{HOME}/{rel}")                                 # in memory
    adapters.fs.add_file(f"{HOME}/{FILE}", "made-up\n")                      # a file: never named
    for cwd, _count in SESSIONS:                                             # each session's folder
        adapters.fs.add_dir(cwd)                                             # on the disk
    adapters.cli.entries = entries()                                         # what the next read of the list says
    adapters.dialog.present = True                                           # the start's check finds one
    adapters.dialog.outcomes = [(1.5, f"{WORK}/zephyr", None), (0.6, None, None), (0.6, None, COULD_NOT_OPEN)]

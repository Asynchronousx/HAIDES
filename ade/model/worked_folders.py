"""Which folders a session's worked paths are looked for checkouts in, and which checkouts the Files switch lists.
Pure: path arithmetic only; `usecases.worked_folders` follows links and finds the checkouts before `keep` is asked.

A worked path's folder is its parent, `..` folded; compared whole segment by segment (`model.paths.is_inside`), so
`/u/p-10` is never under `/u/p-1`. The temporary folders hold scratch files (a session's plan, its scratchpad) and
are never offered; `ignored` is Claude Code's own `<config>/projects` (transcripts and auto-memory), never the whole
config folder, which may hold repositories. Where the temporary folders are reached through links (the second system),
`ignored` holds them as the disk gives them too (`usecases.worked_folders`).
"""
from __future__ import annotations

from typing import Iterable, Mapping, Sequence                               # paths; a table by system; folders

from ade.model.hostile_path import barred                                    # what never reaches the disk
from ade.model.path_form import LINUX, MACOS, WINDOWS, is_absolute, same, settled, split  # a path's written forms
from ade.model.paths import is_inside                                        # whole segments, `..` folded

TEMP_FOLDERS = ("/tmp", "/var/tmp", "/dev/shm")                              # scratch files only, never a checkout offered
SCRATCH_FOLDERS: Mapping[str, tuple[str, ...]] = {                           # the same by system, as written there
    LINUX: TEMP_FOLDERS, MACOS: ("/tmp", "/var/tmp", "/var/folders"),        # each account's own is in the last
    WINDOWS: ()}                                                             # one an account: its environment names it
WORKED_FOLDERS_MAX = 5                                                       # the folders listed at most (the list shows eight)


def candidates(paths: Iterable[str], ignored: Sequence[str], host: str = LINUX) -> tuple[str, ...]:
    """The distinct folders of the absolute `paths`, `..` folded, in order of first path, without a folder at or
    under one of the system's `SCRATCH_FOLDERS` or of `ignored`; a relative or empty path gives none, nor does a text
    that must not be looked up (`hostile_path.barred`: a transcript may name another machine). `host`: whose paths these
    are."""
    out: dict[str, None] = {}                                                # ordered, each folder once
    never = (*SCRATCH_FOLDERS[host], *ignored)                               # scratch files, and transcripts
    for path in paths:                                                       # each worked path
        if not isinstance(path, str) or not is_absolute(path, host) or "\0" in path:  # only absolute paths compare
            continue                                                         # no folder
        if barred(path, host):                                               # its folder would be asked of the disk
            continue                                                         # never
        folder = split(settled(path, host), host)[0]                         # its parent, `..` folded
        if not any(is_inside(base, folder, host) for base in never):         # not scratch, not transcripts
            out.setdefault(folder, None)                                     # kept at its first path
    return tuple(out)                                                        # in order


def keep(tops: Iterable[str], own_root: str, trees: Sequence[str], host: str = LINUX) -> tuple[str, ...]:
    """The checkouts listed, from the tops found in order: each once, never the session's own (`own_root`) nor one
    of its repository's worktrees (`trees`); one nested in the start folder is listed. At most `WORKED_FOLDERS_MAX`,
    the first found first."""
    out: dict[str, None] = {}                                                # ordered, each top once
    for top in tops:                                                         # in order of first work
        if not any(same(top, known, host) for known in (own_root, *trees, *out)):  # another checkout, not kept yet
            out[top] = None                                                  # kept once
    return tuple(out)[:WORKED_FOLDERS_MAX]                                   # the first five

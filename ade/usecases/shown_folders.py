"""How each folder of the list is shown to the person (`~/…`), learnt once per path: `Sessions` keeps the table and
the two homes, and hands every read's rows here. Split from `usecases/sessions`, which reads the list.

Against the two homes as written, else against them once that folder is resolved on disk (a folder written through
a link); a folder under no home is shown as written. Never a resolve per row per poll.
"""
from __future__ import annotations

from typing import Sequence                                                  # the rows of a read

from ade.adapters.env import Env                                             # the home, as the environment gives it
from ade.adapters.fs_reader import FsReader                                  # a folder, resolved on disk
from ade.model.path_form import LINUX, inner                                 # a path's written forms
from ade.model.session import Row, shown_path                                # a session; a folder as `~/…`


async def learn_shown(fs: FsReader, env: Env, homes: tuple[str, ...] | None, shown: dict[str, str],
                      rows: Sequence[Row], host: str = LINUX) -> tuple[str, ...]:
    """Write into `shown` (folder → as the person reads it, kept for the backend's life) each folder of `rows` not
    learnt before (`model.session.shown_path`). `homes` None (the first poll): the home as the environment gives it
    and resolved, once each. `host`: whose paths these are. Returns the homes, for the caller to keep."""
    if homes is None:                                                        # the first poll: the home, once
        given = inner(str(env.home()), host)                                 # as the environment gives it
        homes = tuple(dict.fromkeys((given, await resolved(fs, given))))     # and resolved, once each
    for cwd in dict.fromkeys(row.cwd for row in rows):                       # each folder of this read, once
        if cwd in shown:                                                     # learnt by an earlier poll
            continue                                                         # never asked again
        seen = shown_path(cwd, homes, host)                                  # as written
        if seen == cwd:                                                      # under no home as written
            real = await resolved(fs, cwd)                                   # the link followed, this once
            through = shown_path(real, homes, host)                          # under a home once resolved?
            seen = through if through != real else cwd                       # `~/…`, or the folder as written
        shown[cwd] = seen                                                    # kept per path
    return homes                                                             # the two homes, kept by the caller


async def resolved(fs: FsReader, path: str) -> str:
    """`path` with its links followed on disk, or `path` itself when it cannot be (gone, unreadable)."""
    try:
        return await fs.resolve(path)                                        # the adapter's `realpath`
    except OSError:                                                          # no such folder, a loop of links
        return path                                                          # shown as written

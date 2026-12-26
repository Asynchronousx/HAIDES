"""Where a CLI keeps one of its sessions (`model/cli_carry`), found by the file's name below its account's folder.
Nothing of the file is opened or read here.
"""
from __future__ import annotations

import asyncio                                                               # the disk off the loop
import glob                                                                  # any name in a folder; a name as it is
import os                                                                    # what a path is

ID = "{id}"                                                                  # the session's place in the path


async def found_file(folder: str, path: str, id: str) -> str | None:
    """The whole path of the regular file `path` below `folder`, `*` standing for any name and `{id}` for `id`; the one
    written last when there are several. None: there is none, or it cannot be looked for."""
    return await asyncio.to_thread(_found, folder, path, id) if os.path.isabs(folder) and id else None


def _found(folder: str, path: str, id: str) -> str | None:
    """`found_file`, in a worker thread."""
    wanted = os.path.join(glob.escape(folder), path.replace(ID, glob.escape(id)))  # only the file's own `*` are any
    there = []                                                               # those of that name, each with its hour
    for one in glob.iglob(wanted):                                           # never deeper than the path says
        try:
            if os.path.isfile(one):                                          # a folder of that name is none
                there.append((os.stat(one).st_mtime_ns, one))                # as it is now
        except OSError:                                                      # it went, or nobody may look
            continue
    return max(there)[1] if there else None                                  # the last one written

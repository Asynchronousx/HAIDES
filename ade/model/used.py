"""The folders sessions run in, as the «another folder» field offers them (in the person's words:
«an auto completion of the most used path, just like we do in our zsh terminal»). Pure: built from the
rows of the last poll, nothing is read, so a used folder is offered whether or not it is still on disk (a start in
one that is gone is answered as any start is).

Their one order, the field's everywhere (an empty field's list, a bare name's matches, a path's best match): the most
sessions first, then the latest start, then the path. What New session shows before anything is typed goes by the
latest start alone (`model.session.known_folders`).
"""
from __future__ import annotations

from dataclasses import dataclass                                            # a used folder, frozen
from typing import Mapping, Sequence                                         # the rows; how each folder reads

from ade.model.session import Row                                            # a session as the list shows it


@dataclass(frozen=True)
class UsedFolder:
    """A folder a listed session runs or ran in."""
    path: str                                                                # as the list gives it (absolute)
    shown: str                                                               # as the list writes it (`~/…` under the home)
    sessions: int                                                            # how many listed sessions run in it
    latest: int                                                              # the latest of their starts (`startedAt`, ms)


def _order(folder: UsedFolder) -> tuple[int, int, str]:
    """The one order: the most sessions, then the latest start, then the path."""
    return -folder.sessions, -folder.latest, folder.path                      # ascending on this key


def used_folders(rows: Sequence[Row], shown: Mapping[str, str]) -> tuple[UsedFolder, ...]:
    """Every folder of `rows` (`Row.cwd`), each once, with how many rows run in it and their latest `started_at`,
    written as `shown` maps it (the folder itself when it is not there), in the one order (`_order`)."""
    counts: dict[str, int] = {}                                              # folder → rows in it
    latest: dict[str, int] = {}                                              # folder → its latest start
    for row in rows:                                                         # every listed session
        counts[row.cwd] = counts.get(row.cwd, 0) + 1                         # counted in its folder
        latest[row.cwd] = max(latest.get(row.cwd, row.started_at), row.started_at)  # the newest start kept
    folders = (UsedFolder(path, shown.get(path, path), counts[path], latest[path]) for path in counts)  # one each
    return tuple(sorted(folders, key=_order))                                # in the one order

"""What the tests of two sources share: the rig of `tests/usecases/rig.py` with a second source beside Claude Code, one
with no CLI behind it (`tests/fakes/source`), that lists its own sessions. The sessions of both may bear the same short
id and the same conversation, as when a person copied one account's folder to make another's.
"""
from __future__ import annotations

from pathlib import Path                                                     # the test's folder

from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.session import Row                                            # a session
from ade.model.source import (BACKGROUND, DELETE, LINE, LOGS, RESTART, STOP, Capabilities, full_key,  # what one offers
                              own_row)                                       # a row's key, there
from tests.fakes.source import FakeConversations, FakeSource                 # the second source; its history
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring over the fakes

OTHER, A, B = "made-up", "0000000a", "0000000b"                              # its id; two short ids both may use
HERE, THERE = "/home/user/project-1", "/home/user/project-2"                 # the folder of each one's sessions
ALL = Capabilities(LINE, resume=(BACKGROUND,), acts=frozenset({STOP, RESTART, DELETE, LOGS}), trust=True)
APPROVAL = {"state": "blocked", "status": "waiting", "waitingFor": "permission prompt"}  # «needs approval»
WORKING = {"state": "working", "status": "busy"}                             # «working»
YOUR_TURN = {"state": "done", "status": "idle"}                              # «your turn»


def its(key: str) -> str:
    """The key the app holds the second source's row `key` under."""
    return full_key(OTHER, key)                                              # with its source's id


def there(id: str, **fields) -> Row:
    """A session of the second source, as it lists it: under its own key."""
    return own_row(row_from_entry(entry(id, cwd=fields.pop("cwd", THERE), **fields)))  # the shape of any other


def elsewhere(**fields) -> Row:
    """A session of the second source open in another terminal, as it lists it."""
    return own_row(row_from_entry(interactive(cwd=fields.pop("cwd", THERE), **fields)))  # no short id, a process


class Listed:
    """The second source's list as the fake hang-up knows one: an entry leaves it with its process."""

    def __init__(self, source: FakeSource):
        """Over `source.rows`."""
        self._source = source                                                # who lists them

    @property
    def entries(self) -> "list[dict]":
        """Each row, by its process."""
        return [{"pid": row.pid, "row": row} for row in self._source.rows]   # as the hang-up reads an entry

    @entries.setter
    def entries(self, left: "list[dict]") -> None:
        """What is left once a process ended."""
        self._source.rows = tuple(entry["row"] for entry in left)            # listed from the next read on


def beside(rig: Rig, *rows: Row, can: Capabilities = ALL, past: "FakeConversations | None" = None) -> FakeSource:
    """A second source in `rig`, that lists `rows` and keeps its history in `past` (None: it has none): any rig,
    whatever it was built with."""
    other = FakeSource(OTHER, can, past)                                     # its own list
    other.rows = rows                                                        # what its next read gives
    rig.backend.sources.add(other)                                           # beside the default one
    return other                                                             # for the case


def both(tmp_path: Path, here: "list[dict]", *rows: Row, can: Capabilities = ALL,
         past: "FakeConversations | None" = None, **kept) -> "tuple[Rig, FakeSource]":
    """The backend with Claude Code listing `here` and a second source listing `rows`; nothing read yet."""
    rig = Rig(tmp_path, here, **kept)                                        # Claude Code's list
    return rig, beside(rig, *rows, can=can, past=past)                       # and the other's


async def read(rig: Rig) -> None:
    """One read of each list, Claude Code's first."""
    await rig.sessions.poll_once()                                           # the default one
    await rig.sessions.poll_once(its(A))                                     # the other


def drawn(rig: Rig) -> list[str]:
    """The keys of the rows a page draws, in order."""
    return [row["key"] for row in rig.hub.state()["rows"]]                   # as pushed

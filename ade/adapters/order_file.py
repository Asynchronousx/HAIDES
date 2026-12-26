"""What the record keeps beside itself: `order.json` in the app's data folder, beside `record.json`,
`{"version": 1, "places": {<sessionId>: <number>}}`: the number of each conversation that a hand gave one
(`model.order`, milliseconds), and, only where there are any, `"own_trees": [<sessionId or row key>…]`: the sessions that
were started to work in a Git worktree of their own (`model.own_tree`), `"outside"`, such a list: those begun outside
HAIDES (`model.begun`), and `"came_with": {<sessionId>: [<conversation>,
<path>]}`: what a session came with from another account, while nothing was sent in it since (`model.went.Origin`);
`"came": [<sessionId>…]`: those that came from another account and had no turn since. Nothing else is written; a
`"went": {<sessionId>: <account>}` of an earlier build is read, and stands in a file of its own from then on
(`adapters.away_file`). Another source's is
`order-<source id>.json`, beside its own record (`model.source.file_of`); the numbers of all of them are of one scale,
so that one list is put together from them.

A file of its own because the public builds before it (0.1) must be able to start on the same folder: they set a
`record.json` with a key they do not know aside, whole (every session would leave the list), and drop such a key of
`layout.json` at their first save. This file they never look at: going back to one shows the list by the sessions'
starts, and coming forward again finds the order.

Read beside `record.json` and written after it by `adapters.record_store`, the one module that writes either, and only
when what it holds changed: a list nobody put in order, with no such session, has no such file. A file that cannot be
read gives nothing and says why: the order is lost, never the list.
"""
from __future__ import annotations

import json                                                                  # the file is JSON
import math                                                                  # a finite number
from pathlib import Path                                                     # the file
from typing import NamedTuple                                                # what it holds

from ade.model.went import Origin                                            # what a session came with

ORDER_FILE, ORDER_VERSION = "order.json", 1                                  # its name; its shape's number
_BOUND = 1024 * 1024                                                         # 1 MiB: a real file is some 60 bytes for
                                                                             # each row moved; a larger one is damage


class Beside(NamedTuple):
    """What the file holds."""
    places: dict[str, float]                                                 # each conversation's number, by hand
    own_trees: frozenset[str] = frozenset()                                  # those started to have a worktree
    origins: dict[str, Origin] = {}                                          # what those that came lately came with
    went: dict[str, str] = {}                                                # the account each goes on with
    came: frozenset[str] = frozenset()                                       # came as themselves, no turn since
    outside: frozenset[str] = frozenset()                                    # those begun outside HAIDES


NOTHING = Beside({})                                                         # there is no file, or it cannot be read


def read_order(path: Path) -> tuple[Beside, str | None]:
    """In a worker thread: what the file holds, and None; nothing when there is no file; nothing and why, naming the
    file, when it cannot be read or holds another shape (a key beside those is let be: a later build's)."""
    try:
        with path.open("rb") as handle:                                      # bytes: the bound comes before the text
            raw = handle.read(_BOUND + 1)                                    # one byte past it tells it apart
        data = json.loads(raw.decode("utf-8")) if len(raw) <= _BOUND else None  # a larger one: another shape
    except FileNotFoundError:                                                # nothing was ever put in order
        return NOTHING, None                                                 # every row at its own start's place
    except (OSError, ValueError, RecursionError) as error:                   # unreadable, not text, not JSON, too deep
        return NOTHING, f"{path}: cannot be read: {error}"                   # named
    if not isinstance(data, dict) or not _is_first(data.get("version")) or not isinstance(data.get("places"), dict):
        return NOTHING, f"{path}: an object of version {ORDER_VERSION} and places is expected"  # named
    places = {name: _number(value) for name, value in data["places"].items()}  # by conversation
    if not all(name and value is not None for name, value in places.items()):  # one is not a number
        return NOTHING, f"{path}: places holds a value that is not a number"  # the whole file is let be
    trees, outside = data.get("own_trees", []), data.get("outside", [])      # left out: there are none
    for key, names in (("own_trees", trees), ("outside", outside)):          # names, none empty
        if not isinstance(names, list) or not all(isinstance(name, str) and name for name in names):
            return NOTHING, f"{path}: {key} holds a value that is not a name"  # the whole file is let be
    came = data.get("came_with", {})                                         # left out: none did
    if not isinstance(came, dict) or not all(isinstance(pair, list) and len(pair) == 2 and all(
            isinstance(one, str) and one for one in pair) for pair in came.values()):  # two names each
        return NOTHING, f"{path}: came_with holds a value that is not a conversation and its file"  # let be
    went, waits = data.get("went", {}), data.get("came", [])                 # left out: none moved
    if not isinstance(went, dict) or not isinstance(waits, list) or not all(isinstance(one, str) for one in
                                                                            (*went.values(), *waits)):
        return NOTHING, f"{path}: went or came holds a value that is not a name"  # let be
    origins = {name: Origin(*pair) for name, pair in came.items()}
    return Beside(places, frozenset(trees), origins, went, frozenset(waits), frozenset(outside)), None  # as kept


def order_text(holds: Beside) -> str:
    """The file's text: its version, one conversation a line, and the sessions of a worktree where there are any."""
    came = {"came_with": {name: [one.conversation, one.file] for name, one in holds.origins.items()},
            "went": dict(holds.went), "came": sorted(holds.came),            # each only where there is one: else the
            "own_trees": sorted(holds.own_trees), "outside": sorted(holds.outside)}  # file is as it was
    moved = {name: one for name, one in came.items() if one}
    whole = {"version": ORDER_VERSION, "places": holds.places, **moved}
    return json.dumps(whole, indent=1, sort_keys=True) + "\n"


def _is_first(version: object) -> bool:
    """Whether the file is of this shape: the number 1 (`True` is 1 in Python)."""
    return version == ORDER_VERSION and not isinstance(version, bool)        # another build's shape is not read


def _number(value: object) -> float | None:
    """A finite number as a float; None for anything else (a boolean, a text, one past a float's range)."""
    try:
        number = float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else math.nan
    except OverflowError:                                                    # a whole number of hundreds of digits
        return None                                                          # not one of ours
    return number if math.isfinite(number) else None                         # `Infinity` and `NaN` parse too

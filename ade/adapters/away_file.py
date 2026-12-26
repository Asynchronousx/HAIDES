"""The conversations of one account that went on with another account of its CLI (`model/went`), kept in a file of their
own: `away.json` beside `record.json`, `{"version": 1, "entries": {<sessionId>: {<the record's fields>, "went":
<account>}}}`; another source's is `away-<source id>.json`.

Not in the record, for the public builds before this one (0.1) start on the same folder. They know an entry of the
record as open, lost or hidden, and a hidden one is brought back from their History: the conversation would then have a
second program, while it runs in the other account. This file they never look at: such a session is not theirs to offer.

An entry is in one of the two files. While one comes back both hold it for a moment, and it stands in `"back"` here:
the record's is then the one that counts, and this one only if the app ended before the record was written.

Read and written by `adapters.record_store`, the one module that writes either. A file that cannot be read is set aside
under its name and a stamp, as the record is, and says why.
"""
from __future__ import annotations

import json                                                                  # the file
from dataclasses import replace                                              # an entry with its account
from pathlib import Path                                                     # where it is
from typing import Callable, Mapping, NamedTuple                             # the shapes

from ade.model.record import HIDDEN, Entry                                   # what is kept

AWAY_FILE, AWAY_VERSION = "away.json", 1                                     # its name; its shape


class Away(NamedTuple):
    """What the file holds."""
    entries: Mapping[str, Entry]                                             # conversation → its entry, `went` in it
    back: frozenset[str] = frozenset()                                       # those that were coming back


NONE = Away({})                                                              # no file


def away_of(entries: Mapping[str, Entry]) -> Away:
    """Those of a record's entries that belong here."""
    return Away({sid: one for sid, one in entries.items() if one.went is not None})


def read_away(path: Path, checked: Callable[[str, object, Path], Entry]) -> Away:
    """In a worker thread: what the file holds, nothing when there is none; `ValueError`, naming the file, when it
    cannot be read or has another shape. `checked` reads one entry of the record's fields."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return NONE                                                          # none went on
    except (OSError, ValueError, RecursionError) as error:
        raise ValueError(f"{path}: cannot be read: {error}") from error
    if not isinstance(data, dict) or data.get("version") != AWAY_VERSION or not isinstance(data.get("entries"), dict):
        raise ValueError(f"{path}: an object of version {AWAY_VERSION} and entries is expected")
    entries, back = {}, data.get("back", [])
    for sid, one in data["entries"].items():                                 # each
        went = one.get("went") if isinstance(one, dict) else None            # its account
        if not isinstance(went, str):                                        # "" is the default one's id
            raise ValueError(f"{path}: {sid!r} went on nowhere")
        fields = {name: value for name, value in one.items() if name != "went"}  # the record's
        entries[sid] = replace(checked(sid, fields, path), went=went, state=HIDDEN)
    if not isinstance(back, list) or not all(isinstance(sid, str) for sid in back):
        raise ValueError(f"{path}: back holds a value that is not a conversation")
    return Away(entries, frozenset(back))


def together(entries: Mapping[str, Entry], away: Away) -> dict[str, Entry]:
    """The record's entries and these. One that both hold went on (an older build may have written it down anew), but
    for one that was coming back."""
    return {**entries, **{sid: one for sid, one in away.entries.items() if sid not in entries or sid not in away.back}}


def away_text(holds: Away, fields: Callable[[Entry], dict[str, object]]) -> str:
    """The file's text; `fields` writes one entry as the record does."""
    entries = {sid: {**fields(one), "went": one.went} for sid, one in holds.entries.items()}
    back = {"back": sorted(holds.back)} if holds.back else {}                # only for the moment that it lasts
    return json.dumps({"version": AWAY_VERSION, "entries": entries, **back}, indent=1, sort_keys=True) + "\n"

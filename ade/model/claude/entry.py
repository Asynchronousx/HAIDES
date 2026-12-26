"""One entry of `claude agents --json --all` → a row of the session list. Pure.

The raw `state`, `status` and `waitingFor` stay on the row beside the whole entry as Claude Code wrote it:
session data comes from a research preview, so nothing is thrown away and a changed shape is an error with a type.
"""
from __future__ import annotations

from typing import Mapping                                                   # an entry

from ade.model.path_form import LINUX, inner                                 # a path's written forms
from ade.model.row import KINDS, STATES, EntryShapeError, Row                # the row; what a changed shape raises


def _field(entry: Mapping[str, object], key: str, kind: type, required: bool) -> object:
    """One field of the entry: its value; None when it is absent or null and not required. A required field that
    is missing, or any field of another type, raises `EntryShapeError` with the whole entry (never a default)."""
    value = entry.get(key)                                                   # absent and null read alike
    if value is None:                                                        # not there
        if required:                                                         # a field the shape promises
            raise EntryShapeError(f"{key} is missing", entry)                # a changed shape, shown raw
        return None                                                          # an optional field left out
    if not isinstance(value, kind) or (kind is int and isinstance(value, bool)):  # `True` is an int in Python
        raise EntryShapeError(f"{key} is not a {kind.__name__}: {value!r}", entry)  # a changed shape
    if kind is str and value == "" and required:                             # an empty id or cwd names nothing
        raise EntryShapeError(f"{key} is empty", entry)                      # a changed shape
    return value                                                             # as written


def _kind_of(entry: Mapping[str, object]) -> str:
    """The entry's `kind`, checked to be one of `KINDS`: it decides whether the row may be acted on."""
    if not isinstance(entry, Mapping):                                       # a list, a string, a number
        raise EntryShapeError("the entry is not an object", entry)           # nothing can be read from it
    kind = _field(entry, "kind", str, True)                                  # always present
    if kind not in KINDS:                                                    # a kind this version does not know
        raise EntryShapeError(f"kind {kind!r} is not one of {KINDS}", entry)  # never read as either
    return kind                                                              # `background` or `interactive`


def row_key(entry: Mapping[str, object]) -> str:
    """The key a row keeps across polls: a background entry's `id`; an interactive one's `sessionId`, else its
    `pid`, prefixed `sid:` or `pid:` so that it cannot collide with a short id. An entry that gives none
    of them raises `EntryShapeError`."""
    if _kind_of(entry) == "background":                                      # a background session has an id
        return _field(entry, "id", str, True)                                # the short id `claude attach` takes
    session_id = _field(entry, "sessionId", str, False)                      # an interactive one: its conversation
    if session_id:                                                           # set, and not empty
        return f"sid:{session_id}"                                           # prefixed: never a short id
    pid = _field(entry, "pid", int, False)                                   # else its process
    if pid is not None:                                                      # the process lives
        return f"pid:{pid}"                                                  # prefixed: never a short id
    raise EntryShapeError("an interactive entry with neither sessionId nor pid", entry)  # nothing to key it by


def row_from_entry(entry: Mapping[str, object], host: str = LINUX) -> Row:
    """Parse one entry (always `cwd`, `kind`, `startedAt`; the rest by kind and state). Raises
    `EntryShapeError` when a field that is always present is missing or of another type. Enrichment
    (`has_prompt`, `counts`, `caller`, `layer`) is added later by `usecases.row_facts` with `dataclasses.replace`.

    A background entry always carries `id` and `state`. A `kind` or a `state` this version does not know raises
    too: both decide what the row shows and allows, so neither is ever read as a default. `status` and
    `waitingFor` are kept as written whatever their value (an unknown `waitingFor` reads «needs you»). `cwd` is read
    in the inner form of `host`'s paths (`model.path_form`); `raw` keeps it as written."""
    key, kind = row_key(entry), _kind_of(entry)                              # both check the entry's shape
    state = _field(entry, "state", str, kind == "background")                # required of a background entry
    if state is not None and state not in STATES:                            # a state this version does not know
        raise EntryShapeError(f"state {state!r} is not one of {STATES}", entry)  # never grouped by a guess
    return Row(key=key, kind=kind,                                           # the key and the kind, checked above
               cwd=inner(_field(entry, "cwd", str, True), host),             # always present
               started_at=_field(entry, "startedAt", int, True),             # always present, milliseconds
               id=_field(entry, "id", str, False),                           # background only
               session_id=_field(entry, "sessionId", str, False),            # when set
               name=_field(entry, "name", str, False),                       # when set
               pid=_field(entry, "pid", int, False),                         # while the process lives
               state=state,                                                  # raw
               status=_field(entry, "status", str, False),                   # raw
               waiting_for=_field(entry, "waitingFor", str, False),          # raw
               raw=dict(entry))                                              # the entry as written

"""The app's own record of its own sessions («Like an IDE»; in the person's words:
«The ADE should remember only the ADE states»). Pure.

The record is the set of the app's own conversations (`model/own` says when one becomes own): an entry exists exactly
when the conversation is own, keyed by its `sessionId`; the app no longer records what it merely sees listed. A row
that is own but names no conversation yet is held by its key (`Record.pending`) while a whole read lists it, moved to
an entry when its `sessionId` shows (an interactive row's key then changes from `pid:<pid>` to `sid:<sessionId>`: it
is followed by its pid), dropped at the first whole read that no longer lists it. Only own rows are seen
(`visible_rows`, `owns`). An entry holds what the list last said of the conversation's row (its short id, pid, kind,
name, folder), the start the row was placed by, the app's label (set by `rename`), when it was last listed, its
state, when the person pinned it (`pin`, `model.pin`), and its number in the list when a hand put it there (`move`,
`model.order`); nothing of the conversation's content. The pin and the number travel as the label does (an entry rebuilt
at a read keeps the three); the pin ends on every path to hidden, the number stays (a session restored stands where it
stood). A `/clear` or a `/branch` keeps the row: the row's new conversation takes the label (copied), the pin and the
number (moved) of the entry it continues (`continued`), and the entry left goes to the history as below.

- **open**: listed by the last whole read. A lost entry listed again (woken) is open again.
- **hidden**: an open entry the running app saw leave the list between two whole reads (an `/exit`, a closed terminal,
  a `/clear` or a branch that started a new conversation on the same row), an accepted delete, or the person's hide
  (`d`). Never drawn, counted or notified; the history. One the person hid while Claude Code lists it is
  `held`: kept hidden while listed (a stopped background session stays listed), its listed fields refreshed;
  a whole read that no longer lists it lets it go, and from then on it is hidden as any other: it reopens when listed
  again, and leaves the record 30 days after it was hidden. A held background entry that a whole read made after the
  hide listed stopped comes back, open, at the first read that lists it running again (resumed from Claude Code's
  agent view or another terminal); the hide's own stop never brings it back, its read may still list the old process.
- **lost**: an open entry the first whole read after the app started does not list: it was open when the app or the
  machine stopped. Drawn, asleep, at its place, while neither its conversation nor its last key is listed.

A read that is not whole (a failed list, a misshapen entry) changes nothing. A hidden entry leaves the record 30 days
after it was hidden; any entry not listed leaves when its conversation's file is gone, but only when the check vouches
for its folder (the record's own config folder, and a listed session's file found by the same check).
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # an entry; an entry changed
import unicodedata                                                           # a control character in a label
from datetime import datetime, timezone                                      # a stamp, from an instant given
from typing import Mapping, Sequence                                         # read-only inputs

from ade.model.own_tree import followed, named                               # a worktree's sessions, over a read
from ade.model.session import Row                                            # what a read gives, and what is drawn
from ade.model.went import Origin, as_left, still_came, went_on_elsewhere    # one that moved between two accounts

OPEN, LOST, HIDDEN = "open", "lost", "hidden"                                # an entry's three states
HIDDEN_KEPT_S = 30 * 24 * 3600                                               # a hidden entry's days in the record
LISTED_WRITE_S = 600.0                                                       # «last listed» alone: written this often
HISTORY_SHOWN = 50                                                           # the history's last hidden
LABEL_MAX = 80                                                               # a label's characters at most
_CONTROL = ("Cc", "Zl", "Zp")                                                # control characters, line and paragraph breaks


@dataclass(frozen=True)
class Entry:
    """One conversation the app saw listed."""
    session_id: str                                                          # the conversation: the entry's key
    id: str | None                                                           # the short id last listed (background)
    pid: int | None                                                          # the process last listed
    kind: str                                                                # `background` or `interactive`, last listed
    name: str | None                                                         # Claude Code's name, last listed
    label: str | None                                                        # the app's own name for it
    cwd: str                                                                 # its folder, last listed
    first_started_at: int                                                    # the start its row was placed by (ms)
    last_listed: float                                                       # wall-clock seconds
    state: str                                                               # OPEN, LOST or HIDDEN
    hidden_at: float | None = None                                           # wall-clock seconds; None: not hidden
    held: bool = False                                                       # hidden by the person while listed
    pinned_at: float | None = None                                           # wall-clock seconds; None: not pinned
    place: float | None = None                                               # its number by hand (ms); None: its start
    origin: Origin | None = None                                             # while nothing was sent in it since it came
    went: str | None = None                                                  # the account it goes on with; None: here
    came: bool = False                                                       # it came whole, and had no turn since


@dataclass(frozen=True)
class Record:
    """Every own conversation's entry, the keys of own rows with no conversation yet, whether a bring-over waits for
    its first whole read (`model.own.brought_over`), and the config folder it was written under (what vouches a
    prune)."""
    folder: str | None                                                       # Claude Code's config folder; None: new
    entries: Mapping[str, Entry]                                             # session id → entry
    pending: frozenset[str] = frozenset()                                    # own rows' keys, no conversation yet
    bring_over: bool = False                                                 # a version 1 file brought over
    own_trees: frozenset[str] = frozenset()                                  # started to have a worktree of their own
                                                                             # (`model.own_tree`)
    outside: frozenset[str] = frozenset()                                    # begun outside HAIDES (`model.begun`)


def entry_key(entry: Entry) -> str:
    """The row key the entry was last listed under: its short id for a background row, `sid:<sessionId>` for an
    interactive one (`model.claude.entry.row_key`)."""
    return entry.id if entry.kind == "background" and entry.id else f"sid:{entry.session_id}"  # as listed


def _listed(rows: Sequence[Row]) -> dict[str, Row]:
    """The rows that name a conversation, by it; a conversation listed twice (a bring under way) is its background
    row's (the key that stays listed once the bring ends)."""
    out: dict[str, Row] = {}                                                 # session id → row
    for row in rows:                                                         # in the order given
        if not row.session_id or row.recorded:                               # keyed by its pid, or drawn
            continue                                                         # names no listed conversation
        kept = out.get(row.session_id)                                       # a row of it already
        if kept is None or (kept.kind != "background" and row.kind == "background"):  # none, or background wins
            out[row.session_id] = row                                        # this one
    return out                                                               # one row per conversation


def _runs_again(old: Entry, row: Row) -> bool:
    """Whether the held entry `old` is listed running (`row` has a process) while its last whole read, made after the
    hide, listed it stopped: both background. Its hide's stop is never this: the mark comes before the stop, and a
    read that still lists the old process is not one that listed none."""
    after_hide = old.hidden_at is not None and old.last_listed > old.hidden_at  # its last whole read: after the hide
    return old.kind == row.kind == "background" and row.pid is not None and old.pid is None and after_hide  # resumed


def _recorded(old: Entry | None, row: Row, now: float) -> Entry:
    """The entry of a listed row: what the row lists, the start it was placed by; the label, the pin and the number by
    hand kept; open.
    One the person hid while listed (`held`) stays hidden, its listed fields refreshed, until it runs again
    (`_runs_again`); one that goes on in another account stays so until the app says otherwise."""
    first = row.started_at if row.first_started_at is None else row.first_started_at  # placed by
    name = None if row.said_name else row.name                               # a program's own words are in no file
    hid = old is not None and old.held and old.state == HIDDEN and not _runs_again(old, row)  # the hide, still listed
    if hid or went_on_elsewhere(old):                                        # or drawn where it goes on
        return replace(old, id=row.id, pid=row.pid, kind=row.kind, name=name, cwd=row.cwd, last_listed=now)
    return Entry(session_id=row.session_id, id=row.id, pid=row.pid, kind=row.kind, name=name,
                 label=old.label if old else None, cwd=row.cwd, first_started_at=first, last_listed=now,
                 state=OPEN, hidden_at=None, pinned_at=old.pinned_at if old else None,  # listed; its pin kept
                 place=old.place if old else None,                           # and where a hand put it
                 origin=old.origin if old else None, came=still_came(old, row))  # and how it came


def _unlisted(entry: Entry, now: float, first_read: bool, followed_there: bool) -> Entry:
    """An entry the whole read does not list: an open one is lost at the first read after a start, else hidden at
    once (the running app saw it leave); a lost or hidden one stays as it is. `followed_there`: its own row runs another
    conversation now (a `/clear`), also when that came while the app was closed: nothing could wake it beside that row,
    so it is hidden, and stands in the history."""
    if entry.state == HIDDEN or (entry.state == LOST and not followed_there):  # settled already
        return replace(entry, held=False) if entry.held else entry           # no longer listed: let go
    if first_read and not followed_there:                                    # open when the app or machine stopped
        return replace(entry, state=LOST)                                    # drawn, asleep
    return replace(entry, state=HIDDEN, hidden_at=now, pinned_at=None)       # ended while watched; its pin ends


def owns(record: Record, row: Row) -> bool:
    """Whether `row` is the app's own: drawn from the record, its conversation has an entry (of any state), or its key
    is a pending key."""
    return row.recorded or (row.session_id is not None and row.session_id in record.entries) \
        or row.key in record.pending                                         # one of the three


def _continues(entry: Entry, row: Row) -> bool:
    """Whether `row` is the row `entry` was last listed as: the same kind, and the same short id (background) or the
    same pid (interactive)."""
    if entry.kind != row.kind:                                               # another kind of row
        return False                                                         # never the same row
    if row.kind == "background":                                             # a background row: its short id
        return bool(entry.id) and entry.id == row.id                         # the id it was last listed under
    return row.kind == "interactive" and entry.pid is not None and entry.pid == row.pid  # its process


def continued(record: Record, rows: Sequence[Row]) -> dict[str, Entry]:
    """The rows of `rows` that carry a new conversation of an own row (a `/clear`, a `/branch`), each with the entry it
    continues (row key → entry): an OPEN entry no row of `rows` lists, last listed as the same row (`_continues`);
    never a hidden or a lost one (a pid is reused). A drawn row, or one whose conversation has an entry, continues
    none. Of several entries a row continues, the one listed last; an entry is continued once, by the first row of
    `rows` that continues it. `model.own.same_row` claims these keys; `merge` carries by them."""
    listed = {row.session_id for row in rows if row.session_id}              # the conversations this read lists
    gone = sorted((e for e in record.entries.values() if e.state == OPEN and e.session_id not in listed),
                  key=lambda e: (e.last_listed, e.session_id))               # open, unlisted: the last listed last
    out: dict[str, Entry] = {}                                               # row key → the entry it continues
    for row in rows:                                                         # in the order given
        if row.recorded or (row.session_id is not None and row.session_id in record.entries):  # drawn, or own
            continue                                                         # continues none
        given = {e.session_id for e in out.values()}                         # entries a row before took
        found = [e for e in gone if e.session_id not in given and _continues(e, row)]  # the same row's, still free
        if found:                                                            # the same row, a new conversation
            out[row.key] = found[-1]                                         # the one listed last
    return out                                                               # row key → entry


def _own_listed(record: Record, rows: Sequence[Row], claimed: frozenset[str]) -> dict[str, Row]:
    """`_listed` of the own rows: a conversation with an entry, or one a row of which is claimed now, is pending, or
    is an interactive row whose pid a pending key names (its `sessionId` just showed)."""
    keys = claimed | record.pending                                          # own by their key
    mine = {row.session_id for row in rows if row.session_id and (row.session_id in record.entries or row.key in keys
            or (row.kind == "interactive" and f"pid:{row.pid}" in record.pending))}  # own conversations listed
    return {sid: row for sid, row in _listed(rows).items() if sid in mine}  # one row per own conversation


def _carried(record: Record, listed: Mapping[str, Row], claimed: frozenset[str], first_read: bool) -> dict[str, Entry]:
    """The entries left that give their row's label, pin and number at this merge, by the new conversation: `continued`
    over the rows the merge records (`listed`), for a row claimed now; at the first read after a start, a background
    row's only (an interactive row is matched by its pid alone, which a restart may have given to another process)."""
    found = continued(record, list(listed.values()))                         # row key → the entry it continues
    return {sid: found[row.key] for sid, row in listed.items()               # by the new conversation
            if row.key in found and row.key in claimed and (row.kind == "background" or not first_read)}


def went_on(record: Record, rows: Sequence[Row], first_read: bool, claimed: frozenset[str]) -> dict[str, str]:
    """The conversations that `merge` of the same whole read gives what the person gave their row (`_carried`): the
    one left → the new one. What is kept of a row outside the record (its group) follows by it."""
    gives = _carried(record, _own_listed(record, rows, claimed), claimed, first_read)  # as `merge` reads it
    return {left.session_id: sid for sid, left in gives.items()}             # old → new


def merge(record: Record, rows: Sequence[Row], now: float, whole: bool, first_read: bool,
          claimed: frozenset[str] = frozenset()) -> Record:
    """The record after one read of the list: `rows` are the rows as placed (`first_started_at`, the start each row
    is ordered by), `now` the wall clock, `whole` False for a read that failed or dropped a misshapen entry (nothing
    changes), `first_read` True for the first whole read since the app started (an open entry not listed is lost,
    not hidden), `claimed` the keys of listed rows that become own at this read (`model.own.Policy`). Only own
    conversations are recorded; the pending keys follow their rows; a bring-over is finished. A row claimed with a
    new conversation (`_carried`) keeps what the person gave the row: the new entry takes the entry left's label,
    copied, and its pin and its number by hand, moved (the entry left ends with neither, whatever its state)."""
    if not whole:                                                            # it proves nothing
        return record                                                        # unchanged
    listed = _own_listed(record, rows, claimed)                              # one row per own conversation
    gives = _carried(record, listed, claimed, first_read)                    # new conversation → the entry left
    there = {row.key for row in rows if row.session_id}                      # the rows that run a conversation now
    out = {sid: _unlisted(e, now, first_read, entry_key(e) in there)         # lost, hidden, or as it was
           for sid, e in record.entries.items() if sid not in listed}       # every entry this read does not list
    out.update({sid: _recorded(record.entries.get(sid), row, now) for sid, row in listed.items()})  # open
    for sid, left in gives.items():                                          # each row's new conversation
        out[sid] = replace(out[sid], label=left.label, pinned_at=left.pinned_at, place=left.place)  # as before it
        out[left.session_id] = replace(out[left.session_id], pinned_at=None, place=None)  # both moved, the label kept
    keys = claimed | record.pending                                          # own by their key
    pending = frozenset(row.key for row in rows if not row.session_id and not row.recorded and row.key in keys)
    after = lambda names: followed(names, rows, {sid: left.session_id for sid, left in gives.items()}, {*out, *pending})
    return replace(record, entries=out, pending=pending, bring_over=False,   # the folder kept
                   own_trees=after(record.own_trees), outside=after(record.outside))


def only_listed(record: Record, rows: Sequence[Row]) -> Record:
    """The record of a source that lists every session there is of it, running or not, before a whole read is merged: an
    entry it does not list any more is gone, never asleep or ended, for nothing could open it again."""
    listed = {row.session_id for row in rows}                                # every one there is
    return replace(record, entries={sid: e for sid, e in record.entries.items() if sid in listed})  # the rest dropped


def reopened(before: Record, after: Record) -> frozenset[str]:
    """The row keys of the entries a merge took out of the person's hide (`_runs_again`): held and hidden in `before`,
    open in `after`."""
    held = {sid for sid, e in before.entries.items() if e.held and e.state == HIDDEN}  # the person's hides, listed
    return frozenset(entry_key(e) for sid, e in after.entries.items() if sid in held and e.state == OPEN)  # back


def marked(record: Record, rows: Sequence[Row], now: float, outside: bool = False) -> Record:
    """The record with `rows` (as placed) made own at `now`: the app produced them (a launch, a resume's copy) or was
    asked to (`adopt`: `outside`, they were not begun here). A row with a conversation gets its entry, open (as a merge
    records it); one with none, a pending key."""
    entries, pending = dict(record.entries), set(record.pending)             # changed below
    for row in rows:                                                         # each row given
        if row.recorded:                                                     # drawn: own already
            continue                                                         # nothing to mark
        if row.session_id:                                                   # a conversation
            entries[row.session_id] = _recorded(entries.get(row.session_id), row, now)  # open, as listed now
        else:                                                                # none yet
            pending.add(row.key)                                             # by its key
    begun = record.outside | named(rows) if outside else record.outside      # by the same names
    return replace(record, entries=entries, pending=frozenset(pending), outside=begun)  # the folder kept


def drawn(record: Record, rows: Sequence[Row]) -> tuple[Entry, ...]:
    """The lost entries whose conversation no row of `rows` has (rows of either kind) and whose last key no row of
    `rows` holds, by conversation id: what the list draws beside the listed rows."""
    sids = {row.session_id for row in rows if row.session_id}                # listed conversations
    keys = {row.key for row in rows}                                         # listed keys
    lost = [e for e in record.entries.values() if e.state == LOST]           # open when the app stopped
    return tuple(sorted((e for e in lost if e.session_id not in sids and entry_key(e) not in keys),
                        key=lambda e: e.session_id))                         # by conversation: stable


def as_row(entry: Entry) -> Row:
    """A drawn entry as a row: its last key, kind `background`, its last short id (None for an interactive one),
    placed by its first start, `recorded`; no process, no state, no entry of Claude Code's."""
    short = entry.id if entry.kind == "background" else None                 # an interactive one has none
    return Row(key=entry_key(entry), kind="background", cwd=entry.cwd, started_at=entry.first_started_at, id=short,
               session_id=entry.session_id, name=entry.name, pid=None, state=None, status=None, waiting_for=None,
               raw={}, first_started_at=entry.first_started_at, recorded=True, label=entry.label)  # runs nothing


def first_start(record: Record, key: str, session_id: str | None) -> int | None:
    """The start a row was placed by at an earlier start of the app: the entry last listed under `key` first, then
    the entry of its conversation; None when neither is recorded."""
    by_key = [e for e in record.entries.values() if entry_key(e) == key]     # its key's entries
    if by_key:                                                               # the key first (as `Sessions` does)
        return max(by_key, key=lambda e: e.last_listed).first_started_at     # the one listed last
    entry = record.entries.get(session_id) if session_id else None           # its conversation
    return None if entry is None else entry.first_started_at                 # or nothing


def hidden(record: Record, session_id: str, now: float) -> Record:
    """The record with the conversation's entry hidden at `now` (an accepted delete); unchanged when there is none or
    it is hidden already."""
    entry = record.entries.get(session_id)                                   # the conversation's entry
    if entry is None or entry.state == HIDDEN:                               # unknown, or hidden already
        return record                                                        # unchanged
    hid = replace(entry, state=HIDDEN, hidden_at=now, pinned_at=None)        # never drawn again; its pin ends
    return replace(record, entries={**record.entries, session_id: hid})      # the rest kept


def kept(record: Record, now: float, file_exists: Mapping[str, bool], folder: str | None) -> Record:
    """The record pruned: a hidden entry leaves `HIDDEN_KEPT_S` after it was hidden; an entry not listed (lost or
    hidden) leaves when `file_exists` says its conversation's file is gone (False; a conversation not checked is
    kept), but only when the check vouches for its folder: `folder` (the config folder read now) is the record's
    own, and the same check found the file of at least one listed (open) entry. A `held` entry is listed: never
    pruned (it would be recorded anew, open, at the next read)."""
    opened = [e.session_id for e in record.entries.values() if e.state == OPEN]  # listed by the last whole read
    vouched = record.folder == folder and any(file_exists.get(s) is True for s in opened)  # the check can see
    out = {}                                                                 # what stays
    for sid, entry in record.entries.items():                                # each entry
        if entry.held:                                                       # hidden by the person, still listed
            out[sid] = entry                                                 # kept while listed
            continue                                                         # nothing else applies
        if entry.state == HIDDEN and entry.hidden_at is not None and now - entry.hidden_at >= HIDDEN_KEPT_S:
            continue                                                         # hidden thirty days ago
        if vouched and entry.state != OPEN and file_exists.get(sid) is False and entry.origin is None:  # it is gone
            continue                                                         # nothing to wake any more
        out[sid] = entry                                                     # kept
    return replace(record, entries=out)                                      # the rest kept


def due(old: Record, new: Record, written_at: float | None, now: float) -> bool:
    """Whether `new` must be written over `old` (the record as last written at `written_at`, None: not by this run):
    an entry added or removed, the folder, the pending keys, the bring-over, or a field other than «last listed»
    changed, at once; «last listed» alone once `LISTED_WRITE_S` passed since the last write."""
    if old.folder != new.folder or set(old.entries) != set(new.entries):    # added, removed, another folder
        return True                                                          # at once
    if old.pending != new.pending or old.bring_over != new.bring_over:      # an own row's key; a bring-over
        return True                                                          # at once
    if (old.own_trees, old.outside) != (new.own_trees, new.outside):         # one was started so, or its name changed
        return True                                                          # at once
    stale = [s for s in new.entries if old.entries[s] != new.entries[s]]     # entries that differ
    if any(replace(old.entries[s], last_listed=0.0) != replace(new.entries[s], last_listed=0.0) for s in stale):
        return True                                                          # a field that matters
    return bool(stale) and (written_at is None or now - written_at >= LISTED_WRITE_S)  # «last listed» alone


def stamp(seconds: float) -> str:
    """A wall-clock instant as the UTC stamp of a file name (`20270115T080000Z`); the instant is the caller's
    (`Clock.now()`): nothing here reads a clock."""
    return datetime.fromtimestamp(seconds, timezone.utc).strftime("%Y%m%dT%H%M%SZ")  # to the second


def hidden_by_person(record: Record, session_id: str, now: float, listed: bool) -> Record:
    """The person's hide (`hide`): the conversation's entry hidden at `now`, `held` while Claude Code lists
    it (`listed`: a merge keeps it hidden then); unchanged when there is none or it is hidden already."""
    entry = record.entries.get(session_id)                                   # the conversation's entry
    if entry is None or entry.state == HIDDEN:                               # unknown, or hidden already
        return record                                                        # unchanged
    hid = replace(entry, state=HIDDEN, hidden_at=now, held=listed, pinned_at=None)  # out of the list; its pin ends
    return replace(record, entries={**record.entries, session_id: hid})      # the rest kept


def put_back(record: Record, entry: Entry) -> Record:
    """The record with `entry` exactly as given: a hide taken back when its stop failed."""
    return replace(record, entries={**record.entries, entry.session_id: entry})  # as it was before the mark


def restored(record: Record, session_id: str, listed: bool) -> Record:
    """A hidden entry restored (`restore`): `open` when Claude Code lists it (shown again), else
    `lost` (drawn asleep at its place, woken by its id); no longer hidden, nor held. `LookupError` in words when the
    id names no hidden entry."""
    entry = record.entries.get(session_id)                                   # the conversation's entry
    if entry is None or entry.state != HIDDEN:                               # unknown, or shown already
        raise LookupError(f"restore: no hidden session has the id {session_id}")  # said
    back = replace(entry, state=OPEN if listed else LOST, hidden_at=None, held=False, went=None)  # shown, or asleep
    return replace(record, entries={**record.entries, session_id: back})     # the rest kept


def forgotten(record: Record, session_id: str) -> Record:
    """The record without the conversation's entry (`forget`: the history's «delete for good»)."""
    return replace(record, entries={s: e for s, e in record.entries.items() if s != session_id})  # dropped


def hidden_order(entry: Entry) -> tuple[float, str]:
    """Where a hidden entry stands in the history: the last hidden first, the conversation's id as tie-break."""
    return -(entry.hidden_at or 0.0), entry.session_id                       # as a sort's key


def hidden_entries(record: Record) -> tuple[Entry, ...]:
    """Every hidden entry, the last hidden first (the history, 5.13)."""
    hidden = [e for e in record.entries.values() if e.state == HIDDEN]       # out of the list
    return tuple(sorted(hidden, key=hidden_order))                           # newest first


def visible_rows(record: Record, rows: Sequence[Row]) -> tuple[Row, ...]:
    """The rows the person sees of `rows`: a row that is not own (`owns`) and a
    row whose conversation is hidden left out, every other row with its conversation's label (None where there is
    none, or no entry: a pending row)."""
    out = []                                                                 # in the order given
    for row in rows:                                                         # each listed or drawn row
        entry = record.entries.get(row.session_id) if row.session_id else None  # its conversation's entry
        if (entry is not None and entry.state == HIDDEN) or not owns(record, row):  # hidden, or not the app's
            continue                                                         # left out
        out.append(as_left(replace(row, label=entry.label if entry else None), entry))  # the app's own name
    return tuple(out)                                                        # drawn, counted, notified


def next_selected(before: Sequence[str], after: Sequence[str], key: str) -> str | None:
    """Where the selection goes when the row `key` is hidden (5.12): the first row under it in `before` (the keys as
    drawn before the hide) that `after` (as drawn now) still holds, else the nearest one above it; None when none is
    left or `key` was not drawn."""
    if key not in before:                                                    # never drawn: nothing to follow
        return None                                                          # the caller leaves it
    at, now = before.index(key), set(after)                                  # its place; what is drawn now
    under = [k for k in before[at + 1:] if k in now]                         # the rows under it, still drawn
    above = [k for k in before[:at] if k in now]                             # the rows above it, still drawn
    return under[0] if under else (above[-1] if above else None)             # under, else above, else none


def checked_label(text: str | None, row: Row, rows: Sequence[Row], cli: str) -> str | None:
    """The label the app keeps for `row` (`rename`), from `text` as typed: trimmed; None (the CLI's own name given
    back) for no text, spaces only, or `row`'s own name. Refused in words (`ValueError`): over `LABEL_MAX` characters, a
    control character, a leading `-` (a resume's line would read it as an option; `cli` is the name of the CLI that
    would), or the id, key or name of another row of `rows` (it would name two rows for an outside caller)."""
    label = (text or "").strip()                                             # as typed, its ends trimmed
    if not label or label == row.name:                                       # nothing, or its own name
        return None                                                          # the CLI's own name back
    if len(label) > LABEL_MAX:                                               # too long for a row and a line
        raise ValueError(f"rename: a label is at most {LABEL_MAX} characters, not {len(label)}")
    if any(unicodedata.category(c) in _CONTROL for c in label):              # a line break, a tab, a NUL…
        raise ValueError("rename: a label holds no control character (a line break, a tab, …)")
    if label.startswith("-"):                                                # an option, on a resume's line
        raise ValueError(f"rename: a label never starts with «-» ({cli} would read it as an option)")
    if any(label in (r.key, r.id, r.name) for r in rows if r.key != row.key):  # another row's handle
        raise ValueError(f"rename: «{label}» already names a listed session (its id, key or name)")
    return label                                                             # kept


def labelled(record: Record, session_id: str, label: str | None) -> Record:
    """The record with the conversation's label set (None: cleared); unchanged when there is no entry."""
    entry = record.entries.get(session_id)                                   # the conversation's entry
    if entry is None:                                                        # nothing recorded for it
        return record                                                        # unchanged
    return replace(record, entries={**record.entries, session_id: replace(entry, label=label)})  # the rest kept


def pinned(record: Record, session_id: str, at: float | None) -> Record:
    """The record with the conversation's pin set at `at` (wall-clock seconds; None: unpinned); unchanged when there is
    no entry or it is hidden (a hidden entry holds no pin)."""
    entry = record.entries.get(session_id)                                   # the conversation's entry
    if entry is None or entry.state == HIDDEN:                               # nothing drawn to pin
        return record                                                        # unchanged
    return replace(record, entries={**record.entries, session_id: replace(entry, pinned_at=at)})  # the rest kept


def pins(record: Record) -> dict[str, float]:
    """Every pinned conversation that is not hidden, with its pin's instant (`model.pin.pinned_first` orders by it)."""
    return {sid: e.pinned_at for sid, e in record.entries.items()            # by conversation
            if e.pinned_at is not None and e.state != HIDDEN}                # drawn ones only


def places(record: Record) -> dict[str, float]:
    """Every conversation a hand gave a number in the list, with it (`model.order` orders by it); a hidden one's too:
    restored, it stands where it stood."""
    return {sid: e.place for sid, e in record.entries.items() if e.place is not None}  # by conversation


def renumbered(record: Record, by_hand: Mapping[str, float | None], pinned_at: Mapping[str, float | None]) -> Record:
    """The record with what a move changes (`model.order.Move`): each conversation's number by hand (None: none any
    more) and each one's pin (None: unpinned); a conversation with no entry, or a hidden one's pin, is left out."""
    entries = dict(record.entries)                                           # changed below
    for sid in (*by_hand, *pinned_at):                                       # each conversation named
        entry = entries.get(sid)                                             # its entry
        if entry is None:                                                    # nothing recorded for it
            continue                                                         # nothing to change
        pin = entry.pinned_at if entry.state == HIDDEN else pinned_at.get(sid, entry.pinned_at)  # none on a hidden
        entries[sid] = replace(entry, place=by_hand.get(sid, entry.place), pinned_at=pin)  # as the move says
    return replace(record, entries=entries)                                  # the rest kept

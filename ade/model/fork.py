"""A fork of an own session becomes the app's own when it arrives while the app runs (in the person's words: «take it
in the left tab automatically with the name [original] - Fork»; «fork already existing out; only those created
there»). Pure.

Claude Code's `/fork` «copies your conversation into a new background session» (changelog 2.1.212): the list shows it
as a background row named `<the parent's name> ⑂` (U+2442), in the parent's folder, and no field of the list names
the parent; its job file does (`forkParentSessionId`, read by `adapters/claude/fork_source`, given here as `JobFile`).

- **Arrived while the app runs** (`first_listed`, `arrived`): the recorder keeps, in memory for the run, when a whole
  read first listed each background row (None: by the run's FIRST whole read, so it existed before the app started).
  Only a row first listed by a later whole read, `model.own.CLAIM_S` ago at most, is a candidate.
- **The candidates** (`fork_candidates`): arrived, background, with a `sessionId` (an entry holds the label), and not
  own (no entry of any state, no pending key, not drawn).
- **The parent** (`fork_claimed`): the one the job file names, when it has an OPEN entry; a file that names a
  conversation with none ends the search (the file is the truth). Only when the file said nothing: by the name, the one
  listed row with an OPEN entry, the same folder and an earlier start whose `name` followed by ` ⑂` is the row's.
- **The label** (`fork_labelled`): `<the parent's label, else its name> - Fork`, then ` 2` … ` 9`, the first one
  `model.record.checked_label` accepts and no entry that is not hidden holds; none after ` 9`. Set once, at the claim.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # a job file's answer
from typing import Mapping, Sequence                                         # read-only inputs

from ade.model.begun import begun_outside                                    # who started it
from ade.model.own import CLAIM_S                                            # a new row's time to be claimed
from ade.model.record import HIDDEN, OPEN, Record, checked_label, labelled, owns  # the states; the label's rules
from ade.model.session import Row                                            # a listed row

MARK = "⑂"                                                              # `⑂`: Claude Code's fork mark
SUFFIX = " - Fork"                                                           # after the parent's shown name
LAST_NUMBER = 9                                                              # ` 2` … ` 9`, then no label


@dataclass(frozen=True)
class JobFile:
    """A fork's job file read whole: the parent's `sessionId` it names, or None (an object with no such field, or
    one that is not a string)."""
    parent: str | None                                                       # the parent's conversation, or none


def first_listed(seen: Mapping[str, float | None], rows: Sequence[Row], first_read: bool,
                 now: float) -> dict[str, float | None]:
    """When a whole read first listed each background row of `rows` (by key; `now` monotonic): as `seen` keeps it, or
    `now` for a row new to it (None when this read is the run's first whole read); a row no longer listed dropped."""
    out: dict[str, float | None] = {}                                        # key → first listed
    for row in rows:                                                         # each row of this whole read
        if row.kind != "background" or row.recorded:                         # not a fork's kind, or drawn
            continue                                                         # nothing to keep
        out[row.key] = seen[row.key] if row.key in seen else (None if first_read else now)  # kept, or new now
    return out                                                               # only what is listed now


def arrived(seen: Mapping[str, float | None], row: Row, now: float) -> bool:
    """Whether `row` was first listed by a whole read after the run's first one, `CLAIM_S` before `now` at most."""
    at = seen.get(row.key)                                                   # when it was first listed
    return at is not None and now - at <= CLAIM_S                            # while the app ran, and lately


def fork_candidates(record: Record, rows: Sequence[Row], seen: Mapping[str, float | None],
                    now: float) -> tuple[Row, ...]:
    """The rows that may be an own session's fork now: arrived (`arrived`), background, with a `sessionId`, not own
    (`model.record.owns`: no entry of any state, no pending key, not drawn)."""
    return tuple(row for row in rows if row.kind == "background" and row.session_id and not owns(record, row)
                 and arrived(seen, row, now))                                # in the order given


def _start(row: Row) -> int:
    """The start a row is placed by (`model.session.order_rows`'s)."""
    return row.started_at if row.first_started_at is None else row.first_started_at  # milliseconds


def _open(record: Record, session_id: str | None) -> bool:
    """Whether the conversation has an OPEN entry."""
    entry = record.entries.get(session_id) if session_id else None           # its entry, if any
    return entry is not None and entry.state == OPEN                         # listed by the last whole read, own


def by_name(record: Record, rows: Sequence[Row], row: Row) -> str | None:
    """The parent of `row` by its name: the conversation of the ONE other listed row with an OPEN entry, the same
    folder and an earlier start, whose `name` followed by ` ⑂` is `row`'s; None for none or several."""
    found = [p.session_id for p in rows if p.key != row.key and not p.recorded and p.name  # another listed row
             and row.name == f"{p.name} {MARK}" and p.cwd == row.cwd and _start(p) < _start(row)  # its name, folder
             and _open(record, p.session_id)]                                # and an own session, listed
    return found[0] if len(found) == 1 else None                             # one, or none at all


def fork_claimed(record: Record, rows: Sequence[Row], files: Mapping[str, JobFile],
                 seen: Mapping[str, float | None], now: float) -> dict[str, str]:
    """The keys of the candidates (`fork_candidates`) that are own sessions' forks now, each with its parent's
    `sessionId`: the one its job file names (`files`, by short id) when it has an OPEN entry; by the name
    (`by_name`) only when the file said nothing."""
    out: dict[str, str] = {}                                                 # key → parent
    for row in fork_candidates(record, rows, seen, now):                     # each candidate
        said = files.get(row.id) if row.id else None                         # its job file, read whole
        if said is not None and said.parent is not None:                     # the file names the parent
            if _open(record, said.parent):                                   # an own session, listed
                out[row.key] = said.parent                                   # its fork
            continue                                                         # the file is the truth
        parent = by_name(record, rows, row)                                  # the file said nothing
        if parent is not None:                                               # one parent fits
            out[row.key] = parent                                            # its fork
    return out                                                               # own from this read on


def _accepted(text: str, row: Row, rows: Sequence[Row]) -> bool:
    """Whether `model.record.checked_label` keeps `text` as it is for `row` (a refusal is «not accepted»)."""
    try:
        return checked_label(text, row, rows, "") == text                    # kept unchanged; no refusal is shown
    except ValueError:                                                       # too long, a leading `-`, a handle
        return False                                                         # not accepted


def fork_label(record: Record, row: Row, rows: Sequence[Row], parent: str) -> str | None:
    """The label of the fork `row` of the conversation `parent`: `<its label, else its name> - Fork`, then ` 2` …
    ` 9`, the first one accepted against `rows` (`_accepted`) that no entry that is not hidden holds (the row's own
    left out); None with no shown name on the parent, or none accepted."""
    entry = record.entries.get(parent)                                       # the parent's entry
    shown = (entry.label or entry.name) if entry is not None else None       # the name the person sees
    if not shown:                                                            # nothing to start from
        return None                                                          # Claude Code's name shows
    held = {e.label for e in record.entries.values()                         # the labels drawn: open and lost
            if e.state != HIDDEN and e.label and e.session_id != row.session_id}  # the fork's own left out
    base = f"{shown}{SUFFIX}"                                                # `General - Fork`
    for text in (base, *(f"{base} {n}" for n in range(2, LAST_NUMBER + 1))):  # then `General - Fork 2` … `9`
        if text not in held and _accepted(text, row, rows):                  # free and acceptable
            return text                                                      # the first one
    return None                                                              # Claude Code's name shows


def fork_labelled(record: Record, rows: Sequence[Row], forks: Mapping[str, str]) -> Record:
    """The record with each claimed fork's label set (`fork_label`; `forks` key → parent), the oldest first, each
    seeing the label the one before took. The fork of a session that was begun outside HAIDES is one too
    (`model.begun`): it was started with the same `PATH`."""
    by_key = {row.key: row for row in rows}                                  # the claimed rows by key
    for key in sorted(forks, key=lambda k: (_start(by_key[k]), k)):          # oldest first, the key as tie-break
        row = by_key[key]                                                    # the fork
        record = labelled(record, row.session_id, fork_label(record, row, rows, forks[key]))  # its name, or none
        record = begun_outside(record, row.session_id) if forks[key] in record.outside else record
    return record                                                            # the labels set

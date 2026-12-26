"""Which sessions are the app's own (in the person's words: «The ADE should remember only the
ADE states»). Pure.

A conversation is the app's own from the moment one of these happens, and stays so: a launch of the app produced its
row, the person (or a caller) adopted it (`adopt`), or the app resumed it (a wake, a restore, a bring: found again by
its `sessionId`, with no rule of its own here). The record (`model/record`) holds exactly the own conversations, and
the keys of own rows that name no conversation yet (`Record.pending`). This module holds the rules that say, at a
whole read of the list, which listed rows with no entry become own (the claim policy the `Recorder` is given:
`Policy`, the real one `claimed`), and the bring-over of a record written before this rule (version 1, `brought_over`).

- **The same row, a new conversation** (`same_row`): a `/clear` or a `/branch` gives the row a new `sessionId`. A
  listed row whose conversation has no entry is own when an OPEN own entry that this read no longer lists was last
  listed under the same short id (both background), or under the same pid (both interactive); never by a hidden or a
  lost entry (a pid is reused).
- **A launch's claim** (`LaunchClaim`): a launch that ended with no new row after its reads leaves a claim on its
  folder for `CLAIM_S` of the app's clock; the first whole read in that time that lists new background rows in that
  folder makes them own, and the claim is used.
- **The bring-over's first read** (`Record.bring_over`): every row listed in the background is own, once.
- **The agent view's claim** (`ViewClaim`, `view_claimed`): while Claude Code's agent view is open in the app, and
  for `CLAIM_S` after its end, a whole read makes own a background row with no entry that the last whole read before
  the view did not list (dispatched from the view), or listed stopped and lists running now (resumed from it). Any
  folder: the list does not say which terminal started a session. Applied beside the policy, never inside it.
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # a claim; a record changed
from typing import Protocol, Sequence                                        # the policy's shape; read-only inputs

from ade.model.path_form import LINUX, same                                  # whether two folders are one
from ade.model.record import Record, continued                               # the record; the same row's match
from ade.model.session import Row                                            # what a read gives

CLAIM_S = 60.0                                                               # a launch's claim, on the app's clock


@dataclass(frozen=True)
class LaunchClaim:
    """A launch that listed no new row: its folder, until when (`Clock.monotonic`), and the keys listed when it
    ended (a row new to them is the launch's); `host`, whose paths these are."""
    cwd: str                                                                 # the launch's folder, resolved
    until: float                                                             # monotonic seconds; past it, no claim
    known: frozenset[str]                                                    # the keys listed when the launch ended
    host: str = LINUX                                                        # how its folder compares with the list's
    own_tree: bool = False                                                   # its session is to have a worktree


@dataclass(frozen=True)
class ViewClaim:
    """Claude Code's agent view opened in the app: what the last whole read before it listed (its baseline: every
    key, and the keys listed with no process; None until a whole read gave one), and until when it claims."""
    known: frozenset[str] | None                                             # every key listed; None: no baseline yet
    stopped: frozenset[str] = frozenset()                                    # the keys listed with no process
    until: float | None = None                                               # monotonic seconds; None: the view is open


class Policy(Protocol):
    """The claim policy: at a whole read, the keys of the listed rows with no entry that become own."""

    def __call__(self, record: Record, rows: Sequence[Row], claims: Sequence[LaunchClaim], now: float) -> frozenset[str]:
        """`record` before this read's merge, `rows` as placed, the launches' claims, `now` the monotonic clock."""


def all_listed(record: Record, rows: Sequence[Row], claims: Sequence[LaunchClaim], now: float) -> frozenset[str]:
    """The claim policy of a source that lists nothing started outside the app (`Capabilities.elsewhere` not declared):
    whatever it lists is the app's own."""
    return frozenset(row.key for row in rows if not row.recorded)            # all of them, each read


def same_row(record: Record, rows: Sequence[Row]) -> frozenset[str]:
    """The keys of listed rows that carry a new conversation of an own row (a `/clear`, a `/branch`): the rows
    `model.record.continued` names (an OPEN entry this read no longer lists, last listed background under the same
    short id, or interactive under the same pid, with a row of the same kind); a row whose conversation has an entry
    is own already and is not named. The same match says what the new conversation takes (`model.record.merge`)."""
    return frozenset(continued(record, rows))                                # own from this read on


def launch_claimed(claims: Sequence[LaunchClaim], rows: Sequence[Row], now: float) -> frozenset[str]:
    """The keys of listed background rows in a claim's folder that the claim did not know, for every claim still
    running at `now` (monotonic)."""
    out = set()                                                              # the keys found
    for claim in claims:                                                     # each launch that found none
        if now > claim.until:                                                # its time is up
            continue                                                         # it claims nothing
        out |= {row.key for row in rows if row.kind == "background" and same(row.cwd, claim.cwd, claim.host)
                and not row.recorded and row.key not in claim.known}         # new in its folder since it ended
    return frozenset(out)                                                    # the launches' rows


def baseline(rows: Sequence[Row]) -> tuple[frozenset[str], frozenset[str]]:
    """A whole read as an agent view's baseline: every listed row's key, and the keys of those with no process."""
    listed = [row for row in rows if not row.recorded]                       # what Claude Code listed
    return frozenset(r.key for r in listed), frozenset(r.key for r in listed if r.pid is None)  # all; stopped


def view_claimed(view: ViewClaim, record: Record, rows: Sequence[Row], now: float) -> frozenset[str]:
    """The keys of listed background rows that are not own yet (no entry, no pending key) and that the agent view's
    baseline did not list, or listed with no process while they run now; none past `view.until` (monotonic `now`)
    and none while the view has no baseline."""
    if view.known is None or (view.until is not None and now > view.until):  # no baseline yet, or its time is up
        return frozenset()                                                   # it claims nothing
    out = set()                                                              # the keys found
    for row in rows:                                                         # each listed row
        if row.kind != "background" or row.recorded or row.key in record.pending \
                or (row.session_id is not None and row.session_id in record.entries):  # not one, or own already
            continue                                                         # nothing to claim
        if row.key not in view.known or (row.key in view.stopped and row.pid is not None):  # new, or running again
            out.add(row.key)                                                 # dispatched or resumed from the view
    return frozenset(out)                                                    # own from this read on


def claims_left(claims: Sequence[LaunchClaim], rows: Sequence[Row], now: float) -> tuple[LaunchClaim, ...]:
    """The claims still waiting after a whole read: neither past `now` nor used (the read listed new rows for it)."""
    return tuple(c for c in claims if now <= c.until and not launch_claimed((c,), rows, now))  # the rest


def brought_over_claimed(record: Record, rows: Sequence[Row]) -> frozenset[str]:
    """At the first whole read after a bring-over (`record.bring_over`), the key of every row listed in the
    background; else none."""
    if not record.bring_over:                                                # no bring-over waits
        return frozenset()                                                   # nothing
    return frozenset(row.key for row in rows if row.kind == "background" and not row.recorded)  # every one, once


def claimed(record: Record, rows: Sequence[Row], claims: Sequence[LaunchClaim], now: float) -> frozenset[str]:
    """The real claim policy (`Policy`): the same row's new conversation, a launch's claim, the bring-over's first
    read."""
    return same_row(record, rows) | launch_claimed(claims, rows, now) | brought_over_claimed(record, rows)  # all three


def brought_over(record: Record) -> Record:
    """A record of version 1 (every conversation the app saw listed) brought over to the own rule, as the person was
    told: entries last listed `background` stay, whatever their state; entries last listed `interactive` go, the
    hidden ones too; no pending key; and the next whole read claims every row listed in the background
    (`bring_over`)."""
    kept = {sid: e for sid, e in record.entries.items() if e.kind == "background"}  # background sessions stay
    return replace(record, entries=kept, pending=frozenset(), bring_over=True)  # the first read finishes it

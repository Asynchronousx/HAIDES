"""«ready»: a background session whose turn ended while nobody was looking at it. Pure.

A row is marked at a whole read of the list when its words were «working» at the last whole read and its turn is over
now (`model.session.turn_ended`, as for the «finished» event of `model.notify`), in whichever word its CLI says so,
whatever the setting `notify` says, unless it is looked at then. The mark stays while the row reads «your turn» or «at
rest», is listed and nobody looks at it. One listed at work with a quiet process reads «at rest» too
(`model.session.quiet_at_work`):
its CLI may list it so for good though its turn is over. It counts as working still (`words_of`), so that a later «your
turn» marks it, and is marked as it is once its conversation says that the last turn ended by itself
(`Row.turn_over`); a `/loop` is marked so between two rounds, until the next. So is one whose turn is over while what
it started runs on (`model.session.waits_on_own`), or while an order that it gave is out (`waits_on_led`), which reads
«waiting» once it was looked at. The mark goes when the row is looked at, and at a whole read where it reads anything
else (working again, a question, failed, stopped) or is no longer listed. A question outranks: once its mark went,
only a next finish marks it again. A look is the predicate of
`usecases/seen` (`Seen._live`, its twin, not shared: that module is another use case's): the pane is a live attach of
the selected row and a visible page reports its terminal on screen; no dwell. The marks are row keys; a row as read
never carries the mark: `stamped` sets `Row.ready` on the rows pushed, and `model.session.state_words` then says
`ready`.

Across a start, two lists of keys are kept (`kept`; `adapters/ready_store`): the rows ready now and the rows that read
«working» at the last whole read. `restored` gives them back as the marks and the last read's words, and `after_read`,
unchanged, then marks at the first whole read a row that finished while the app was closed and keeps a mark nobody
looked at; everything else goes as at any read. One that ended with the app, in the middle of its turn, did not finish
(`Row.cut`).
"""
from __future__ import annotations

from dataclasses import replace                                              # a row, stamped
from typing import Mapping, Sequence                                         # read-only inputs

from ade.model.session import (WORDS_AT_REST, WORDS_OPEN, WORDS_WAITING, WORDS_WORKING, WORDS_YOUR_TURN, Row,  # a
                               quiet_at_work, state_words, turn_ended, waits_on_own)  # session; its words


def words_of(rows: Sequence[Row], before: Mapping[str, str] | None = None,
             told: frozenset[str] = frozenset()) -> dict[str, str]:
    """Each row's words by its key (`state_words`' text), of rows as read: what the next whole read is compared with. A
    row that worked in `before`, the last whole read's, and is only quiet now counts as working still, unless it is in
    `told`: marked, or looked at, at this read; so does one that says nothing of itself for now (`open`)."""
    then = before or {}                                                      # nothing to go by: as read
    unsaid = {row.key for row in rows if row.key not in told and then.get(row.key) == WORDS_WORKING  # its end is yet
              and (quiet_at_work(row) or state_words(row).text == WORDS_OPEN)}  # to come
    return {row.key: WORDS_WORKING if row.key in unsaid else state_words(row).text for row in rows}  # any kind


def looked_at(pane: Mapping[str, object], on_screen: bool, selected: str | None) -> str | None:
    """The key of the row the person looks at: `selected`, when the pane (`model.state.TerminalState`, as pushed) is a
    live attach of it and a visible page reports its terminal on screen (`on_screen`); else None (a card, a launch, a
    view, an attach that ended, a hidden window, nothing selected)."""
    attached = pane.get("kind") == "attach" and bool(pane.get("alive")) and pane.get("session") == selected  # a pty
    return selected if selected is not None and attached and on_screen else None  # and a page shows it


def looked_apart(windows: Sequence[Mapping[str, object]]) -> frozenset[str]:
    """The keys of the sessions looked at in windows of their own (`model.state.ApartState`, as pushed): live there, in
    a window that has the keyboard. One that stands behind is noticed like any other (`js/notify`), so it is marked."""
    return frozenset(one["key"] for one in windows if one["front"] and one["terminal"]["kind"] == "attach"
                     and one["terminal"]["alive"])                           # never a card


def after_read(marks: frozenset[str], before: Mapping[str, str] | None, rows: Sequence[Row],
               looked: str | None) -> frozenset[str]:
    """The marks after a whole read: `rows` as read, `before` the last whole read's `words_of` (None: there was none),
    `looked` the row looked at now. A background row reading «your turn», «at rest» or «waiting» and not looked at keeps its mark,
    or takes one when it worked at the last whole read and its turn is over; every other mark goes, a row no longer
    listed included."""
    then = before or {}                                                      # nothing to compare with: no new mark
    kept = set()                                                             # the marks after this read
    for row in rows:                                                         # each row as read
        if row.kind != "background" or row.key == looked:                    # another terminal's; or in sight now
            continue                                                         # never marked
        if state_words(row).text not in (WORDS_YOUR_TURN, WORDS_AT_REST, WORDS_WAITING):  # working, a question, ended
            continue                                                         # its mark goes
        its = (quiet_at_work(row) or waits_on_own(row)) and row.turn_over is True  # by itself, its conversation says
        over = turn_ended(row) or its                                        # listed so, or said there
        if row.key in marks or over and then.get(row.key) == WORDS_WORKING:  # kept, or its turn ended just now
            kept.add(row.key)                                                # ready
    return frozenset(kept)                                                   # the rows not listed are left out


def after_look(marks: frozenset[str], looked: str | None) -> frozenset[str]:
    """The marks once the row `looked` is looked at (None: nobody looks): its mark goes, the others stay."""
    return marks - {looked}                                                  # the row in sight, cleared


def kept(marks: frozenset[str], last: Mapping[str, str] | None) -> tuple[list[str], list[str]]:
    """What is kept across a start: the keys of the rows ready now, and the keys of the rows that read «working» at
    the last whole read (`last`, `words_of`; None: there was none), each sorted, so that one state has one form and an
    unchanged state compares equal to what was last written."""
    working = [key for key, words in (last or {}).items() if words == WORDS_WORKING]  # the rows that worked
    return sorted(marks), sorted(working)                                    # one form per state


def restored(ready: Sequence[str], working: Sequence[str]) -> tuple[frozenset[str], dict[str, str]]:
    """`kept`'s two lists back as `(marks, last)`: the marks, and `WORDS_WORKING` for each working key, as if the last
    whole read had said so (a key in both lists is both: the rule clears it unless the row reads «your turn»)."""
    return frozenset(ready), {key: WORDS_WORKING for key in working}         # the marks; the last read's words


def stamped(rows: Sequence[Row], marks: frozenset[str]) -> tuple[Row, ...]:
    """`rows` in their order, `ready` set on each listed background row that has a mark (never a row drawn from the
    record, never an interactive one); the others as given."""
    return tuple(replace(row, ready=True) if row.key in marks and row.kind == "background" and not row.recorded
                 else row for row in rows)                                   # stamped, or as given

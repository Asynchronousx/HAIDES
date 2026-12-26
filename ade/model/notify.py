"""Desktop notifications: which events a poll gives («Yes, when the window is hidden»).
Pure.

Two polls are compared by the rows' words, as `model.session.state_words` gives them, by each row's key:
- **«needs you»** (`NEEDS`): a background row whose words are orange now and were not orange at the last whole poll,
  or that was not listed then.
- **«finished»** (`FINISHED`): a background row listed at both polls whose words were «working» and whose turn is over
  now (`model.session.turn_ended`), in whichever word its CLI says so; never one that is only `quiet_at_work`, which may
  go on by itself: no sound at each round; nor one that `waits_on_own`, for it goes on once what it started has ended. Such a row that
  worked is kept as «working», as is one that says nothing of itself for a while (`open`), so that the end of its turn
  is told once it is known. Nor one that `waits_on_led`: HAIDES wakes it when an order is answered, and the end of that
  turn is told where no other order is out.
- **«failed»** (`FAILED`): a background row that worked, or waited for its person, and has failed or stopped on an
  error since, its program's sudden end included.

Nothing when there is no last poll (the first one after a start), nothing for an interactive row, nothing for a row
that left the list. The setting `notify` lets through none (`off`), the first kind (`needs`) or all three (`all`); what
the use case keeps as the last poll does not depend on it. A row that stays orange gives nothing, whatever happened
between the two polls. Which page shows an event, and when, is the page's (`js/notify`).
"""
from __future__ import annotations

from typing import Iterable, Mapping, Sequence                                      # the polls, read-only

from ade.model.session import (WORDS_ERROR, WORDS_FAILED, WORDS_OPEN, WORDS_WORKING, WORDS_YOUR_TURN,  # a row, and
                               Row, Words, quiet_at_work, state_words, turn_ended, waits_on_led,  # its words
                               waits_on_own)
from ade.model.session_name import notice_name                               # what a notice calls it
from ade.model.state import EventState, folder_name                          # the event's shape; a row's folder

NEEDS, FINISHED, FAILED = "needs", "finished", "failed"                      # the kinds of event
_LET_THROUGH = {"off": (), "needs": (NEEDS,), "all": (NEEDS, FINISHED, FAILED)}  # each value of the setting
_TITLES = {NEEDS: "{name} needs you", FINISHED: "{name} finished", FAILED: "{name} failed"}  # a notice's first line


def words_of(rows: Sequence[Row], before: Mapping[str, Words] | None = None) -> dict[str, Words]:
    """Each row's words by its key: what the next poll is compared with (the use case keeps it). A row that worked in
    `before`, the last poll's, and is only quiet now, or says nothing of itself, is still told as working: its end is
    yet to come."""
    out = {row.key: state_words(row) for row in rows}                        # every listed row, any kind
    for row in rows:                                                         # one at rest between two reads
        then = (before or {}).get(row.key)                                   # at the last poll
        unsaid = quiet_at_work(row) or waits_on_own(row) or out[row.key].text == WORDS_OPEN  # it may go on
        if unsaid and then is not None and then.text == WORDS_WORKING:       # and it worked
            out[row.key] = then                                              # until it says more
    return out                                                               # by key


def as_working(keys: Iterable[str]) -> dict[str, Words]:
    """The rows `keys` as they were when the app was closed: at work. What a first read is compared with."""
    return {key: Words(WORDS_WORKING, False) for key in keys}                # as `words_of` had them


def _kind(before: Mapping[str, Words], row: Row) -> str | None:
    """The kind of event `row` gives against the last poll's words, or None."""
    if row.kind != "background":                                             # another terminal's: never
        return None                                                          # nothing
    now, then = state_words(row), before.get(row.key)                        # its words now; at the last poll
    if now.orange and (then is None or not then.orange):                     # turned orange, or new and orange
        return NEEDS                                                         # «needs you»
    if then is None or not (then.orange or then.text == WORDS_WORKING):      # no turn was under way
        return None                                                          # nothing to tell of
    if now.text in (WORDS_FAILED, WORDS_ERROR):                              # it will not go on by itself
        return FAILED                                                        # «failed»
    over = turn_ended(row) and not waits_on_led(row)                         # and nothing that it gave is out
    return FINISHED if then.text == WORDS_WORKING and over else None         # its turn ended; nothing new


def changes(before: Mapping[str, Words] | None, rows: Sequence[Row], setting: str) -> tuple[tuple[str, Row], ...]:
    """The events of this poll, `(kind, row)` in the rows' order (as `Sessions` orders them), against `before`, the
    last whole poll's `words_of` (None: there was none). `setting` is a value of `model.settings.NOTIFY`."""
    if before is None:                                                       # the first poll after a start
        return ()                                                            # nothing to compare with
    allowed = _LET_THROUGH[setting]                                          # what the person lets through
    found = ((_kind(before, row), row) for row in rows)                      # each row against its last words
    return tuple((kind, row) for kind, row in found if kind in allowed)      # the events let through


def number(first_ms: int, count: int) -> str:
    """An event's number, its notification's tag: the instant the use case was first called, in milliseconds, a
    dash, the count (`1800000000000-3`); never reused, even across restarts of the app."""
    return f"{first_ms}-{count}"                                             # as a string


def event(number: str, kind: str, row: Row) -> EventState:
    """The event as the page shows it: what a notice calls the row (`model.session_name.notice_name`), alone and in the
    title, the row's second line (`folder, words`) as the body. Nothing of its conversation."""
    does = WORDS_YOUR_TURN if kind == FINISHED else state_words(row).text    # one word, whichever its CLI has for it
    name = notice_name(row)                                                  # its name, else its id and its folder
    title = _TITLES[kind].format(name=name)                                  # `<name> needs you`, `<name> finished`
    return EventState(number=number, kind=kind, key=row.key, name=name, title=title,  # what a click selects; whom
                      body=f"{folder_name(row.cwd)}, {does}")            # where, and what it does now

"""What a CLI's own record of a session says of its turns: which were asked, which ended and with which last words, and
whether the session is at rest with nothing asked. Pure. The record's lines become events in `model/cli_answer` (a CLI
that a file describes) and in `model/claude/turns` (Claude Code); here the events become turns.

What a record does not say is not known, and what is not known counts as «not at rest»: nothing is typed then.
"""
from __future__ import annotations

import re                                                                    # blanks; a mark around a text
from dataclasses import dataclass, field, replace                            # a turn
from enum import Enum                                                        # what a line tells
from typing import Iterable, NamedTuple                                      # events in

OURS = "HAIDES:"                                                             # how everything that HAIDES types begins
_AROUND = re.compile(r"\s*(?:<[A-Za-z][^<>]*>\s*)*")                         # tags that a CLI puts before a prompt


class Told(str, Enum):
    """What one event of a record tells."""
    WORK = "work"                                                            # the session works: a turn is open
    PROMPT = "prompt"                                                        # words given to it, a person's or HAIDES's
    WORDS = "words"                                                          # what it said last
    ENDED = "ended"                                                          # the turn ended by itself
    CUT = "cut"                                                              # it was stopped, or it failed
    FAILED = "failed"                                                        # it failed, where a record tells the two apart
    MODE = "mode"                                                            # the mode it works in
    FREEDOM = "freedom"                                                      # what it may do without asking


class Event(NamedTuple):
    """One thing that a record tells, in the order it was written."""
    told: Told
    text: str = ""                                                           # the prompt, the words, the mode
    id: str = ""                                                             # whose words: a message in two parts
    fresh: bool = False                                                      # written after the caller's mark
    hand: bool = True                                                        # a prompt that came by a terminal, not by the CLI


@dataclass(frozen=True)
class Prompt:
    """Words given to a session."""
    text: str                                                                # as the record has them
    fresh: bool                                                              # after the caller's mark
    hand: bool = True                                                        # it came by a terminal: its CLI gives none itself

    @property
    def ours(self) -> bool:
        """Whether HAIDES typed it: it begins so, whatever its CLI put around it."""
        return self.text[_AROUND.match(self.text).end():].startswith(OURS)   # `*` matches nothing as well


@dataclass(frozen=True)
class Turn:
    """What was asked, and what came of it."""
    prompts: tuple[Prompt, ...] = ()                                         # more than one: added while it worked
    open: bool = True                                                        # it has not ended
    cut: bool = False                                                        # it ended by a hand, or by a failure
    failed: bool = False                                                     # by a failure, as far as the record tells
    words: str = ""                                                          # the last ones said in it
    by: str = field(default="", repr=False)                                  # the message those words are of
    went_on: bool = field(default=False, repr=False, compare=False)          # something of it was written after the mark


@dataclass(frozen=True)
class Record:
    """The last turns of a session, the oldest first."""
    turns: tuple[Turn, ...] = ()
    mode: str | None = None                                                  # as last told; None: not told
    freedom: str | None = None                                               # the same
    plain: bool = True                                                       # in this mode a turn ends with nothing asked
    unasked: bool = False                                                    # it acts without asking for permission
    mark: object = None                                                      # where the record ends now: the caller's
    #                                                                          next mark

    @property
    def last(self) -> Turn | None:
        """The last turn; None when nothing was asked yet."""
        return self.turns[-1] if self.turns else None

    def given(self, text: str) -> Turn | None:
        """The turn in which `text` stands as a prompt written after the caller's mark; None when it does not. Blanks
        count for nothing: CLIs change them."""
        return next(iter(self._from(text)), None)

    def times(self, text: str) -> int:
        """How many prompts after the caller's mark hold `text`."""
        wanted = plain(text)
        return sum(one.fresh and wanted in plain(one.text) for turn in self.turns for one in turn.prompts)

    def more(self, text: str) -> tuple[Turn, ...]:
        """The turns after that one that the session began by itself, as when a task of its own had ended: those that are
        over, with words, up to the next prompt of a person's or of ours."""
        found = []
        for turn in self._from(text)[1:]:
            if turn.open or any(one.hand or one.ours for one in turn.prompts):
                break
            if turn.words.strip() and not turn.cut:
                found.append(turn)
        return tuple(found)

    def _from(self, text: str) -> tuple[Turn, ...]:
        """The turns from the one in which `text` was given on."""
        wanted = plain(text)                                                 # as every record would have it
        return next((self.turns[at:] for at, turn in enumerate(self.turns)
                     if any(one.fresh and wanted in plain(one.text) for one in turn.prompts)), ())

    def persons(self) -> tuple[str, ...]:
        """The prompts after the caller's mark that HAIDES did not type."""
        return tuple(one.text for turn in self.turns for one in turn.prompts if one.fresh and one.hand and not one.ours)


def plain(text: str) -> str:
    """The text with one blank for each run of blanks."""
    return " ".join(text.split())


def record(events: Iterable[Event], mark: object = None) -> Record:
    """The turns that `events` tell. A turn begins with a prompt or with work, and is open until it ends; words that
    come after its end are still its own when they are of its last message (one written in two parts), and begin a turn
    of their own when they are another's: the session's clock, or a hook, made it go on."""
    turns: list[Turn] = []                                                   # the oldest first
    said: dict[Told, str] = {}                                               # the mode and the freedom, as last told
    for event in events:
        if event.told in (Told.MODE, Told.FREEDOM):                          # no turn is told
            said[event.told] = event.text
            continue
        begins = event.told in (Told.WORK, Told.PROMPT) or (                 # one that can open a turn
            event.told is Told.WORDS and turns and "" not in (event.id, turns[-1].by) and event.id != turns[-1].by)
        if not turns or (begins and not turns[-1].open):                     # the first one, or the last one is over
            turns.append(Turn())
        turns[-1] = _after(turns[-1], event)
        if event.fresh and not turns[-1].went_on:
            turns[-1] = replace(turns[-1], went_on=True)
    return Record(tuple(turns), said.get(Told.MODE), said.get(Told.FREEDOM), mark=mark)


def _after(turn: Turn, event: Event) -> Turn:
    """The turn, once `event` is told of it."""
    if event.told is Told.PROMPT:                                            # the first, or one more
        return replace(turn, prompts=(*turn.prompts, Prompt(event.text, event.fresh, event.hand)))
    if event.told is Told.WORDS:                                             # a part of a message, or another one
        same = bool(event.id) and event.id == turn.by                        # written in parts
        return replace(turn, words=f"{turn.words}\n\n{event.text}" if same and turn.words else event.text, by=event.id)
    if event.told in (Told.ENDED, Told.CUT, Told.FAILED):                    # over, with its own words if it has any
        return replace(turn, open=False, cut=turn.cut or event.told is not Told.ENDED,
                       failed=turn.failed or event.told is Told.FAILED, words=event.text or turn.words)
    return turn                                                              # work: open, as it was made

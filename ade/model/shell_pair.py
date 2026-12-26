"""A session's shells side by side in the drawer: at most two, each in a place of its own (0 or 1). Pure.

A place is a widget and a socket of the page, and a pty of the backend: a shell keeps its place for its whole life, so
that its widget never has to be drawn again from its tail. What changes is the order the places are drawn in, left
to right, and which one has the keys. A new shell takes the first free place and is drawn at the right, with the
focus (the person opened it to type in it); one that ends leaves the width to the other, and the focus with it when
it had it. The words of the drawer's two controls, the «+» and the «✕», are here too, for the pushed state.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # a frozen value

PAIR_MAX = 2                                                                 # shells a session, side by side
SLOTS = tuple(range(PAIR_MAX))                                               # the places: 0 and 1
FULL_WORDS = ("shell: two shells run for this session already: ✕ or `exit` in one of them, then open "
              "another")                                                     # the third refused, in words
NOT_THERE = "shell: no shell runs in that place of this session: nothing ended"  # a «✕» that came late
NOT_A_SLOT = f"shell: a shell's place is one of {list(SLOTS)}"               # a place that does not exist
ADD_WORDS = "Open a second shell beside this one"                            # the «+»'s hint
END_WORDS = "End this shell (pressed twice): what runs in it ends with it"   # the «✕»'s hint
END_ARMED = "again to end this shell · esc cancel"                           # the «✕» pressed once, until the second


@dataclass(frozen=True)
class Pair:
    """One session's shells: the places that run one, in the order they are drawn, and the place that has the keys."""
    order: tuple[int, ...] = ()                                              # left to right; empty: none runs
    focus: int | None = None                                                 # one of `order`, None when it is empty


def free_slot(pair: Pair) -> int | None:
    """The place a new shell takes: the first free one, or None when two run already."""
    return next((slot for slot in SLOTS if slot not in pair.order), None)   # the lowest free; none at the limit


def can_open(pair: Pair) -> bool:
    """True when the «+» is drawn: one shell runs, so a second fits beside it."""
    return 0 < len(pair.order) < PAIR_MAX                                    # neither none nor two


def opened(pair: Pair, slot: int) -> Pair:
    """A shell started in `slot`: drawn at the right of the others, with the keys."""
    return Pair(pair.order + (slot,), slot)                                  # appended, focused


def ended(pair: Pair, slot: int) -> Pair:
    """The shell of `slot` ended: the others keep their order and take the width; the focus stays where it was, or
    goes to the first left when it was on the one that ended; none left, no focus."""
    order = tuple(s for s in pair.order if s != slot)                        # the rest, in their order
    focus = pair.focus if pair.focus in order else (order[0] if order else None)  # kept, moved, or none
    return Pair(order, focus)                                                # the new pair


def focused(pair: Pair, slot: int) -> Pair:
    """The person typed or pressed in the widget of `slot`: it has the keys, when a shell runs there."""
    return Pair(pair.order, slot) if slot in pair.order else pair            # an empty place takes nothing

"""The control sequences in what a program writes to its terminal, for the readers beside this one: one pass over bytes
that arrive in any pieces. Nothing is changed or answered here: the same bytes go on to the page as they came.

Four choices, each with its test:
- **What only draws is passed over** inside the search (`_DRAWS`: the cursor moved, a colour, an erase). It is most of a
  screen, and none of it sets a mode, asks something or reports anything.
- **Seven-bit forms only** (`ESC [`, `ESC ]`, `ESC \\`). The eight-bit ones stand inside ordinary text: the byte 0x9C is
  the middle of «✓» in UTF-8.
- **A string ends with `ESC \\`, an OSC with BEL too.** Any other ESC, a CAN or a SUB breaks it off, and it is dropped.
- **A bound.** A sequence over `LONGEST` bytes is dropped, and never more than that is held between two pieces. What is
  left of a dropped one holds no ESC, so it is passed over as text.
"""
from __future__ import annotations

import re                                                                    # the one search
from dataclasses import dataclass, field                                     # a sequence

CSI, OSC, DCS, ESC = "CSI", "OSC", "DCS", "ESC"                              # the kinds; `ESC`: an ESC and a letter
LONGEST = 8192                                                               # bytes, opener and end counted: twice the
#                                                                              longest report either specification names

# The pieces of the grammar, shared by the two searches below so that they cannot drift apart. `*+`, `++` and `?+` never
# give back what they took: a byte is looked at a fixed number of times, whatever a program writes.
_DRAWS = rb"\[[0-9:;]*+[@-Z`abd-gm]"                                         # a CSI that only draws: no mark in it
_NUMBERS = rb"[<-?]?+[0-9:;]*+[ -/]*+"                                       # a CSI but for its final
_OSC_TEXT = rb"[^\x07\x18\x1a\x1b]*+"                                        # an OSC's text: up to BEL, CAN, SUB or ESC
_DCS_TEXT = rb"[^\x18\x1a\x1b]*+"                                            # a DCS's: BEL is part of it
_LETTER = rb"[ -/]++[0-~]|[0-OQ-WYZ`-~]"                                     # after a plain ESC; never what opens a
#                                                                              CSI or a string, nor `\`, which ends one
_WHOLE = re.compile(rb"\x1b(?!%b)(?:\[(%b[@-~])|\](%b)(?:\x07|\x1b\\)|P(%b)\x1b\\|(%b))"
                    % (_DRAWS, _NUMBERS, _OSC_TEXT, _DCS_TEXT, _LETTER))     # one group for each kind
_KINDS = (None, CSI, OSC, DCS, ESC)                                          # the kind, by the group that matched
_CUT = re.compile(rb"\x1b(?:\[%b|\]%b\x1b?+|P%b\x1b?+|[ -/]*+)\Z"
                  % (_NUMBERS, _OSC_TEXT, _DCS_TEXT))                        # one that the piece ends in the middle of
_START = b"\x1b"                                                             # what each of them starts with


@dataclass(frozen=True)
class Sequence:
    """One control sequence, whole."""
    kind: str                                                                # `CSI`, `OSC`, `DCS` or `ESC`
    body: bytes = field(repr=False)                                          # what follows the opener, a string's end
    #                                                                          left out: `?25h`, `0;a title`, `=`
    end: bytes = b""                                                         # a string's own end, BEL or `ESC \`: an
    #                                                                          answer gives the same one back

    @property
    def size(self) -> int:
        """Every byte of it, opener and end included: what a report's limit counts."""
        return (1 if self.kind == ESC else 2) + len(self.body) + len(self.end)  # ESC alone, or ESC and `[`, `]` or `P`


def read(held: bytes, data: bytes) -> tuple[list[Sequence], bytes]:
    """The sequences that end in `data`, in their order, and what to hold for the next piece. `held` is what the last
    call gave to hold, empty at the start. The same bytes give the same sequences, however they are cut.
    """
    if not held and _START not in data:                                      # text only: one search, and nothing more
        return [], b""                                                       # none, and nothing to hold
    whole = held + data                                                      # a cut sequence is one again
    found = [Sequence(_KINDS[one.lastindex], one[one.lastindex], whole[one.end(one.lastindex):one.end()])
             for one in _WHOLE.finditer(whole) if one.end() - one.start() <= LONGEST]  # over the bound: dropped
    return found, _cut_end(whole)                                            # those, and the start of the next


def _cut_end(whole: bytes) -> bytes:
    """The sequence that `whole` ends in the middle of; empty when it ends in none, or in one already too long."""
    last = whole.rfind(_START)                                               # it starts here, or its `ESC \` does
    if last < 0:                                                             # no ESC at all
        return b""                                                           # nothing to hold
    before = whole.rfind(_START, 0, last)                                    # the string that this ESC would then end
    cut = _CUT.search(whole, before if before >= 0 else last)                # from the first of the two that fits
    if cut is None:                                                          # the last one is whole, or is no sequence
        return b""                                                           # nothing to hold
    if cut.end() - cut.start() < LONGEST:                                    # its end can still come within the bound
        return cut[0]                                                        # held
    return _START if whole.endswith(_START) else b""                         # dropped, but for an ESC that may open one

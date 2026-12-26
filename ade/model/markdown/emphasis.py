"""The stars, underlines and tildes of a text, paired as CommonMark pairs them. Pure.

A run of marks can open or close by what stands beside it (`flanks`), so `2 * 3`, `snake_case` and `~/folder` are text.
`pair` walks the runs once; each closing run looks back for its opening one, and what a search did not find is not
searched again (`floor`), which keeps a text of nothing but stars linear.
"""
from __future__ import annotations

import unicodedata                                                           # what is punctuation
from dataclasses import dataclass, field                                     # a stretch of text

from ade.model.markdown.shapes import EMPHASIS, STRONG, STRUCK, Link         # the looks


@dataclass(slots=True)
class Node:
    """A stretch of text between two marks, or a run of marks not paired yet (`mark`, its character; `size`, how many
    there were). `starts` holds the looks that begin after it, `ends` those that end before it."""
    text: str
    code: bool = False
    link: Link | None = None
    picture: str | None = None
    mark: str = ""
    size: int = 0
    opens: bool = False
    closes: bool = False
    starts: list[str] = field(default_factory=list)
    ends: list[str] = field(default_factory=list)


def flanks(text: str, start: int, end: int) -> dict[str, bool]:
    """Whether the run of marks at `start:end` can open and can close, by the characters beside it. An underline inside
    a word does neither."""
    before, after = text[max(0, start - 1):start] or " ", text[end:end + 1] or " "  # a text's ends count as spaces
    space = (before.isspace(), after.isspace())                              # beside it
    points = (_is_point(before), _is_point(after))                           # punctuation beside it
    left = not space[1] and (not points[1] or space[0] or points[0])         # joined to what follows
    right = not space[0] and (not points[0] or space[1] or points[1])        # joined to what stands before
    if text[start] == "_":                                                   # `snake_case`
        return {"opens": left and (not right or points[0]), "closes": right and (not left or points[1])}
    return {"opens": left, "closes": right}                                  # stars and tildes


def _is_point(char: str) -> bool:
    """Punctuation or a symbol."""
    return unicodedata.category(char)[0] in "PS"                             # as CommonMark counts it


def pair(nodes: list[Node], first: int, last: int) -> None:
    """Pair the runs of `nodes[first:last]` with each other, and leave none open there: each pair gives its look to what
    stands between, and what is left of a run is text."""
    waiting: list[int] = []                                                  # the runs that may still open
    floor: dict[tuple[str, bool, int], int] = {}                             # under it nothing pairs with such a run
    for at in range(first, last):                                            # in order
        node = nodes[at]                                                     # a stretch
        if not node.mark:                                                    # text
            continue                                                         # nothing to pair
        while node.closes and node.text:                                     # something of it is left to close
            kind = (node.mark, node.opens, node.size % 3)                    # runs that would search alike
            found = _opener(nodes, waiting, node, floor.get(kind, 0))        # how deep its opener stands
            if found is None:                                                # none
                floor[kind] = len(waiting)                                   # not searched again
                break                                                        # what is left is text
            _give(nodes[waiting[found]], node)                               # the look, and the marks it used
            del waiting[found + (1 if nodes[waiting[found]].text else 0):]   # those between, and it when used up
            floor = {k: min(v, len(waiting)) for k, v in floor.items()}      # what comes next is searched
        if node.opens and node.text:                                         # what is left may open
            waiting.append(at)                                               # for a run further on
    for node in nodes[first:last]:                                           # none is open past here
        node.mark = ""                                                       # what is left is text


def _opener(nodes: list[Node], waiting: list[int], node: Node, floor: int) -> int | None:
    """Where in `waiting` the run stands that `node` closes, the nearest first, down to `floor`; None when none does.
    CommonMark's rule of three: `**a*b**` is not three stars."""
    for deep in range(len(waiting) - 1, floor - 1, -1):                      # the nearest first
        other = nodes[waiting[deep]]                                         # a run that opens
        if other.mark != node.mark:                                          # stars with stars
            continue                                                         # another kind
        if node.mark == "~":                                                 # two tildes, both times
            if len(other.text) == len(node.text) == 2:                       # `~~`
                return deep                                                  # struck
            continue                                                         # any other number is text
        both = other.closes or node.opens                                    # one of them could do either
        if both and (other.size + node.size) % 3 == 0 and node.size % 3:     # the rule of three
            continue                                                         # not these two
        return deep                                                          # this one
    return None                                                              # nothing to close


def _give(opener: Node, closer: Node) -> None:
    """One pair: two marks of each make it strong (struck, for tildes), one an emphasis; they are no text any more."""
    used = 2 if len(opener.text) >= 2 and len(closer.text) >= 2 else 1       # as many as both have
    look = STRUCK if opener.mark == "~" else STRONG if used == 2 else EMPHASIS  # what they mean
    opener.starts.append(look)                                               # from after it
    closer.ends.append(look)                                                 # to before it
    opener.text, closer.text = opener.text[used:], closer.text[used:]        # what is left of each

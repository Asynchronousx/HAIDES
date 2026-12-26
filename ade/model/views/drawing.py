"""An SVG file as a picture: its own text, once it is known to be one that a browser can draw in bounded time. Pure.

The page gives the text to an image element, where a browser runs no script and loads nothing from outside, whatever the
file asks for. What is left to refuse is a small file that is huge once drawn: entities that hold entities, and parts
drawn through references (`<use>`, a mask, a pattern) that hold references, each ten times the one before. So a file that
declares entities is not drawn, and the parts that would be drawn are counted, every reference followed.
"""
from __future__ import annotations

import bisect                                                                # the references inside a part
import re                                                                    # a reference in a value
from typing import NamedTuple                                                # one reference
from xml.parsers import expat                                                # the library's parser: it loads nothing

from ade.model.views.shape import Made, NotFormatted, Source                 # what is given and made

PARTS_MOST = 100_000                                                         # drawn, those behind references counted too
LOOKS_MOST = 300_000                                                         # references followed while they are counted
DEPTH_MOST = 256                                                             # parts inside each other
CHAIN_MOST = 40                                                              # references behind each other
_TO = re.compile(r"""url\(\s*["']?\s*#([^"')]+)""", re.IGNORECASE)           # `url(#mask)`, in a value
_SAID = re.compile(r"""([\w-]+)\s*:[^;:{}]*?url\(\s*["']?\s*#([^"')]+)""", re.IGNORECASE)  # the same in a style, with what for
_RULE = re.compile(r"([^{}]*)\{([^{}]*)\}")                                  # a rule of a sheet: whom it means, what it says
_WHOM = re.compile(r"[.#]?[\w-]+")                                           # a class, a name or a kind of element
_NOTE = re.compile(r"/\*.*?(?:\*/|\Z)", re.DOTALL)                           # a sheet's comment
_HREF = ("href", "http://www.w3.org/1999/xlink href")                        # a reference to a whole part
_SVG = "http://www.w3.org/2000/svg svg"                                      # the outermost element, with its namespace
_ONCE = ("mask", "clip-path", "filter")                                      # for the part itself; a fill is for all inside
HUGE = f"it draws more than {PARTS_MOST:,} parts"                            # why it stays text
DEEP = "its parts lie too deep inside each other"                            # (cont.)


class _Ref(NamedTuple):
    """A reference: which part it stands in, by number, the name it leads to, and whether each part inside takes it."""
    at: int
    to: str
    all: bool


class _Parts:
    """What a parse finds: the parts by number, where each named one starts and ends, the references."""

    def __init__(self) -> None:
        """Nothing read yet."""
        self.open, self.root = [], ""                                        # the parts not closed; the outermost one's name
        self.whom: "list[tuple[str, ...]]" = []                              # for each part, what a sheet may call it
        self.ends: "list[int]" = []                                          # for each part, the first one after it
        self.named: "dict[str, int]" = {}                                    # a name → its part
        self.refs: "list[_Ref]" = []                                         # in the file's order, once `sheets` ran
        self.sheet: "list[str]" = []                                         # the style sheets' words
        self.weights: "dict[int, int]" = {}                                  # a part → the parts it draws
        self.looks = self.rounds = 0                                         # references followed; those that led back

    def start(self, name: str, attributes: "dict[str, str]") -> None:
        """An element begins: its name, what it refers to."""
        at, own = len(self.whom), attributes.get("id", "")                   # its number, its name
        self.root = self.root or name                                        # the outermost one
        self.open.append(at)                                                 # until its end
        if len(self.open) > DEPTH_MOST:                                      # no drawing is so deep
            raise NotFormatted(DEEP)                                         # its text is shown
        if own:                                                              # it can be referred to
            self.named.setdefault(own, at)                                   # the first of that name counts
        self.whom.append((name.rsplit(" ", 1)[-1], f"#{own}", *(f".{one}" for one in attributes.get("class", "").split())))
        self.ends.append(at + 1)                                             # known at its end
        for key, value in attributes.items():                                # each may lead somewhere
            if key in _HREF and value.strip().startswith("#"):               # to a part drawn here again
                self.refs.append(_Ref(at, value.strip()[1:], False))         # once
            found = _SAID.findall(value) if key == "style" else [(key, one) for one in _TO.findall(value)]  # as a style
            self.refs += [_Ref(at, one.strip(), what.lower() not in _ONCE) for what, one in found]  # in this part
        if len(self.whom) > PARTS_MOST:                                      # already
            raise NotFormatted(HUGE)                                         # its text is shown

    def end(self, _name: str) -> None:
        """An element ends: the parts it holds are known."""
        self.ends[self.open.pop()] = len(self.whom)                          # the last one that began

    def words(self, text: str) -> None:
        """Text between elements: a style sheet may refer to parts."""
        if self.open and self.whom[self.open[-1]][0] == "style":             # inside one
            self.sheet.append(text)                                          # read when all parts are known

    def sheets(self) -> None:
        """The references of the style sheets, given to the parts they mean: by class, by name or by kind; to every part
        when a rule says it in another way."""
        led: "dict[str, list[tuple[str, bool]]]" = {}                        # whom → where to, and whether for all inside
        for whom, said in _RULE.findall(_NOTE.sub("", "".join(self.sheet))):  # each rule
            found = [(to.strip(), what.lower() not in _ONCE) for what, to in _SAID.findall(said)]  # what it leads to
            plain = not set(whom) & set("*:[&@")                             # classes, names and kinds alone
            for one in set(_WHOM.findall(whom)) if found and plain else ("*",) if found else ():  # each it may mean
                led.setdefault(one, []).extend(found)                        # in the sheets' order
        if led:                                                              # some lead somewhere
            self.refs += [_Ref(at, to, inside) for at, names in enumerate(self.whom) for one in (*names, "*")
                          for to, inside in led.get(one, ())][:LOOKS_MOST + 1]  # more are never followed
        self.refs.sort(key=lambda ref: ref.at)                               # in the file's order

    def weight(self, first: int, chain: "tuple[int, ...]" = ()) -> int:
        """How many parts are drawn for the part `first`, every reference followed. A reference back into its own chain
        draws nothing, as a browser has it."""
        if len(chain) > CHAIN_MOST:                                          # no drawing leads so far
            raise NotFormatted(DEEP)                                         # its text is shown
        total = self.ends[first] - first                                     # itself and those inside
        for i in range(bisect.bisect_left(self.refs, (first,)), len(self.refs)):  # the references inside it
            ref = self.refs[i]                                               # one
            if ref.at >= self.ends[first]:                                   # behind it
                break                                                        # all were counted
            total += self._behind(ref.to, chain) * (self.ends[ref.at] - ref.at if ref.all else 1)  # as often as it is taken
            if total > PARTS_MOST:                                           # one name drawn over and over
                raise NotFormatted(HUGE)                                     # its text is shown
        return total                                                         # in all

    def _behind(self, name: str, chain: "tuple[int, ...]") -> int:
        """What the part named `name` draws, worked out once, unless a part of it led back into the chain: elsewhere that
        part is drawn."""
        at, self.looks = self.named.get(name), self.looks + 1                # one more followed
        if self.looks > LOOKS_MOST:                                          # as costly to count as to draw
            raise NotFormatted(HUGE)                                         # its text is shown
        if at is None or at in chain:                                        # nowhere, or back into itself
            self.rounds += at is not None                                    # noted
            return 0                                                         # nothing
        if at in self.weights:                                               # known
            return self.weights[at]                                          # as worked out
        rounds = self.rounds                                                 # before
        made = self.weight(at, (*chain, at))                                 # its own, with what is behind it
        if rounds == self.rounds:                                            # the same wherever it is drawn
            self.weights[at] = made                                          # kept
        return made                                                          # what it draws here


def _refused(*_said: object) -> None:
    """A declared entity: a few lines may stand for gigabytes."""
    raise NotFormatted("it declares entities of its own")                    # whatever they hold


def make(source: Source) -> Made:
    """`data`: `svg`, the text to be drawn as an image."""
    text, parts = source.text.removeprefix("\ufeff"), _Parts()               # without an editor's mark
    parser = expat.ParserCreate("utf-8", " ")                                # names with their namespace
    parser.buffer_text = True                                                # a style sheet in one piece
    parser.EntityDeclHandler = _refused                                      # before any is used
    parser.StartElementHandler, parser.EndElementHandler = parts.start, parts.end  # the parts
    parser.CharacterDataHandler = parts.words                                # the style sheets
    try:
        parser.Parse(text.encode("utf-8", "replace"), True)                  # whole; nothing is fetched
    except expat.ExpatError as error:                                        # where it stops being one
        raise NotFormatted(f"it is not a well-formed SVG (line {error.lineno})") from None  # said
    if parts.root != _SVG:                                                   # no namespace, or another kind of XML
        raise NotFormatted("it is not an SVG picture")                       # a browser would not draw it
    parts.sheets()                                                           # what the style sheets lead to
    parts.weight(0)                                                          # raises when it is too much
    return Made(data={"svg": text})                                          # as it is written

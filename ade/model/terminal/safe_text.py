"""A program's own words made safe to show outside its terminal: in the list, the top bar, a notice, a question. Inside
a terminal they are the program's affair; beside the app's own words they could pass for them, or hide something.

- `one_line` is for a title or a message: what a person would not see is left out, and the rest is cut to a length.
- `escaped` is for one argument of a command that waits for a yes: nothing is left out or cut, and what a person would
  not see is written out. An argument that spells `\\u{202e}` in plain letters looks the same: the doubt is on the safe
  side.

Left to the page: to set either as text, never as HTML, and in a `<bdi>`, because Hebrew and Arabic turn around what
stands next to them; to keep apart the arguments of a command, an empty one too; and to say whose words they are, for
no cleaning tells a lie from the truth.
"""
from __future__ import annotations

import re                                                                    # blanks, and what shows nothing
import unicodedata                                                           # what each character is
from typing import Iterator                                                  # one character after the other

MARKS = 4                                                                    # accents and vowel signs on one letter: a
#                                                                              pile of them draws over the lines around
_BLANK = re.compile(r"\s")                                                   # every kind of space and of line break
_DOUBTFUL = re.compile(r"[^\S ]|(?<![^ ]) | (?![^ ])")                       # a blank that is no plain one, or that
#                                                                              stands at an end or beside another
_NOTHING = re.compile("[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180d\u180f\u2800\u3164\ufe00-\ufe0f\uffa0"
                      "\U000e0100-\U000e01ef]")                              # letters, signs and marks with no picture


def one_line(text: str, longest: int = 200) -> str:
    """A title or a message on one line, at most `longest` characters of it; empty when nothing in it can be seen."""
    seen = "".join(letter for letter, plain in _judged(_BLANK.sub(" ", text)) if plain)  # a line break is a blank
    line = " ".join(seen.split())                                            # never two together, none at the ends
    return line if len(line) <= longest else line[:longest - 1].rstrip() + "…"  # and it says that it was cut


def escaped(text: str) -> str:
    """One argument of a command, to be read before it is run."""
    shown = _DOUBTFUL.sub(lambda blank: _written(blank[0]), text)            # blanks that would not be noticed
    return "".join(letter if plain else _written(letter) for letter, plain in _judged(shown))


def _judged(text: str) -> Iterator[tuple[str, bool]]:
    """Each character, and whether a person sees it for what it is. Not so: controls, invisible formatting (changes of
    direction, joiners, tags), halves of a pair, private and unknown characters (Unicode's group C), blank letters, and
    accents (its group M) past `MARKS` or on no letter, which would land on the app's own text before them."""
    marks = MARKS                                                            # those on the letter before; none is there
    for letter in text:
        group = unicodedata.category(letter)[0]                              # its first letter names the group
        if group == "C" or _NOTHING.match(letter):                           # not there, for a person
            yield letter, False
            continue
        marks = marks + 1 if group == "M" else MARKS if letter == " " else 0  # one more; a blank carries none
        yield letter, marks <= MARKS


def _written(letter: str) -> str:
    """A character by its number."""
    return f"\\u{{{ord(letter):x}}}"

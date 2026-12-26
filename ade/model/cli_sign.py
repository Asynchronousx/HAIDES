"""The small grey sign that stands for a coding CLI, as data: one line drawn on a grid of 14 by 14, or a capital letter
for a CLI that nobody drew one for. Pure.

A drawing is the text of an SVG path and nothing else. A page gets it twice, for the two ways it draws its signs (the
setting `style`): counted in cells (`model/cli_cells`), and as the line itself, of which it reads the numbers alone
(`js/lines`), never text for its markup: a file can draw an ugly sign, and never more than that. It says no colour, no
size and no thickness: a page draws every sign alike, in the grey of the words around it, with lines as thick as its own
signs have.
"""
from __future__ import annotations

import re                                                                    # what path data is made of
from typing import Iterable                                                  # the CLIs without one

PATH_MAX = 1000                                                              # characters of a drawing
PATH = re.compile(rf"(?=[Mm])[MmZzLlHhVvCcSsQqTtAa0-9eE+\-., ]{{1,{PATH_MAX}}}")  # a path starts by going somewhere


def letters(commands: Iterable[str]) -> dict[str, str]:
    """The capital letter of each CLI that nobody drew a sign for, by its command, in the order a person sees them: the
    first letter, or digit, of the command that none before it was given; its first one all the same once all are."""
    given: dict[str, str] = {}                                               # a command → its letter
    for command in commands:
        own = [one for one in command.upper() if one.isalnum()]              # `my-cli`: M, Y, C, L, I
        free = (one for one in own if one not in given.values())             # those that no other CLI has
        given[command] = next(free, own[0] if own else "")                   # a program's name has one at least
    return given

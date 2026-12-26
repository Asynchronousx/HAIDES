"""What a program has changed in its terminal and not put back, and the text that changes a new one the same way. A page
that comes back to a running program starts from an empty terminal; the repaint that follows draws the words and none of
this, which a program says once, when it starts. Without it the mouse is dead and a pasted text goes in line by line.

A switch is kept as it is written (`?2004h`), so what is in force can be read as it stands and sent again as it is. What
counts as one, and what a soft reset takes back, is what the page's widget does (xterm.js 6.0): it is the terminal that
comes back. The keyboard levels, which it does not know, follow the two terminals they come from, kitty and xterm.

Never kept: `?2026`, a frame begun and not yet ended, which would freeze the page that is told of it; what is done once
rather than switched (`?3`, `?1048`); and what a repaint says anyway, like the colours of a text and the area that
scrolls.
"""
from __future__ import annotations

import re                                                                    # the form of each
from dataclasses import dataclass, field, replace                            # what is in force, and one change to it
from typing import Iterable                                                  # what is read

from ade.model.terminal.stream import CSI, ESC, OSC, Sequence                # what a program wrote

DEPTH = 8                                                                    # keyboard levels kept for one screen, as
#                                                                              kitty does: past them the oldest goes
TITLES = 10                                                                  # titles put aside, as xterm does
_FRAME = (b"?2026h", b"?2026l")                                              # every second sequence of a busy program
_ALTERNATE = ("?47", "?1047", "?1049")                                       # one switch under three names
_MOUSE = ("?9", "?1000", "?1002", "?1003")                                   # what is told of the mouse: one at a time
_MOUSE_FORM = ("?1006", "?1016")                                             # and how it is written: one at a time
_NEW = {"?1": "l", "?6": "l", "?7": "h", "?12": "", "?25": "h", "?45": "l", "?66": "l", "?1004": "l", "?2004": "l",
        "4": "l", "20": "l",                                                 # how each stands in a new terminal; the
        #                                                                      blink (`?12`) is the page's own setting
        "?1007": "l", "?2027": "l", "?2031": "l"}                            # not the widget's: the wheel as arrows,
#                                                                              whole letters, news of other colours
_SOFT = ("?1", "?6", "?7", "?25", "?45", "?66", "?1004", "?2004", "4")       # what a soft reset takes back
_SWITCH = re.compile(r"(\??)([0-9;]+)([hl])")                                # one or more, on or off
_LEVEL = re.compile(r"([<=>])([0-9]{0,6})(?:;([0-9]{0,6}))?u")               # kitty's: pop, set, push
_OTHER_KEYS = re.compile(r">(?:4(?:;([0-9]?))?)?m|>4n")                      # xterm's `modifyOtherKeys`
_SHAPE = re.compile(r"0*([1-7]?) q")                                         # the cursor's; 0 and 7: a new terminal's
_ASIDE = re.compile(r"(22|23)(?:;[02]?(?:;0?)?)?t")                          # the title put aside, and taken back
_COLOUR = re.compile("#(?:[0-9a-fA-F]{3}){1,4}|rgb:(?:%s)" % "|".join(       # a colour as the widget reads one
    "/".join(["[0-9a-fA-F]{%d}" % digits] * 3) for digits in range(1, 5)))   # each part with as many digits
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")                               # what would end a title sent again


@dataclass(frozen=True)
class Modes:
    """What is in force in one terminal; in a new one nothing is."""
    alternate: str = ""                                                      # `?1049h`: the second screen is shown
    switches: tuple[str, ...] = ()                                           # what is not as in a new terminal
    mouse: str = ""                                                          # `?1003h`: what is told of the mouse
    mouse_form: str = ""                                                     # `?1006h`: how
    keys: tuple[int, ...] = ()                                               # this screen's keyboard levels, the last
    #                                                                          in force; none: a plain keyboard
    other_keys: tuple[int, ...] = ()                                         # those of the screen that is not shown
    modify_other: str = ""                                                   # `>4;2m`: xterm's own level
    cursor: str = ""                                                         # `1 q`: its shape
    cursor_colour: str = ""                                                  # `#ffffff`: as it was given
    title: str = field(default="", repr=False)                               # the window's, in the program's words
    titles: tuple[str, ...] = field(default=(), repr=False)                  # put aside, the last on top


def apply(modes: Modes, sequences: Iterable[Sequence]) -> Modes:
    """The modes after what a program wrote, one sequence after the other."""
    for found in sequences:                                                  # in order: the last word wins
        if found.body in _FRAME:                                             # never kept, so not even looked at
            continue
        if found.kind == CSI:                                                # nearly all the others
            modes = _csi(modes, found.body.decode("ascii"))                  # the reader lets nothing else through
        elif found.kind == OSC:                                              # the title, the cursor's colour
            modes = _osc(modes, *found.body.decode("utf-8", "replace").partition(";")[::2])
        elif found.kind == ESC and found.body in (b"=", b">"):               # the keypad, in its older form
            modes = _switched(modes, "?66", "h" if found.body == b"=" else "l")
        elif found.kind == ESC and found.body == b"c":                       # a full reset (RIS)
            modes = Modes()                                                  # everything goes, the title as well
    return modes


def replay(modes: Modes) -> bytes:
    """What puts a new terminal in the same state; empty if nothing is changed. The alternate screen goes first: what
    belongs to one screen, like the keyboard levels, then reaches the right one. Not in it, for the page's terminal has
    no place for them: the levels of the screen that is not shown, and the titles put aside."""
    said = [modes.alternate, *modes.switches, modes.mouse, modes.mouse_form,  # every part is one of our own spellings
            *(f">{level}u" for level in modes.keys), modes.modify_other, modes.cursor]
    text = "".join(f"\x1b[{one}" for one in said if one)                     # what is not changed is not said
    if modes.cursor_colour:                                                  # it was given one
        text += f"\x1b]12;{modes.cursor_colour}\x1b\\"
    if modes.title:                                                          # it has one
        text += f"\x1b]2;{modes.title}\x1b\\"                                # no control character is in it
    return text.encode()


def _csi(modes: Modes, body: str) -> Modes:
    """After one CSI; one that is no mode leaves them as they are."""
    if switch := _SWITCH.fullmatch(body):                                    # by far the most common
        for number in switch[2].split(";"):                                  # each on its own, in order
            modes = _switched(modes, switch[1] + number.lstrip("0"), switch[3])
    elif level := _LEVEL.fullmatch(body):                                    # the kitty protocol
        modes = replace(modes, keys=_levels(modes.keys, level[1], level[2], level[3]))
    elif other := _OTHER_KEYS.fullmatch(body):                               # none and 0 are a new terminal's
        modes = replace(modes, modify_other=f">4;{other[1]}m" if (other[1] or "0") != "0" else "")
    elif shape := _SHAPE.fullmatch(body):                                    # a block, a line or a bar, blinking or not
        modes = replace(modes, cursor=f"{shape[1]} q" if shape[1] not in ("", "7") else "")
    elif aside := _ASIDE.fullmatch(body):                                    # a program's first and last words
        if aside[1] == "22":                                                 # put aside
            modes = replace(modes, titles=(*modes.titles, modes.title)[-TITLES:])
        elif modes.titles:                                                   # taken back, if there is one
            modes = replace(modes, title=modes.titles[-1], titles=modes.titles[:-1])
    elif body == "!p":                                                       # a soft reset (DECSTR)
        kept = tuple(one for one in modes.switches if one[:-1] not in _SOFT)  # the screen and the mouse stay
        modes = replace(modes, switches=kept, keys=(), other_keys=(), modify_other="", cursor="")
    return modes


def _switched(modes: Modes, name: str, letter: str) -> Modes:
    """After one switch goes on (`h`) or off (`l`)."""
    said = name + "h" if letter == "h" else ""                               # for those that are on or not there
    if name in _NEW:                                                         # one of the plain ones
        kept = tuple(one for one in modes.switches if one[:-1] != name)      # without its last word
        return replace(modes, switches=kept if letter == _NEW[name] else (*kept, name + letter))
    if name in _MOUSE:                                                       # any of them off: nothing is told
        return replace(modes, mouse=said)
    if name in _MOUSE_FORM:                                                  # and either of them off: the old form
        return replace(modes, mouse_form=said)
    if name in _ALTERNATE and bool(said) != bool(modes.alternate):           # the other screen is shown
        return replace(modes, alternate=said, keys=modes.other_keys, other_keys=modes.keys)
    return modes                                                             # already there, or none of ours


def _levels(keys: tuple[int, ...], verb: str, first: str, second: str | None) -> tuple[int, ...]:
    """The keyboard levels of a screen after one of the protocol's three verbs."""
    if verb == "<":                                                          # taken off: one, or as many as it says
        return keys[:max(0, len(keys) - int(first or 1))]
    level = int(first or 0) & 31                                             # the five there are
    if verb == ">":                                                          # put on top
        return (*keys, level)[-DEPTH:]
    now = keys[-1] if keys else 0                                            # the one in force is changed
    changed = {1: level, 2: now | level, 3: now & ~level}                    # to this, with this, without this
    return (*keys[:-1], changed.get(int(second or 1), now))


def _osc(modes: Modes, number: str, text: str) -> Modes:
    """After one OSC: the title, or the cursor's colour."""
    if number in ("0", "2"):                                                 # 1 is an icon's name
        return replace(modes, title=_CONTROL.sub("", text))
    if number == "12" and _COLOUR.fullmatch(text):                           # a question is not one
        return replace(modes, cursor_colour=text)
    return replace(modes, cursor_colour="") if number == "112" else modes    # the palette's again

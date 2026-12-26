"""Whether a person has typed something in a session's terminal and not sent it yet, whether they have sent anything in
it at all, and whether something of the program's own may stand open since their last key. Closing that terminal would
throw the first away, so the app never does; what was sent may still be under way in a program that says nothing of
itself; and into a menu nothing is ever typed for them. Pure, and known from the kind of what is typed alone: nothing of
it is kept.

- **Text** waits from its first letter: a letter, a new line that is not Enter, anything pasted. As many erasing keys as
  letters take it away again, as long as nothing else was pressed among them.
- **Enter** sends it; inside a pasted text it is a line of it. With nothing typed before it, it sends nothing: it takes
  a line of the program's own menu, as the one that asks about a new folder.
- **Everything else says nothing of the text**: the arrows, Escape and the control keys, whose effect only the program
  knows. A person who empties the line with one of them leaves a terminal that stays open, never one that is closed with
  their words in it. Escape too: not every program empties its line with it.
- **On an empty line most of them type nothing** and count for nothing: the arrows to the sides and down, Escape, Home,
  End, Delete; Page Up, Page Down and Shift with Tab count nowhere. The arrow up may bring an older prompt back, whose
  words then stand there: it counts until as many arrows down, or a turn that begins. So may an Escape that ends a turn
  over which the person has sent a line (`queued`): some programs give back what they had not taken yet.
- **Something may stand open** (`stirred`) after a control key, Tab or Alt with a key, and after every Enter: it may
  have taken a line of a menu, as a file's name behind `@`, and then the words before it still stand there unsent. As
  many Escapes close what was opened so, but for an Enter behind words. It is over once the program
  begins to work (`begun`). Work that was under way at that key ends it only after a line of plain words, which opened
  no menu; after a line with a sign in it, as a path, once the CLI's record holds as many such lines, given to it while
  it worked (`steers`): then each was sent.
- **What is not typed at all** counts for nothing: the mouse, the window coming to the front, an answer of the page's.
"""
from __future__ import annotations

import re                                                                    # the kinds of what a terminal sends
from dataclasses import dataclass, replace                                   # what is known

CUT_MAX = 32                                                                 # digits and signs of a key, at most
_KINDS = re.compile(rb"""
      (?P<begin>\x1b\[200~) | (?P<end>\x1b\[201~)  # a pasted text, from here to there
    | (?P<line>\n|\x1b\r)  # a new line, not sent: Alt with Enter too
    | (?P<sent>\r)  # Enter
    | (?P<aside>\x1b\[M[\s\S]{3} | \x1b\[<[0-9;]*[Mm] | \x1b\[[IO] | \x1b\[[?>=]?[0-9;]*[cnR]
              | \x1b[\]P_^X][^\x07\x1b]*(?:\x07|\x1b\\))  # the mouse; to the front; an answer to the program
    | (?P<erased>[\x7f\x08])  # one letter less
    | (?P<other>\x1b\[[0-?]*[ -/]*[@-~] | \x1bO[ -~] | \x1b[ -~]?  # arrows and the like; Alt with a key
              | [\x00-\x1f])  # a control key, Tab
    | (?P<text>[^\x00-\x1f\x7f]+)  # letters, in any alphabet
""", re.VERBOSE)
_CUT = re.compile(rb"\x1b(?:\[[0-?]{0,%d}|\[M[\s\S]{0,2}|O)$" % CUT_MAX)     # the start of a key, and not Escape alone
_STILL = re.compile(rb"\x1b\[(?:[56](?:;[0-9]+)?~|Z)")                         # a page up or down, Shift with Tab: they
#                                                                              change no line and open nothing
_IDLE = re.compile(rb"\x1b(?:\[|O)(?:[0-9]*(?:;[0-9]+)?[BCDFH]|[13478](?:;[0-9]+)?~)")  # those that do nothing to an
#                                                                              empty line: ↓ → ←, End, Home, Delete
_UP = re.compile(rb"\x1b(?:\[|O)(?:1;[0-9]+)?A")                              # it may bring an older prompt back
_DOWN = re.compile(rb"\x1b(?:\[|O)(?:1;[0-9]+)?B")                            # and this one takes it away again
_ESCAPE = b"\x1b"
_SIGNS = b"/!@#$%&?:;~\\"                                                    # what a command of a program's own begins with
_ANYWHERE = b"/@#$"                                                          # what opens a menu in the middle of a line


@dataclass(frozen=True)
class Typed:
    """What is known of a terminal's line; a new one is empty."""
    waiting: bool = False                                                    # something is typed and not sent
    sent: bool = False                                                       # a line of theirs was, at least once
    pasting: bool = False                                                    # inside a pasted text
    cut: bytes = b""                                                         # the start of a key, its end still to come
    letters: int = 0                                                         # how many erasing keys empty the line; -1: not
    #                                                                          known
    command: bool = False                                                    # the line may be no plain words
    stirred: bool = False                                                    # a menu may be open since their last key
    open: int = 0                                                            # how many Escapes close it; -1: none does
    recalled: int = 0                                                        # how many prompts back the line may be
    queued: bool = False                                                     # a line was sent since the work began
    lasting: bool = False                                                    # and work under way does not end it
    sign: bool = False                                                       # the line holds a sign that may open one
    steers: int = 0                                                          # Enters behind such a line since the work
    #                                                                          began; -1: something else opened one


def after(typed: Typed, data: bytes, works: bool = False) -> Typed:
    """What is known once a person has sent `data` to the program, which works at that moment or does not."""
    data = typed.cut + data                                                  # a key cut in two is whole again
    cut = _CUT.search(data)                                                  # and one may be cut at this end
    if cut is not None:                                                      # its end comes with the next bytes
        data = data[:cut.start()]                                            # until then it is no key
    typed = replace(typed, cut=cut[0] if cut else b"")
    for found in _KINDS.finditer(data):                                      # one key after the other
        typed = _key(typed, "text" if typed.pasting and found.lastgroup != "end" else found.lastgroup, found[0], works)
    return typed


def begun(typed: Typed, anew: bool) -> Typed:
    """What is known while the program works, `anew` when it did not a moment ago: whatever was open is not any more, and
    a text that waits stands. A menu can open over work that goes on."""
    if typed.lasting and not anew:
        return typed
    return replace(typed, stirred=False, open=0, recalled=0, queued=typed.queued and not anew, lasting=False,
                   command=typed.waiting and typed.command, steers=0)


def pressed(data: bytes) -> bool:
    """Whether any of this was a person's key: not the mouse alone, nor an answer of the page's."""
    return any(found.lastgroup != "aside" for found in _KINDS.finditer(data))


def enters(data: bytes) -> bool:
    """Whether a person pressed Enter in this, and not only inside a pasted text."""
    pasting = False
    for found in _KINDS.finditer(data):
        if found.lastgroup in ("begin", "end"):
            pasting = found.lastgroup == "begin"
        elif found.lastgroup == "sent" and not pasting:
            return True
    return False


def signed(text: str) -> bool:
    """Whether a line may have opened a menu: it begins with a sign, or holds one that opens it anywhere."""
    line = text.strip().encode()
    return line[:1] in tuple(bytes((one,)) for one in _SIGNS) or any(byte in _ANYWHERE for byte in line)


def _key(typed: Typed, kind: str, key: bytes, works: bool) -> Typed:
    """What is known after one key of this kind."""
    if kind in ("begin", "end"):                                             # the edges of a pasted text
        return replace(typed, pasting=kind == "begin")
    if kind in ("text", "line"):                                             # its own lines are text as well
        count = sum(byte & 0xC0 != 0x80 for byte in key)                     # letters, not bytes
        first = not typed.waiting and key[:1] in _SIGNS and key[:1] != b""   # it begins a line
        opens = first or any(byte in _ANYWHERE for byte in key)
        return replace(typed, waiting=True, command=typed.command or opens, sign=typed.sign or opens,
                       letters=typed.letters + count if typed.letters >= 0 else -1)
    if kind == "sent":                                                       # Enter: the line is empty again, or a menu
        steers = typed.steers                                                # one that takes a menu's line sends nothing
        if not works:                                                        # it begins a turn, or takes a menu's line
            steers = -1
        elif typed.sign and steers >= 0:
            steers += 1
        elif typed.command or not typed.waiting and steers == 0:             # an arrow among the letters; an empty line
            steers = -1
        return replace(typed, waiting=False, sent=typed.sent or typed.waiting, letters=0, command=False,  # took it
                       open=-1 if typed.waiting or typed.recalled or typed.open < 0 else typed.open + 1, recalled=0,
                       queued=works and (typed.queued or typed.waiting),
                       stirred=True, lasting=typed.lasting or typed.command or not typed.waiting, sign=False, steers=steers)
    if kind == "erased":
        left = typed.letters - 1 if typed.letters > 0 else typed.letters     # -1 stays: nobody knows
        return replace(typed, letters=left, waiting=typed.waiting and left != 0, command=typed.command and left != 0,
                       sign=typed.sign and left != 0)
    if kind != "other" or _STILL.fullmatch(key):                             # nobody pressed it, or it did nothing
        return typed
    if typed.waiting:                                                        # among letters: the program alone knows
        return replace(typed, letters=-1, command=True)
    if works and typed.queued and key == _ESCAPE:                            # what waited may be in the line again
        return replace(typed, stirred=True, open=-1, lasting=True, steers=-1)
    return _on_empty(typed, key)


def _on_empty(typed: Typed, key: bytes) -> Typed:
    """What is known after a key that is no letter, on a line with nothing typed in it."""
    if _UP.fullmatch(key):                                                   # an older prompt may stand there now
        return replace(typed, stirred=True, recalled=typed.recalled + 1, lasting=True, steers=-1)
    if _DOWN.fullmatch(key) and typed.recalled:
        return _closed(replace(typed, recalled=typed.recalled - 1))
    if key == _ESCAPE and typed.open > 0:                                    # the last thing that was opened
        return _closed(replace(typed, open=typed.open - 1))
    if key == _ESCAPE or _IDLE.fullmatch(key):
        return typed
    return replace(typed, stirred=True, open=typed.open + 1 if typed.open >= 0 else -1, lasting=True, steers=-1)


def _closed(typed: Typed) -> Typed:
    """The same, as nothing is open any more once nothing is left of either kind."""
    if typed.open or typed.recalled:
        return typed
    return replace(typed, stirred=False, lasting=False, steers=0)

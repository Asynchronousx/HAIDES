"""What a program said of itself in one terminal, for the check of a coding CLI: every state in its order, where a row
shows the last one alone, and each report that counted for nothing, with the reason. Pure: the bytes are the caller's.

Everything is read by the app's own readers (`model/terminal`), one report at a time, so that the check never takes one
that the app would pass over. Only the reason is found here: the readers ignore in silence, as the two protocols ask.
"""
from __future__ import annotations

import re                                                                    # an instant, a process
from dataclasses import dataclass, replace                                   # what was heard; one more word
from typing import Callable, Iterable                                        # whose process it is; what was read

from ade.model.terminal import program_resume as resume                      # how it can be brought back
from ade.model.terminal import program_status as status                      # what it does
from ade.model.terminal.last_words import visible                            # what can be read of what it drew
from ade.model.terminal.safe_text import one_line                            # its words, made safe
from ade.model.terminal.stream import OSC, Sequence                          # one of its sequences

SHOWN = 60                                                                   # characters of a report that is quoted
SCREEN_MAX = 8192                                                            # of what it drew last
KEPT_MAX = 64                                                                # words, and reasons: a program that says
                                                                             # the same thing for ever is no list
_ASKS = b"7501;?"                                                            # «does this terminal take reports?»
_TIME = re.compile(rb"(?:^|:)time=([0-9]{1,15})(?::|$)")                     # when it says it signed
_CLEARS = re.compile(rb"(?:^|:)[ \t]*(?:state=clear|clear=1)[ \t]*(?::|$)")  # it takes back what it said
_PID = re.compile(rb"(?:^|:)pid=[1-9][0-9]*(?::|$)")                         # whose line it is


@dataclass(frozen=True)
class Said:
    """One word of what it does."""
    state: str                                                               # one of the protocol's five
    kind: str | None = None                                                  # what it waits for, when it says so
    id: str = ""                                                             # the part of it that says so; "": itself


@dataclass(frozen=True)
class Heard:
    """All of one terminal, so far."""
    asked: bool = False                                                      # whether its terminal takes reports
    said: tuple[Said, ...] = ()                                              # its states, each when it was another
    title: str = ""                                                          # what it called its session last
    lost: tuple[str, ...] = ()                                               # reports of a state that are none, quoted
    progress: bool = False                                                   # it drew a progress bar (OSC 9;4)
    ways: tuple[resume.Resume, ...] = ()                                     # how it said it can be brought back
    refused: tuple[str, ...] = ()                                            # why another such line did not count
    letters: int = 0                                                         # letters and digits it drew: a frame of
                                                                             # lines around nothing is nothing to read
    screen: str = ""                                                         # what it drew last, its words alone

    @property
    def states(self) -> tuple[str, ...]:
        """Its states in their order, one for as long as it stood, whichever part of it said so."""
        words = [one.state for one in self.said]
        return tuple(word for word, before in zip(words, ["", *words]) if word != before)

    def shows(self, text: str) -> bool:
        """Whether the first line of `text` that says something is among the last it drew. Blanks do not count: a
        program puts each word where it wants it, and breaks a line where its window ends."""
        first = next(filter(None, ("".join(line.split()) for line in text.splitlines())), "")[:SHOWN]
        return bool(first) and first in "".join(self.screen.split())


@dataclass(frozen=True)
class Terminal:
    """What has to be known of a terminal to judge a line that is signed for it."""
    token: str                                                               # what its first program was given
    now: float                                                               # seconds since the epoch
    own: Callable[[int], bool]                                               # whether a process is that program
    windows: bool = False                                                    # whose paths it writes


def after(heard: Heard, found: Iterable[Sequence], drawn: bytes, terminal: Terminal) -> Heard:
    """What is heard once `found` was read, the whole sequences in `drawn`."""
    for one in found:                                                        # in their order
        if one.kind != OSC:                                                  # nothing else is a word of its own
            continue
        if one.body.startswith(b"7501;"):
            heard = _of_state(heard, one)
        elif one.body.startswith(b"9;4"):                                    # it stands in while no state was told
            heard = replace(heard, progress=heard.progress or bool(status.apply(status.Records(), [one]).kept))
        elif one.body.startswith(b"7577;"):
            heard = _of_return(heard, one, terminal)
    seen = visible(drawn)
    return replace(heard, letters=heard.letters + sum(map(str.isalnum, seen)),
                   screen=(heard.screen + seen)[-SCREEN_MAX:])


def _of_state(heard: Heard, one: Sequence) -> Heard:
    """After a report of a state, or the question whether they are taken."""
    if one.body == _ASKS:                                                    # it hears the answer at once
        return replace(heard, asked=True)
    if one.body[:6] == _ASKS or _CLEARS.search(one.body[5:]):                # our own answer; it takes a word back
        return heard
    told = status.apply(status.Records((), True), [one]).kept                # as if nothing had been said before
    if not told:                                                             # it is ignored whole
        return replace(heard, lost=_more(heard.lost, one_line(one.body[5:].decode("utf-8", "replace"), SHOWN)))
    word = Said(told[0].state, told[0].kind, told[0].id)
    last = next((said for said in reversed(heard.said) if said.id == word.id), None)  # what that part said before
    return replace(heard, said=heard.said if word == last else (*heard.said, word)[-KEPT_MAX:],
                   title=one_line(told[0].title or "") or heard.title)       # it stands until there is another


def _of_return(heard: Heard, one: Sequence, terminal: Terminal) -> Heard:
    """After a line that says how it can be brought back."""
    read = resume.apply(resume.Resumes(), [one], terminal.token, terminal.now, terminal.windows)
    if read.kept and terminal.own(read.kept[0].pid):                         # it counts
        return replace(heard, ways=_more(heard.ways, read.kept[0]))
    if read.times and _CLEARS.search(one.body[5:]):                          # signed: it can be brought back no more
        return replace(heard, ways=())
    return replace(heard, refused=_more(heard.refused, _why(one, read, terminal)))


def _why(one: Sequence, read: resume.Resumes, terminal: Terminal) -> str:
    """Why a line does not count, in the order in which the app looks: its checksum, its time, its words, its sender."""
    if read.kept:                                                            # whole and signed, by somebody else
        return (f"it came from process {read.kept[0].pid}, which is not the program in the terminal: a command it runs "
                "has the token too, and does not count")
    if read.times:                                                           # signed, in time
        return ("it is signed, and it is not whole: argv needs the program's name or its whole path first, each word "
                "in base64, and cwd a whole path")
    said = _TIME.search(one.body[5:])                                        # ignored: for its time, or its checksum
    if _PID.search(one.body[5:]) is None:
        return "it names no process: pid is the number of the program in the terminal"
    if said is None:
        return "it has no time: time is the seconds since 1970, now"
    if abs(int(said[1]) - terminal.now) > resume.WINDOW:
        return f"its time is {abs(int(said[1]) - terminal.now):.0f} seconds off, and {resume.WINDOW} are allowed"
    return ("its checksum is wrong: mac is the SHA-256, in hexadecimal digits, of what stands between 7577; and :mac=, "
            f"then a colon, then the value of {resume.TOKEN_NAME}")


def _more(kept: tuple, one: object) -> tuple:
    """These and one more, the last word last; the same one again is not two."""
    return (*(other for other in kept if other != one), one)[-KEPT_MAX:]

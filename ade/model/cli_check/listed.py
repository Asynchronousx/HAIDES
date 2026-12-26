"""What the check of a coding CLI says of one that lists its sessions itself: one finding (`findings`) for each thing
HAIDES does with such a CLI, from what its own lines did to one session. Pure: `usecases/check_listed` runs them.

What became of the session is judged by the list alone, since that is all HAIDES knows of it: a line that ends well and
changes nothing there is a no.
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # the facts; one more word

from ade.model.cli_check.examples import EXAMPLES                            # how a missing part of the file is written
from ade.model.cli_check.findings import (AGAIN, ASKED, GOES_ON, MODELS, SAYS, SIGNED, STATES_MAX, VIEW, WAITS,  # what
                                          WORDS_MAX, Finding, Opened, Printed, absent, broke, last_line, typed, untried)
from ade.model.cli_check.findings import KINDS as WAITS_FOR                  # what a session waits for, in a sentence
from ade.model.cli_check.heard import KEPT_MAX, Heard, Said                  # what it said, word after word
from ade.model.cli_description import Description                            # what its file says
from ade.model.cli_sessions import STOPPED                                   # it does not run
from ade.model.held.entry import KINDS                                       # what one waits for, as its row has it
from ade.model.path_form import LINUX, same                                  # a folder, however it is written
from ade.model.row import Row                                                # a session
from ade.model.settings import POLL_VISIBLE_S                                # how often its list is asked for
from ade.model.terminal.program_status import BLOCKED, IDLE                  # what a session does
from ade.model.terminal.safe_text import one_line                            # a CLI's words, made safe

LISTS, BEGINS = "lists its sessions, wherever they were started", "starts a session"
READS, STOPS, DELETES = "its last output can be read", "can be stopped", "can be deleted"
OF_ONE = (SAYS, WAITS, AGAIN, GOES_ON, READS, STOPS, DELETES)                # what is seen of the session it starts
WHAT = (LISTS, BEGINS, *OF_ONE, VIEW, MODELS, SIGNED)                        # in the order they are told
NEEDED = (BEGINS, SAYS)                                                      # without these two it is of little use

LIST, STATE, REASON = "[sessions] list", "[sessions] state", "[sessions] reason"  # by which part of the file
ATTACH, OUTPUT, STOP, DELETE = (f"[sessions] {line}" for line in ("attach", "output", "stop", "delete"))
MEND = "correct that entry, or what the file says of it: as long as there is one, HAIDES starts no session"
NO_MORE, UNREAD = "its list has it no more", "its entry in the list cannot be read"  # why nothing can be done to one


@dataclass(frozen=True)
class Read:
    """One answer of its list."""
    rows: tuple[Row, ...] = ()                                               # the sessions in it
    bad: tuple[str, ...] = ()                                                # why an entry of it is none, for each
    took: float = 0.0                                                        # seconds
    why: str = ""                                                            # it holds no list: why, in words

    @property
    def wrong(self) -> str:
        """Why it cannot be relied on, in words; empty for one that was read whole."""
        if not self.bad:
            return one_line(self.why, WORDS_MAX)
        count = len(self.rows) + len(self.bad)
        return f"{len(self.bad)} of its {count} entries cannot be read: {one_line(self.bad[0], WORDS_MAX)}"

    def of(self, id: str) -> Row | None:
        """The session of this id; None when it is not there."""
        return next((row for row in self.rows if row.key == id), None)


@dataclass(frozen=True)
class New:
    """What its list has more than it had."""
    before: Read                                                             # what it had
    after: Read                                                              # what it has
    folder: str                                                              # where a session was started meanwhile
    host: str = LINUX                                                        # how its system writes a path

    @property
    def rows(self) -> tuple[Row, ...]:
        """Every new one."""
        return tuple(row for row in self.after.rows if self.before.of(row.key) is None)

    @property
    def here(self) -> tuple[Row, ...]:
        """The new ones in that folder: the app opens the one, and none of several."""
        return tuple(row for row in self.rows if same(row.cwd, self.folder, self.host))


@dataclass(frozen=True)
class Begun:
    """How a session was started."""
    opened: Opened                                                           # its line, in a terminal of its own
    new: New                                                                 # what its list then had more


@dataclass(frozen=True)
class Look:
    """The session shown once by its `attach` line, until its window was closed."""
    opened: Opened                                                           # how that went
    after: str = ""                                                          # what had been done to it before, in words
    shown: bool | None = None                                                # the prompt is on its screen; None: it was
                                                                             # given none


@dataclass(frozen=True)
class Act:
    """What one of its lines did to the session."""
    printed: Printed                                                         # how it ended
    after: Read                                                              # the list then


def heard(before: Heard, id: str, read: Read) -> Heard:
    """What its list has said of a session so far, once it was read again: each state when it is another, the name it
    has now, and why it could not be read when it was not there."""
    row = read.of(id)
    if row is None:
        return replace(before, lost=(read.wrong,) if read.wrong else ())
    word = Said(row.state, next((kind for kind, waits in KINDS.items() if waits == row.waiting_for), None))
    said = before.said if before.said[-1:] == (word,) else (*before.said, word)[-KEPT_MAX:]
    return replace(before, said=said, title=row.name or before.title, letters=1)  # a word of its own is something to
    #                                                                          read


# ---- the list, and a start ----------------------------------------------------------------------------------------
def lists(described: Description, read: Read) -> Finding:
    """Its list can be read, whole."""
    line = typed((described.program, *described.sessions.listed))
    if read.why:
        return Finding(LISTS, False, read.wrong, "print all of them as one JSON answer, and end with the code 0; where "
                                                 "there is none, an empty list", LIST)
    if read.bad:
        return Finding(LISTS, False, f"{line} was read, and {read.wrong}", MEND, LIST)
    often = "" if read.took <= POLL_VISIBLE_S else \
        f", and it is asked for every {POLL_VISIBLE_S:.0f} seconds: it should be quicker"
    return Finding(LISTS, True, f"{line} listed {len(read.rows) or 'none'} in {read.took:.1f} s{often}", by=LIST)


def begins(described: Description, before: Read, begun: Begun | None, prompted: bool) -> Finding:
    """A session is started out of sight, and the list tells which one it is. `begun` is None when that was not
    tried: the list could not be read `before`, or the file has no line for it."""
    by = f"[sessions] {'prompt' if prompted else 'start'}"
    if begun is None and before.wrong:                                       # the app starts none then
        return untried(BEGINS, by, "its list cannot be read")
    if begun is None:
        only = described.sessions.prompt is not None                         # one that begins with a prompt
        return Finding(BEGINS, False, f"no line is named that starts one{' without a prompt' if only else ''}",
                       f"{'give a --prompt, or name one' if only else 'name one'}: [sessions] "
                       f"{EXAMPLES['sessions.start']}", by)
    line, ends = typed(begun.opened.line), "it has to end with the code 0 once the session is in the list"
    if begun.opened.why or begun.opened.code:                                # it never ran, or says that it failed
        return Finding(BEGINS, False, begun.opened.failed, f"run the same line in a terminal to see why; {ends}", by)
    if not begun.opened.ended:
        last = last_line(begun.opened.heard.screen)                          # it asks something, perhaps
        return Finding(BEGINS, False, f"{line} was still open after {begun.opened.lived:.0f} s"
                                      f"{last and f', its last words: «{last}»'}",
                       f"{ends}, and the session goes on by itself; where it asks something first, --folder names a "
                       "folder that it knows", by)
    if begun.new.after.wrong:
        return Finding(BEGINS, False, f"{line} ended with the code 0, and then {begun.new.after.wrong}", MEND, by)
    if len(begun.new.here) != 1:
        return Finding(BEGINS, False, f"{line} ended with the code 0, and its list had {_not_one(begun.new)}",
                       "list the session before the line ends, as one, with the folder it was started in, its links "
                       "followed", by)
    return Finding(BEGINS, True, f"{line} ended after {begun.opened.lived:.1f} s, and its list had it as "
                                 f"{begun.new.here[0].key}", by=by)


def _not_one(new: New) -> str:
    """What was new in the list where one session in that folder should have been."""
    if new.here:
        return f"{len(new.here)} new sessions in {new.folder}: which one it is nobody can tell"
    return f"the new one in {new.rows[0].cwd}, and it was started in {new.folder}" if new.rows else \
        f"no new session in {new.folder}"


# ---- what it says of the session ----------------------------------------------------------------------------------
def says(told: Heard, gone: bool, prompted: bool) -> Finding:
    """Its list has the state of the moment. `gone`: at last it had the session no more."""
    states = told.states
    said = f"its list said {', '.join(states[-STATES_MAX:])}"
    if told.lost:
        return Finding(SAYS, False, f"{said}, and then {told.lost[-1]}", MEND, STATE)
    if gone:
        return Finding(SAYS, False, f"{said}, and then had the session no more", "keep a session in the list until it "
                       "is deleted, one that does not run too", STATE)
    if prompted and not set(states) - {IDLE, STOPPED}:                       # neither at work nor done with it
        return Finding(SAYS, False, f"{said}, and never that it was at work on the prompt",
                       "the state has to be the one of the moment at which the list is asked for: working from the "
                       "first word of a prompt to the end of the turn", STATE)
    more = (f"«{told.title}» is what it calls the session" if told.title else "",
            "" if prompted else "the states of a turn are seen with --prompt")
    return Finding(SAYS, True, "; ".join(filter(None, (said, *more))), by=STATE)


def waits(told: Heard, prompted: bool) -> Finding:
    """Its list tells that a session needs the person."""
    asks = [said.kind for said in told.said if said.state == BLOCKED]
    if asks:                                                                 # with no reason the row says «needs you»
        what = f"for {WAITS_FOR[asks[0]]}" if asks[0] else \
            "and not what for: a word that means permission, question or auth would tell"
        return Finding(WAITS, True, f"its list said that it waits {what}", by=REASON)
    if prompted:
        return Finding(WAITS, False, "nothing made it wait in this turn, or its list did not say so",
                       "the state is a word that means blocked for as long as it waits; a --prompt that it has to ask "
                       "about shows it here", REASON)
    return Finding(WAITS, False, "nothing made it wait, since no turn was tried", ASKED, REASON)


# ---- its window ---------------------------------------------------------------------------------------------------
def again(looks: tuple[Look, ...]) -> Finding:
    """A session is shown by a line that is run whenever a person looks at it, whatever was done to it meanwhile."""
    for look in looks:
        if look.opened.blank:
            return Finding(AGAIN, False, f"{look.after}{', ' if look.after else ''}{look.opened.blank}",
                           "the line has to show the session of that id, one that was stopped too, and to stay until "
                           "its window is closed", ATTACH)
    after = " and ".join(look.after for look in looks if look.after)
    lost = any(look.shown is False for look in looks)
    screen = ", and the prompt is not on its screen: look whether it is the same session" if lost else \
        ", with the prompt on its screen" if looks[0].shown else ""
    return Finding(AGAIN, True, f"{typed(looks[0].opened.line)} opened it{after and f', and again {after}'}{screen}",
                   by=ATTACH)


def goes_on(before: Row, look: Look, after: Read) -> Finding:
    """The window shows the session and does not carry it. `before`: the session as the window was opened."""
    row = after.of(before.key)
    own = "the work has to go on in a process of its own (setsid), which the end of a terminal does not reach"
    if look.opened.blank:
        return untried(GOES_ON, ATTACH, "its window did not open")
    if row is None:
        return Finding(GOES_ON, False, f"after its window had been closed {after.wrong or 'its list had it no more'}",
                       own, ATTACH)
    if row.state == STOPPED != before.state or before.pid is not None and row.pid is None:
        return Finding(GOES_ON, False, "it did not run any more after its window had been closed", own, ATTACH)
    if before.state == BLOCKED != row.state:                                 # nobody is called any more
        return Finding(GOES_ON, False, "it waited for a person when its window was closed, and its list said "
                                       f"{row.state} after that", "keep the question while no window is open", ATTACH)
    return Finding(GOES_ON, True, f"its list had it still after its window had been closed, and said {row.state}",
                   by=ATTACH)


# ---- what can be done to it ---------------------------------------------------------------------------------------
def reads(printed: Printed | None, prompted: bool) -> Finding:
    """What it showed last, without opening it. `printed` is None where the file has no line for it."""
    if printed is None:
        return _no_line(READS, "output", "prints it", OUTPUT)
    if printed.code != 0:
        return Finding(READS, False, broke(printed), "the line has to print it and end with the code 0", OUTPUT)
    line, last = typed(printed.line), last_line(printed.text)
    if not last and prompted:
        return Finding(READS, False, f"{line} printed nothing", "print what the session showed last, as text", OUTPUT)
    return Finding(READS, True, f"{line} printed " + (f"it, and last «{last}»" if last else
                                                      "nothing, as nothing has been said in it yet"), by=OUTPUT)


def stops(named: bool, before: Row, act: Act | None) -> Finding:
    """Its work is ended, and it stays. `named`: the file has a line for it; `act` is None when it was not run."""
    if not named:
        return _no_line(STOPS, "stop", "ends its work", STOP)
    if act is None:                                                          # the app offers it for none of these
        return Finding(STOPS, False, "its list names no process that runs it, and HAIDES stops only what runs",
                       f"name the key of its process: [sessions] {EXAMPLES['sessions.process']}", STOP)
    if act.printed.code != 0:
        return Finding(STOPS, False, broke(act.printed), "the line has to end its work, and then with the code 0", STOP)
    row, ended = act.after.of(before.key), f"{typed(act.printed.line)} ended with the code 0"
    if row is None:
        return Finding(STOPS, False, f"{ended}, and then {act.after.wrong or 'its list had it no more'}",
                       "keep it in the list, without a process, until it is deleted: it can be opened again then", STOP)
    if row.pid is not None:
        return Finding(STOPS, False, f"{ended}, and its list names the process {row.pid} for it still",
                       "end its work, and name no process for a session that does not run", STOP)
    return Finding(STOPS, True, f"{typed(act.printed.line)} ended its work, and its list said {row.state}", by=STOP)


def deletes(before: Row, act: Act | None) -> Finding:
    """It is taken out of the list. `act` is None where the file has no line for it."""
    if act is None:
        return _no_line(DELETES, "delete", "takes it out of the list", DELETE)
    if act.printed.code != 0:
        return Finding(DELETES, False, broke(act.printed), "the line has to end with the code 0 once it is gone",
                       DELETE)
    line = typed(act.printed.line)
    if act.after.wrong or act.after.of(before.key) is not None:
        return Finding(DELETES, False, f"{line} ended with the code 0, and then "
                                       f"{act.after.wrong or 'its list had it still'}",
                       "take the session out of the list, whether it runs or not", DELETE)
    return Finding(DELETES, True, f"{line} took it out of the list", by=DELETE)


def none_of(described: Description) -> tuple[Finding, ...]:
    """All of them for a program that is not there."""
    return absent(described, WHAT)


# ---- inside -------------------------------------------------------------------------------------------------------
def _no_line(what: str, key: str, does: str, by: str) -> Finding:
    """One that the file says nothing of."""
    return Finding(what, False, f"no line is named that {does}", f"[sessions] {EXAMPLES[f'sessions.{key}']}", by)

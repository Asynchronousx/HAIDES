"""What the check of a coding CLI says: one finding for each thing HAIDES does with a CLI, from what was seen. Pure:
`usecases/check_cli` runs the program and gives the facts. What it says of one that lists its sessions itself: `listed`.

A finding is a yes or a no, what was seen, and for a no what would change it. A no is no fault: it says what a person
does not get. What was not tried is a no as well, and says so: nothing is claimed that was not seen.
"""
from __future__ import annotations

import shlex                                                                 # a line as a person would type it
from dataclasses import dataclass                                            # a finding, and the facts

from ade.model.cli_check.examples import EXAMPLES, inline                    # how a missing part of the file is written
from ade.model.cli_check.heard import Heard                                  # what a program said in one terminal
from ade.model.cli_description import LIST, NONE, OURS, REPORT, Description  # what its file says
from ade.model.cli_models import JSON, LINES, TABLE, Model                   # what its list of models gave
from ade.model.terminal.last_words import reason                             # why it ended, in its own words
from ade.model.terminal.program_resume import TOKEN_NAME                     # what a way back is signed with
from ade.model.terminal.program_status import BLOCKED, ERROR, WORKING        # what a program says
from ade.model.terminal.safe_text import one_line                            # a CLI's words, made safe

STARTS, SAYS, WAITS = "starts in a terminal", "says what it is doing", "says when it waits for a person"
DRAWN, AGAIN = "is drawn again when you come back to it", "can be opened again"
GOES_ON, VIEW = "goes on when its window closes", "opens its own view of its sessions"
MODELS, SIGNED = "its models", "who is signed in"
CARRIES = "goes on with another account"                                     # said of a file with `[carry]` alone
WHAT = (STARTS, SAYS, WAITS, DRAWN, AGAIN, GOES_ON, VIEW, MODELS, SIGNED)    # in the order they are told
NEEDED = (STARTS, SAYS)                                                      # without these two it is of little use

STATE, RETURN, SIZE = "OSC 7501", "OSC 7577", "SIGWINCH"                     # the two protocols, and a signal
WAYS = {REPORT: RETURN, OURS: "an id that HAIDES gives it", LIST: "the list it prints"}  # how a session is known again
KINDS = {"permission": "a permission", "question": "an answer", "auth": "a sign-in"}  # what a blocked one waits for
STATES_MAX, WORDS_MAX, NAMED = 12, 300, 3                                    # states told; characters of a CLI's own
                                                                             # words; models by their names
PART, ENOUGH = 4, 100                                                        # drawn again: one letter in so many, and
                                                                             # no more than this is asked
ASKED = "give a --prompt that it has to ask you about, such as a file to write"  # what makes any CLI wait


@dataclass(frozen=True)
class Finding:
    """One line of the check."""
    what: str                                                                # one of `WHAT`: what a person gets
    works: bool                                                              # yes or no
    seen: str                                                                # what was seen
    change: str = ""                                                         # for a no: what would make it a yes
    by: str = ""                                                             # by which protocol, or part of the file

    @property
    def line(self) -> str:
        """The whole of it, on one line."""
        by = f" ({self.by})" if self.by else ""
        change = f" To change it: {self.change}." if self.change else ""
        return f"{'yes' if self.works else 'no':<4} {self.what}{by}: {self.seen}.{change}"


@dataclass(frozen=True)
class Opened:
    """How the program went in one terminal."""
    line: tuple[str, ...]                                                    # what was run, the program by its name
    heard: Heard = Heard()                                                   # what it said and drew
    drew_after: float | None = None                                          # seconds until there was a word to read
    lived: float = 0.0                                                       # seconds it was watched, or lived
    ended: bool = False                                                      # by itself
    code: int | None = None                                                  # and how
    why: str = ""                                                            # it never ran: why, in words

    @property
    def failed(self) -> str:
        """Why there is nothing to go on with, in words; empty for one that runs."""
        if self.why or not self.ended:
            return one_line(self.why, WORDS_MAX)
        last = reason(self.heard.screen.splitlines())                        # where it ended at once, its reason
        words = f"its last words: «{last}»" if last else "without a word"
        return f"{typed(self.line)} ended after {self.lived:.1f} s with the code {self.code}, {words}"

    @property
    def blank(self) -> str:
        """Why a person sees nothing in it, in words; empty for one that runs and has drawn something."""
        nothing = f"{typed(self.line)} runs, and there was nothing to read in {self.lived:.0f} s"
        return self.failed or (nothing if self.drew_after is None else "")


@dataclass(frozen=True)
class Kept:
    """The CLI's own server, in this check."""
    before: bool = False                                                     # it ran already
    why: str = ""                                                            # it does not run: why, in words
    after: bool = False                                                      # it runs still, its window closed


@dataclass(frozen=True)
class Back:
    """A session opened again, its window closed before."""
    id: str                                                                  # the one it was opened by
    now: str | None                                                          # the one it goes by there
    opened: Opened                                                           # how that went
    before: str = ""                                                         # its state when its window was closed
    shown: bool | None = None                                                # the prompt is on its screen; None: it was
                                                                             # given none

    @property
    def found(self) -> bool:
        """Whether it is the same session."""
        return not self.opened.failed and self.now == self.id


@dataclass(frozen=True)
class Printed:
    """What a line of the file printed when it was run."""
    line: tuple[str, ...]                                                    # the program by its name
    code: int | None                                                         # None: it did not end in time
    text: str = ""                                                           # its words, where it failed


def typed(line: tuple[str, ...]) -> str:
    """A line as a person would type it, between ticks; what is no text to read in it is left out."""
    return f"`{one_line(shlex.join(line), WORDS_MAX)}`"


# ---- in its terminal ----------------------------------------------------------------------------------------------
def starts(one: Opened) -> Finding:
    """It runs, stays, and shows something."""
    if one.why:                                                              # it never ran
        return Finding(STARTS, False, one.failed, "it has to be a program that this system can run")
    if one.ended:
        return Finding(STARTS, False, one.failed, "run the same line in a terminal to see why; it has to stay open "
                                                  "until a person leaves it")
    if one.blank:
        return Finding(STARTS, False, one.blank, "draw a first screen at once, before anything that takes its time")
    return Finding(STARTS, True, f"{typed(one.line)}, with something to read after {one.drew_after:.1f} s")


def says(one: Opened, prompted: bool) -> Finding:
    """It tells its state."""
    heard, states = one.heard, one.heard.states
    asked = "it asked whether its terminal hears it, was answered at once, and said" if heard.asked else "it said"
    lost = f"«{heard.lost[-1]}» counts for nothing: the states are idle, working, done, blocked and error" \
        if heard.lost else ""
    if one.failed and not states and not lost:                               # it had no time to say anything
        return untried(SAYS, STATE)
    if not states:
        bar = "only a progress bar (OSC 9;4), which means «working» and nothing else" if heard.progress else ""
        return Finding(SAYS, False, lost or bar or f"{asked} nothing in {one.lived:.0f} s",
                       "write state=idle once it waits for a prompt, state=working when a turn begins, state=done when "
                       "the turn is over", STATE)
    told = f"{asked} {', '.join(states[-STATES_MAX:])}"
    if prompted and WORKING not in states and states[-1] not in (BLOCKED, ERROR):
        return Finding(SAYS, False, f"{told}, and never that it was at work on the prompt",
                       "write state=working when a turn begins, and state=done when it is over", STATE)
    more = (f"«{heard.title}» is what it calls the session" if heard.title else "", lost,
            "" if prompted else "the states of a turn are seen with --prompt",
            f"it was still at work after {one.lived:.0f} s" if prompted and states[-1] == WORKING else "")
    return Finding(SAYS, True, "; ".join(filter(None, (told, *more))), by=STATE)


def waits(one: Opened, prompted: bool) -> Finding:
    """It tells that it needs the person."""
    asks = [said.kind for said in one.heard.said if said.state == BLOCKED]
    if asks:                                                                 # with no kind the row says «needs you»
        what = f"for {KINDS[asks[0]]}" if asks[0] else "and not what for: kind=permission, question or auth would tell"
        return Finding(WAITS, True, f"it said that it waits {what}", by=STATE)
    if one.failed:
        return untried(WAITS, STATE)
    if prompted:
        return Finding(WAITS, False, "nothing made it wait in this turn, or it did not say so",
                       "write state=blocked with kind=permission, question or auth when it waits; a --prompt that it "
                       "has to ask about shows it here", STATE)
    return Finding(WAITS, False, "nothing made it wait, since no turn was tried", ASKED, STATE)


def drawn(one: Opened, letters: int) -> Finding:
    """It draws its screen when the size changes: that is how a page that comes back to it gets something to show.
    `letters`: how many it drew then."""
    if one.failed:
        return untried(DRAWN, SIZE)
    if letters < enough(one.heard.letters):
        return Finding(DRAWN, False, f"after its size had changed it drew {letters or 'no'} letters, and before "
                                     f"{one.heard.letters}",
                       "draw the whole screen after each change of size: it is all that is sent to a page that comes "
                       "back", SIZE)
    return Finding(DRAWN, True, "it drew its screen after its size had changed", by=SIZE)


def enough(letters: int) -> int:
    """How many letters are a screen drawn again, for a program that has drawn so many before."""
    return min(max(1, letters // PART), ENOUGH)                              # a long turn draws many screens


# ---- on another account --------------------------------------------------------------------------------------------
def carries(described: Description, back: Back | None, file: str | None, prompted: bool) -> Finding:
    """The file of its session was found where `[carry]` says: that is what the other account goes on with. Whether it
    does is not tried: a second account is a person's."""
    by, line = "[carry]", typed((described.program, *described.carry.line))
    if back is None or back.opened.failed:                                   # no session to look for
        return untried(CARRIES, by)
    if file is None:
        change = f"let `file` say where a session's file is, below the account's folder: {described.carry.file} is not " \
                 "there" if prompted else "a CLI that writes it at the first message is seen with --prompt"
        return Finding(CARRIES, False, "the file of the session was not found", change, by)
    return Finding(CARRIES, True, f"the file of the session is there; {line} is not tried, since it needs a second "
                                  "account", by=by)


# ---- its window closed, and opened again --------------------------------------------------------------------------
def again(described: Description, one: Opened, back: Back | None, prompted: bool) -> Finding:
    """A session is opened again after a restart. `back` is None where nobody knows how."""
    by = WAYS.get(described.ids.source, "") if described.ids.file is None or one.heard.ways else "the file it keeps"
    if one.failed:
        return untried(AGAIN, by)
    if back is None:
        seen, change = _no_way(described, one.heard, prompted)
        return Finding(AGAIN, False, seen, change, by)
    if back.opened.failed:
        later = "" if prompted else "; one that keeps a session from its first message on is seen with --prompt"
        return Finding(AGAIN, False, back.opened.failed,
                       f"the line has to open the session of that id once its last window is closed{later}", by)
    line, states = typed(back.opened.line), back.opened.heard.states
    if not back.found:
        return Finding(AGAIN, False, f"{line} was to open {back.id}, and it opened {back.now or 'another one'}",
                       "open the session of the id in the line, and end with an error when there is none", by)
    said = f"it said {', '.join(states[-STATES_MAX:])}" if states else "it said nothing"
    screen = {None: "", True: ", with the prompt on its screen",             # what a person would look for
              False: ", and the prompt is not on its screen: look whether it is the same session"}[back.shown]
    return Finding(AGAIN, True, f"{line} opened it again, and {said}{screen}", by=by)


def _no_way(described: Description, heard: Heard, prompted: bool) -> tuple[str, str]:
    """Why nobody knows how to open a session again, and what would change it."""
    ids, told = described.ids, heard.ways[-1].argv if heard.ways else ()
    later = "" if prompted else "; one that tells it with the first message is seen with --prompt"
    if ids.source == NONE and told:                                          # it says how, and no file uses it
        return (f"it told {typed(told)} ({RETURN}), and no file says so",
                f"write that line as [lines] {EXAMPLES['lines.resume']}, with {{id}} in the place of the id, and "
                f"{inline('id')}")
    if ids.source == NONE:
        return ("nothing says what one of its sessions is called",
                f"tell the terminal how to come back ({RETURN}), or take an id at the start, or print a list; [id] in "
                "the file says which")
    if described.resume is None:
        return "no line is named that opens one", f"add [lines] {EXAMPLES['lines.resume']}"
    if ids.source == LIST:
        printed = typed((described.program, *ids.listed))
        return (f"not one session alone in {printed} has the title it told, «{heard.title}»" if heard.title else
                f"it told no title, and by that alone it is found in {printed}",
                f"tell the title of the session with its state (title=, {STATE}), as the list prints it at the end of "
                f"a line{later}")
    ours = typed((described.program, *described.resume))
    if told:
        return (f"it told {typed(told)}, and its file has {ours}",
                f"make the two the same, argument by argument, the id of the shape {ids.shape or 'of one plain word'}")
    if heard.refused:
        return f"it told a way back that does not count: {heard.refused[-1]}", "send that line whole and signed"
    seen = "it told no way back" if ids.file is None else \
        f"it told no way back, and not one session alone has its name in {ids.file.path}, below the account's folder"
    return seen, (f"write {ours}, its id filled in, signed with the value of {TOKEN_NAME}, as soon as the session can "
                  f"be opened again{later}")


def goes_on(described: Description, one: Opened, kept: Kept | None, back: Back | None) -> Finding:
    """Its sessions live in a server of its own, which needs no window. `kept` is None for a CLI that names none."""
    by = "[server]"
    if described.server is None or kept is None:
        return Finding(GOES_ON, False, "no server is named, so a session ends with its window",
                       f"keep the sessions in a process of their own, and name it: {inline('server')}", by)
    start, check = (typed((described.program, *line)) for line in (described.server.start, described.server.check))
    if kept.why:
        return Finding(GOES_ON, False, f"its server does not run: {one_line(kept.why, WORDS_MAX)}",
                       f"{start} has to end once the server runs, and {check} to print «{described.server.running}» "
                       "from then on, and only then", by)
    if one.failed:
        return untried(GOES_ON, by)
    if not kept.after:
        return Finding(GOES_ON, False, "its server ended with the window",
                       "start it in a session of its own (setsid), which the end of a terminal does not reach", by)
    seen = "its server ran already" if kept.before else "its server was started"
    if back is None or not back.found:
        return Finding(GOES_ON, False, f"{seen}, and the session was not found again", f"see «{AGAIN}»", by)
    if back.before == BLOCKED and BLOCKED not in back.opened.heard.states:   # its row says «ready» from here on
        return Finding(GOES_ON, False, f"{seen}, and the session waited for a person when its window was closed; "
                                       "opened again it did not say so",
                       "keep the question while no window is open, and write state=blocked with its kind as soon as "
                       "there is one again", by)
    return Finding(GOES_ON, True, f"{seen}, and the session was still there after its window had been closed", by=by)


# ---- the other lines of its file ----------------------------------------------------------------------------------
def view(described: Description, opened: Opened | None) -> Finding:
    """The CLI's own view of all its sessions."""
    by = "[lines] overview"
    if described.overview is None or opened is None:
        return Finding(VIEW, False, "no line is named that opens it", f"[lines] {EXAMPLES['lines.overview']}, if it "
                                                                      "has one", by)
    if opened.blank:
        return Finding(VIEW, False, opened.blank, "the line has to open a view that stays until a person leaves it", by)
    return Finding(VIEW, True, f"{typed(opened.line)} opened it", by=by)


FORMS = {JSON: "a JSON answer, with the keys that [models] names",             # what the list has to be
         TABLE: "a head with the names of the columns, and a line of as many columns for each model, two blanks apart",
         LINES: "one model on each line: its id, two blanks or a tab, and its name"}


def models(described: Description, printed: Printed | None, found: tuple[Model, ...], given: Printed | None = None,
           set: Model | None = None) -> Finding:
    """What a start can be given as its model. `given`: how the line ended that gives one to a session before its
    terminal opens, where the file has one; `set`: the one a start has that names none, where that is told."""
    by = "[models]"
    if described.models is not None and not described.models.listed:
        return Finding(MODELS, True, "a start takes the one that a person names, for no line is named that lists them",
                       by=by)
    if described.models is None or printed is None:
        return Finding(MODELS, False, "no line is named that lists them", inline("models"), by)
    if printed.code != 0:
        return Finding(MODELS, False, broke(printed), "the line has to print them and end with the code 0", by)
    if not found:
        return Finding(MODELS, False, f"{typed(printed.line)} printed none that can be read",
                       f"print {FORMS[described.models.form]}", by)
    if given is not None and given.code != 0:
        return Finding(MODELS, False, broke(given), "the line has to give the session its model, make it where there "
                                                    "is none, and end with the code 0", "[models] before")
    names = ", ".join(one.id for one in found[:NAMED]) + (" and others" if len(found) > NAMED else "")
    efforts = ", some with efforts of their own" if any(one.efforts for one in found) else ""
    ends = ("; the first was given to a session before it was opened" if given is not None else "") + \
        (f"; {one_line(set.id, WORDS_MAX)} is set, for a start that names none" if set is not None else "")
    return Finding(MODELS, True, f"{typed(printed.line)} gave {len(found)}: {names}{efforts}{ends}", by=by)


def signed(described: Description, printed: Printed | None) -> Finding:
    """Whether somebody is signed in: the most that a file can tell."""
    by, login = "[account]", described.account.login
    if described.account.status is None or printed is None:
        return Finding(SIGNED, False, "no line is named that tells",
                       f"[account] {EXAMPLES['account.status']}, which ends with the code 0 when somebody is signed in "
                       "and with 1 when nobody is", by)
    line = typed(printed.line)
    if printed.code not in (0, 1):
        return Finding(SIGNED, False, broke(printed), "0 says that somebody is signed in, 1 that nobody is", by)
    if printed.code == 0:
        return Finding(SIGNED, True, f"{line} says that somebody is", by=by)
    how = f"{typed((described.program, *login))} signs in" if login else "no [account] login is named"
    return Finding(SIGNED, True, f"{line} says that nobody is; {how}", by=by)


def absent(described: Description, all_of_them: tuple[str, ...] = WHAT) -> tuple[Finding, ...]:
    """All of them for a program that is not there."""
    why = f"there is no program `{one_line(described.program, WORDS_MAX)}` on the PATH here"
    return (Finding(all_of_them[0], False, why, "install it, or add its folder to the PATH"),
            *(untried(what, "") for what in all_of_them[1:]))


# ---- for every one of them ----------------------------------------------------------------------------------------
def untried(what: str, by: str, why: str = "it does not run") -> Finding:
    """One that needs what is not there, in words: the program that runs, by itself."""
    return Finding(what, False, f"not tried, since {why}", by=by)


def broke(printed: Printed) -> str:
    """How a line of the file ended that did not end well."""
    words = one_line(printed.text, WORDS_MAX)
    how = "did not end in time" if printed.code is None else f"ended with the code {printed.code}"
    return f"{typed(printed.line)} {how}" + (f": «{words}»" if words else "")


def last_line(screen: str) -> str:
    """The last line of what a program drew or printed, made safe."""
    lines = (one_line(line, WORDS_MAX) for line in reversed(screen.splitlines()))
    return next(filter(None, lines), "")

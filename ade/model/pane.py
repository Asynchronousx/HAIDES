"""The pane's cards: what the Session tab says where the pane shows no
terminal. Pure: the kinds, their words and whether a click on the card opens the
selected session (`select … open`). The page draws a card as pushed and holds no rule of its own.

A card stands where no pty is shown: nothing selected, an interactive row (it lives in another terminal), a
background row with no process that was passed over, an attach waiting for its rest or its fresh read, a list that
could not be read, a selection that is not listed, an attach that could not start, a launch that could not start.
A pty that is shown (running, or ended with its output on screen) has no card: its note says what is beside it. An
attach's pty just opened keeps `attaching` over it until its first bytes (one that its source keeps open: until there
is something to read on its screen), or `loader_max` (`after_attach`).

A session of another terminal brought here: the card `elsewhere` of a row that has a `sessionId` carries
the control `bring it here` (`elsewhere`), pressed twice; a row keyed by its pid cannot be resumed by id and has none.
A bring shows `bringing`, and a bring that failed `not_brought` with its case's words and what still works: the
control again, or a click that tries again (`not_ended`, `not_continued`, `copied`, `unknown_ended`,
`unknown_continued`, `still_there`). The armed words say that an answer being written is lost whatever the session is
doing: it was measured, and the card is built once when the pane is given the row, so it cannot follow `busy`.

A session that was open when the app or the machine stopped is drawn from the app's record with the card
`asleep`; a click or ↵ wakes it by its conversation's id: `waking` while it runs, and a wake that failed `not_woken`
with its case's words, in the voice of a bring's but of no other terminal (`wake_failed`, `wake_unknown`,
`wake_copied`, `listed_now`). A wake or a bring of a conversation that has no transcript runs nothing and says so
(`never_sent`).

What a CLI does not offer is on no card: where nothing can bring a session here, `elsewhere` says only that it is open
there; where a conversation cannot be taken up again, `asleep` opens nothing (`asleep`). The words that name the CLI
take its name (`model.source.Source`).

Claude Code absent, too old or not signed in is a card of its verdict's own kind while nothing is selected
(`verdict_card`): its title and lines are the verdict's (`model.source.Verdict`), the last line apart: the command to
run. The one its own login mends carries the control «sign in…», one press. Where the default CLI is absent and others
are on this computer, the first screen leads with those (`others_card`): the control adds one, and what is absent is a
dim line under it.
"""
from __future__ import annotations

from collections.abc import Sequence                                         # the CLIs to lead with

from ade.model.accounts import AddableState                                  # another CLI on this computer
from ade.model.source import Source, Verdict                                 # whose session it is; a CLI's verdict
from ade.model.state import AddOffer, CardState, ControlState, TrustOffer    # the pushed shapes
from ade.model.terminal.whole_screen import MANY                             # rows with something to read: a screen
from ade.model.trust import OFFER                                            # the trust act's words

NONE, ELSEWHERE, ASLEEP, ATTACHING = "none", "elsewhere", "asleep", "attaching"  # the kinds, by name
UNREAD, NOT_LISTED, NOT_READ = "unread", "not_listed", "not_read"            # (cont.)
FAILED, NOT_STARTED = "failed", "not_started"                                # (cont.)
NOT_OPEN = "not_open"                                                        # its CLI keeps it, its terminal is closed
NOT_BEGUN = "not_begun"                                                      # nor has it begun: it is started anew
MOVING = "moving"                                                            # it goes on with another account
BRINGING, NOT_BROUGHT = "bringing", "not_brought"                            # a bring
WAKING, NOT_WOKEN = "waking", "not_woken"                                    # a wake
NOT_TRUSTED = "not_trusted"                                                  # a bring's or a wake's resume, its folder
APART = "apart"                                                              # shown in a window of its own
OTHERS = "others"                                                            # the first screen, without the default CLI
WAITS, NO_LIST = "waits", "no_list"                                          # its list has not come yet; it failed
_WORDS: dict[str, tuple[str, tuple[str, ...], bool]] = {                     # kind → (title, lines, opens)
    NONE: ("No session selected", (), False),
    ELSEWHERE: ("Open in another terminal", (
        "This session was started with {cli} in a terminal, and {label} lets another window attach only to background "
        "sessions.",
        "Type /bg in that terminal and it moves here. Until then its files, diff and artifacts are shown here."), False),
    ASLEEP: ("Asleep", ("↵ or a click wakes it. Its conversation is kept; a process starts again.",), True),
    NOT_OPEN: ("Not open", ("↵ or a click opens its terminal. Its conversation is kept.",), True),
    NOT_BEGUN: ("Not begun yet", (
        "↵ or a click starts it again with what it was given, its first prompt included. What {label} asked before it "
        "began, it asks again.",), True),
    ATTACHING: ("Attaching…", (), False),
    UNREAD: ("Not attached", ("The list could not be read, so it was not attached.",), True),
    NOT_LISTED: ("{key}, left selected, is not listed now", (), False),
    NOT_READ: ("{key}, left selected: the list could not be read yet, so it is not attached", (), False),
    FAILED: ("Could not attach", ("The session's folder is gone, or {cli} cannot run there.",), True),
    NOT_STARTED: ("Not started", ("{reason}",), False),
    BRINGING: ("Bringing it here…", (), False),                              # the spinner of `attaching`
    MOVING: ("Moving it to the other account…", (), False),                  # its whole conversation goes with it
    APART: ("Open in its own window", ("Diff, Shell and Files stay here.",), False),  # its acts are the page's
    WAKING: ("Waking it…", (), False),                                       # the same spinner
}
SHOWN_HERE = "Its files and diff are shown here."                            # `elsewhere`, where nothing can bring it
BRING = ControlState(words="bring it here",                                  # the control of `elsewhere`
                     armed="again to end it there and continue it here: an answer it is still writing is lost "
                           "· esc cancel")
SIGN_IN = ControlState(words="sign in…", armed="sign in…", login=True)       # the control of a verdict a login mends
NOT_BROUGHT_TITLE = "Not brought here"                                       # every end of a bring that failed
NOT_ENDED, NOTHING_CHANGED = "It did not end there.", "Nothing was changed."  # the hang-up did not end it
NOT_CONTINUED = "It ended there and could not be continued here."            # the resume did not list it
TRY_AGAIN = "↵ or a click tries again."                                      # what still works then
COPIED = "{label} started a copy: the session is still open in the other terminal."  # another conversation
UNKNOWN_ENDED = "Not known whether it ended there: the list could not be read."  # step 2 read nothing
UNKNOWN_CONTINUED = "It ended there; not known whether it continues here: the list could not be read."  # step 3 or 4
STILL_THERE = "It is listed in the other terminal: nothing was run."         # a retry finds it open there again
NOT_WOKEN_TITLE = "Not woken"                                                # every end of a wake that failed
WAKE_FAILED = "It could not be woken."                                       # the resume did not list it
WAKE_UNKNOWN = "Not known whether it was woken: the list could not be read."  # step 3 or 4 read nothing
WAKE_COPIED = "{label} started a copy: another conversation in this folder; this one was not woken."
LISTED_NOW = "Its row is listed again: nothing was run."                     # its key listed meanwhile
NEVER_SENT = "Nothing was ever sent in this session, so there is nothing to continue."  # no transcript: no resume
FORGET_IT = "It can be forgotten from the list: hide it, then forget it in the history."  # what still works then
HERE = "on this computer"                                                    # `others`: what its title says of them;
SHOWN, JOINS = "and its sessions show here.", "It joins with the account it has here."  # what adding one does


def card(kind: str, key: str | None = None, reason: str | None = None, source: Source | None = None) -> CardState:
    """The card of `kind`, its words filled: `key` names the selection that is not listed (`not_listed`,
    `not_read`), `reason` says why a launch could not start (`not_started`), as the launch raised it, `source` whose
    session it is (`elsewhere`, `failed`). An unknown kind raises `ValueError`: a pane never draws a card with no
    words. No card of the table carries a control."""
    if kind not in _WORDS:                                                   # a kind of no table
        raise ValueError(f"not a kind of card: {kind!r}")                    # refused: the build's mistake
    title, lines, opens = _WORDS[kind]                                       # the kind's own words
    fill = {"key": key or "", "reason": reason or "",                        # what a card may take
            "cli": source.cli if source else "", "label": source.label if source else ""}  # the program; its name
    return CardState(kind=kind, title=title.format(**fill), lines=[line.format(**fill) for line in lines],
                     opens=opens, control=None)                              # plain JSON


def stopping() -> CardState:
    """The place of a session that is being stopped just as its terminal opened: the spinner of `attaching`."""
    return CardState(kind=ATTACHING, title="Stopping it…", lines=[], opens=False, control=None)


def going_on(label: str, since: int, back: bool = False) -> CardState:
    """The card of a session that goes on with another account, called `label`, or that is taken `back` to it: of the kind
    `attaching`, as its last step is one. `since`: when it was asked for (ms), which its page counts the seconds from."""
    title = f"Taking it back to {label}…" if back else f"Going on with {label}…"  # what is so
    return CardState(kind=ATTACHING, title=title, lines=[], opens=False, control=None, since=since)


def not_opened(reason: str) -> CardState:
    """A session whose terminal could not be opened, with the reason as it was raised; ↵ or a click tries again."""
    return CardState(kind=FAILED, title="Could not open it", lines=[reason], opens=True, control=None)  # plain JSON


def verdict_card(said: Verdict) -> CardState:
    """The card of Claude Code's verdict: its own kind, its title and lines as the verdict words them, the last
    line apart as `command`, what to run in a terminal; a click opens nothing; the control «sign in…» when its own login
    mends it (`sign_in`), else none. Shown only while nothing is selected."""
    *lines, command = said.lines                                             # the words, then the command to run
    return CardState(kind=said.kind, title=said.title, lines=lines, command=command, opens=False,
                     control=ControlState(**SIGN_IN) if said.sign_in else None)  # plain JSON


def waits_card(label: str) -> CardState:
    """Nothing selected, and the CLI called `label` has not listed its sessions yet: the window is there before it."""
    return CardState(kind=WAITS, title=f"No answer from {label} yet", opens=False, control=None,
                     lines=["Its sessions are listed as soon as it answers. What you had is kept."])  # plain JSON


def no_list_card(label: str, message: str) -> CardState:
    """Nothing selected, and the list of the CLI called `label` failed: which command it was and what it said
    (`message`), and what to do next."""
    return CardState(kind=NO_LIST, title=f"The sessions of {label} could not be listed", opens=False, control=None,
                     lines=[message, "It is asked again by itself. To see what is wrong, run that line in a terminal."])


def others_card(said: Verdict, there: Sequence[AddableState]) -> CardState:
    """The first screen where the default CLI is not found (`said`) and others are on this computer (`there`, one at
    least): their names, what adding one does, and the control that adds the only one, or opens the form that asks which.
    What was not found is said last, with the command that installs it."""
    *names, last = (one["label"] for one in there)                           # as their makers write them
    one = AddOffer(name=last, cli=there[0]["cli"]) if not names else None    # the only one; None: which, asked first
    words = f"add {last}" if one else "add a CLI…"                           # a press, or ↵
    *_, way, command = said.lines                                            # how it is installed: the words, the line
    return CardState(kind=OTHERS, title=f"{', '.join(names)} and {last} are {HERE}" if names else f"{last} is {HERE}",
                     lines=[f"Add {'it' if one else 'one'}, {SHOWN}", JOINS], foot=f"{said.title}. {way}",
                     command=command, opens=False, control=ControlState(words=words, armed=words, add=one))  # plain JSON


def elsewhere(session_id: str | None, source: Source) -> CardState:
    """The card of an interactive row: `elsewhere`. Where the CLI it runs on lets the app bring it here
    (`Capabilities.bring`) the card says how, with the control `bring it here` when the row names a conversation (a
    resume can take it), and none for a row keyed by its pid; any other CLI's says only that it is open there."""
    said = card(ELSEWHERE, source=source)                                    # in that CLI's name
    if not source.can.bring:                                                 # nothing here moves it
        return CardState(**{**said, "lines": [SHOWN_HERE]})                  # what is shown of it
    return CardState(**{**said, "control": ControlState(**BRING) if session_id else None})


def asleep(source: Source) -> CardState:
    """The card of a row of the app's record: `asleep`, opened by a click when the CLI it ran on takes a conversation up
    again (`Capabilities.resume`), else with what still works."""
    if source.can.resume:                                                    # a click wakes it
        return card(ASLEEP)                                                  # as a listed row that does not run
    return CardState(**{**card(ASLEEP), "lines": [FORGET_IT], "opens": False})  # a click opens nothing


def _brought(lines: list[str], opens: bool, again: bool) -> CardState:
    """A card `not_brought`: its lines; `opens` when ↵ or a click tries again; `again` when it carries the control."""
    return CardState(kind=NOT_BROUGHT, title=NOT_BROUGHT_TITLE, lines=lines, opens=opens,
                     control=ControlState(**BRING) if again else None)       # plain JSON


def not_ended(said: str | None = None, nothing_sent: bool = False) -> CardState:
    """It did not end there (still listed at the bound, or the hang-up raised: then with the system's or the
    adapter's words, and nothing was sent): the row is still listed and selected; the control again."""
    return _brought([NOT_ENDED, *([said] if said else []), *([NOTHING_CHANGED] if nothing_sent else [])], False, True)


def not_continued(said: str | None) -> CardState:
    """It ended there and could not be continued here: Claude Code's own words when it printed any, then what still
    works (the conversation is kept: ↵ or a click tries again)."""
    return _brought([NOT_CONTINUED, *([said] if said else []), TRY_AGAIN], True, False)


def copied(label: str) -> CardState:
    """The CLI called `label` started a copy (a new background row of another conversation in that folder): it stays
    listed as any other; the app deletes nothing."""
    return _brought([COPIED.format(label=label)], False, False)


def unknown_ended(said: str | None) -> CardState:
    """No read of the list could be read after the hang-up: not known whether it ended (the read's message); ↵ or a
    click tries again, which reads first and runs nothing while it is listed there."""
    return _brought([UNKNOWN_ENDED, *([said] if said else []), TRY_AGAIN], True, False)


def unknown_continued(said: str | None) -> CardState:
    """No read of the list could be read before or after the resume: not known whether it continues here (the read's
    message); ↵ or a click tries again, which runs nothing when it is listed here already."""
    return _brought([UNKNOWN_CONTINUED, *([said] if said else []), TRY_AGAIN], True, False)


def still_there() -> CardState:
    """A retry found the interactive row listed again: nothing was run; the control again."""
    return _brought([STILL_THERE], False, True)


def _woken(lines: list[str], opens: bool) -> CardState:
    """A card `not_woken`: its lines; `opens` when ↵ or a click tries again. No control."""
    return CardState(kind=NOT_WOKEN, title=NOT_WOKEN_TITLE, lines=lines, opens=opens, control=None)  # plain JSON


def not_trusted(wake: bool, said: str | None, offer: TrustOffer) -> CardState:
    """A bring's or a wake's resume refused for its folder (`model.trust`): the case's first line, the CLI's own words,
    and the control «trust this folder and open it», one press (`trust`). No click opens it."""
    title, first = (NOT_WOKEN_TITLE, WAKE_FAILED) if wake else (NOT_BROUGHT_TITLE, NOT_CONTINUED)  # the case's voice
    return CardState(kind=NOT_TRUSTED, title=title, lines=[first, *([said] if said else [])], opens=False,
                     control=ControlState(words=OFFER, armed=OFFER, trust=offer))  # plain JSON


def wake_failed(said: str | None) -> CardState:
    """The resume did not list it: Claude Code's own words when it printed any, then ↵ or a click tries again."""
    return _woken([WAKE_FAILED, *([said] if said else []), TRY_AGAIN], True)


def wake_unknown(said: str | None) -> CardState:
    """No read of the list could be read before or after the resume: not known whether it was woken (the read's
    message); ↵ or a click tries again, which runs nothing when its conversation is listed by then."""
    return _woken([WAKE_UNKNOWN, *([said] if said else []), TRY_AGAIN], True)


def wake_copied(label: str) -> CardState:
    """The CLI called `label` started a copy (a new background row of another conversation in that folder): it stays
    listed as any other; the app deletes nothing."""
    return _woken([WAKE_COPIED.format(label=label)], False)


def listed_now() -> CardState:
    """Its key is listed again meanwhile (another conversation under its short id): nothing was run."""
    return _woken([LISTED_NOW], False)


def never_sent(wake: bool) -> CardState:
    """Nothing was ever sent in the session (its conversation has no transcript: Claude Code writes one at the first
    message, and a resume of one with none fails later in its daemon): no resume line was run, there is nothing to
    continue, and it can be forgotten from the list. A wake's card (`not_woken`) or a bring's (`not_brought`); a click
    opens nothing (a try again would find the same), no control."""
    lines = [NEVER_SENT, FORGET_IT]                                          # the same words for both
    return _woken(lines, False) if wake else _brought(lines, False, False)   # in its own voice


LOADER_MAX_S = 3.0                                                           # an attach silent this long: the widget anyway
STARTS_S = 15.0                                                              # a program that starts for it may take so
                                                                             # long, and lose what is typed until then
QUIET_S = 2.0                                                                # a first screen of fewer rows that got
                                                                             # none in so long is all there is: one
                                                                             # prompt, say


def loader_max(ran_s: float | None) -> float:
    """How long a silent attach keeps the loader: `LOADER_MAX_S`, and longer where its CLI's program has only just
    started (`ran_s`: how long it has run; None for a line, whose bytes come from one that runs)."""
    return LOADER_MAX_S if ran_s is None else max(LOADER_MAX_S, STARTS_S - ran_s)


def first_rows(ran_s: float, rows: int) -> int:
    """On how many of its `rows` there is to be something to read before the loader over a kept terminal goes, and what
    was typed meanwhile is given to its program. One that has only just started may draw a row of tabs first
    and its input a moment later (OpenCode 2.6.7: 0.1 to 0.2 s), and throws away what reaches it in between; one that
    has run for long has its input, whatever it draws first."""
    return min(MANY, rows) if ran_s < STARTS_S else 1


def after_attach(card: CardState | None, bytes_given: bool, waited_s: float) -> CardState | None:
    """The pane's card while an attach's pty is open:
    `attaching` stays until the pty's first bytes were given to the pages (`bytes_given`), or until `LOADER_MAX_S`
    passed with none (`waited_s`); then no card, and the widget is shown. Any other card, and none, is kept as it is
    (an attach that ended says so in its note, with no card)."""
    if card is None or card["kind"] != ATTACHING:                            # not the loader
        return card                                                          # as it is
    return None if bytes_given or waited_s >= LOADER_MAX_S else card         # gone, or still loading

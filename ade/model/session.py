"""What a row of the session list means: its group, its words, its tone, its hint, its place, and the row a name
names. Pure. The row itself is `model/row`; how a CLI's own entry becomes one is that CLI's (`model/claude/entry`).
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # the small records; a row said anew
from enum import Enum                                                        # the groups
from pathlib import PurePosixPath                                            # a folder's segments (no disk)
from typing import Mapping, Sequence                                         # read-only inputs

from ade.model.held.first import hint as hint_not_begun                      # one that has not begun
from ade.model.path_form import LINUX, WINDOWS, folded, is_absolute          # a path's written forms
from ade.model.row import REPORTED_STATES, STATES, EntryShapeError, Row      # the row, and what its state may be
from ade.model.source import source_of, split_key                            # whose row a key names

WAITING_PERMISSION, WAITING_INPUT = "permission prompt", "input needed"      # the two `waitingFor` values with words
WAITING_SIGN_IN, WAITING_UNSAID = "sign-in needed", "not said"               # those of a program in its terminal: it wants
                                                                             # a login; it waits, and does not say for what
WORDS_APPROVAL, WORDS_QUESTION, WORDS_NEEDS_YOU = "needs approval", "asks a question", "needs you"  # the orange three
WORDS_FIRST_PROMPT, WORDS_WORKING, WORDS_YOUR_TURN = "waiting for your first prompt", "working", "your turn"
WORDS_ELSEWHERE = "open in another terminal"                                 # an interactive session
WORDS_SIGN_IN, WORDS_ERROR = "needs a sign-in", "stopped on an error"        # said by a program in its terminal
WORDS_FAILED = "failed"                                                      # its CLI ended it so
WORDS_OPEN, WORDS_AT_REST = "open", "at rest"                                # it says nothing; nothing is under way
WORDS_ENDS = "ends with the window"                                          # after the words of a row that does
WORDS_ALSO = "also runs under «{also}»: stop one of them"                    # one conversation, two programs
WORDS_MOVING = "moving…"                                                     # it goes on with another account, just now
WORDS_WAITING = "waiting"                                                    # its turn is over; what it started runs on
WORDS_READY = "ready"                                                        # its turn ended, nobody looked yet
WORDS_ASLEEP = "asleep: a click wakes it"                                   # a row of the app's record
WORDS_ASLEEP_ONLY = "asleep"                                                 # one that its CLI has to list again first
ORANGE = frozenset({WORDS_APPROVAL, WORDS_QUESTION, WORDS_NEEDS_YOU, WORDS_SIGN_IN})  # orange means «needs you» alone
_HINTS_WAITING = {WAITING_PERMISSION: "needs you: a permission prompt is waiting",  # the hover's first line
                  WAITING_INPUT: "needs you: it asks a question",            # for the named waits
                  WAITING_SIGN_IN: "needs you: it asks for a sign-in"}
_HINT_NEEDS_YOU = "needs you: it stopped and waits for you"                  # any other block
_HINT_SEEN = "your turn: it asked a question you have seen"                  # a question seen, nothing said since
_HINT_ASKS = "it leads the others, and goes on once you say yes: open its sign"  # `Row.asks`
_HINT_IDLE = "at rest: nothing is running (interrupted, just woken, or it goes on by itself later)"  # `quiet_at_work`
_HINT_WAITING = ("waiting: its turn is over, and what it started runs on; "  # `waits_on_own`
                 "it goes on by itself once that has ended")
_HINT_LED = ("waiting: its turn is over, and HAIDES writes to it "           # `waits_on_led`
             "when an order that it gave is answered")
_HINT_ASLEEP = "asleep: it was open when the app or the machine stopped; ↵ or a click wakes it"  # recorded
HINT_ASLEEP_ONLY = "asleep: it was open when the app or the machine stopped, and {label} does not list it now"
_HINT_READY = "ready: it finished and you have not looked at it yet"         # «ready» (`model/ready_mark`)
_HINT_ALSO = "needs you: it also runs under «{also}», and neither of the two hears what the other is told"
_HINT_MOVING = "moving to another account: one moment"                       # nothing else is done with it meanwhile
_HINT_CLOSED = "its terminal is closed; ↵ or a click opens it"               # after what it said last, and when
_HINTS = {"done": "your turn: it finished", "working": WORDS_WORKING,        # the states that are not blocked
          "failed": "failed: not running", "stopped": "stopped: not running",
          "open": "open: it does not say what it is doing", "idle": "at rest: it waits for your next prompt",
          "error": "stopped on an error: its terminal says which"}


class Group(str, Enum):
    """What a row is doing, a fact of the row: the dot's tone and the counter. It does not
    order the list («Rows never move»: `order_rows`)."""
    NEEDS_YOU = "needs_you"                                                  # blocked on a person
    WORKING = "working"                                                      # busy
    DONE = "done"                                                            # finished its turn: «your turn»
    ENDED = "ended"                                                          # failed or stopped
    INTERACTIVE = "interactive"                                              # open in another terminal: read-only


class SessionNameError(LookupError):
    """A command named a session that no row, or more than one row, answers to."""

    def __init__(self, name: str, candidates: Sequence[str]):
        """`candidates` is empty for an unknown name and holds the matching row keys for an ambiguous one."""
        super().__init__(f"no single session is named {name!r}")             # the message
        self.name, self.candidates = name, tuple(candidates)                 # refused with the candidates


@dataclass(frozen=True)
class Words:
    """The words of a row's second line, and whether they are orange."""
    text: str                                                                # one of the WORDS_* above, or the raw state
    orange: bool                                                             # True for those of ORANGE only


def _first_prompt_wait(row: Row) -> bool:
    """A session with no prompt yet: blocked, nothing named in `waitingFor`, and a transcript that was
    read and holds no prompt. `has_prompt` None (not read, unreadable) reads as a prompt given."""
    return row.state == "blocked" and row.waiting_for is None and row.has_prompt is False  # all three


def never_begun(row: Row) -> bool:
    """Whether the session has never had a turn, as far as anybody knows: its CLI may ask something first, whether the
    folder is trusted say, and what is typed before that is read could answer it."""
    return bool(row.unbegun) or _first_prompt_wait(row)                      # it asked and ended; it waits for its first


def typed_blind(row: Row) -> bool:
    """Whether what is typed before its terminal is there could do what nobody meant: it has never had a turn
    (`never_begun`), or its CLI's own list opens for it (`Row.nameless`)."""
    return never_begun(row) or row.nameless


def answer_awaited(row: Row) -> bool:
    """A question at the end of a turn: a background row blocked with nothing named in `waitingFor`
    that has had a prompt (`has_prompt` None reads as one). The one block a look can calm: a pending dialog
    (`waitingFor` set) stops the agent in the middle of its work, and the first-prompt wait is calm already."""
    return row.kind == "background" and row.state == "blocked" and row.waiting_for is None \
        and row.has_prompt is not False                                      # all four


def _seen(row: Row) -> bool:
    """A question the person has seen with nothing said since (`Row.seen`, given by `usecases/seen`)."""
    return row.seen and answer_awaited(row)                                  # only such a block is ever seen


def quiet_at_work(row: Row) -> bool:
    """A background row Claude Code lists `working` while its process is quiet: nothing runs, so it is at rest. It
    lists so a session interrupted with Esc, or just woken (measured: unchanged for 30 s), one whose turn is simply over
    (seen for 5 minutes), and one between two steps of its own work (its documentation: a `/loop`, a wait on CI). The
    list does not tell them apart, so none is told with a sound. Whatever runs is `busy`, a background helper included
    (tried). Exactly that pair: `working` with `busy`, `waiting`, no `status`, or no `pid`
    is at work."""
    return row.kind == "background" and row.state == "working" and row.pid is not None \
        and row.status == "idle"                                             # all four


def busy_at_work(row: Row) -> bool:
    """The other half of that pair: a background row listed `working` whose process is `busy`. Claude Code lists so a
    session in the middle of a turn, and one whose turn is over while a program or a helper that it started runs on and
    its last words say that it goes on (2.1.358, three of three): only its conversation tells them apart."""
    return row.kind == "background" and row.state == "working" and row.pid is not None \
        and row.status == "busy"                                             # all four


def waits_on_own(row: Row) -> bool:
    """Whether its turn is over and what it started runs on, as its own conversation says (`Row.turn_over`: by itself,
    or by its person's hand). Never a guess: where that is not known it is at work, as listed."""
    return busy_at_work(row) and row.turn_over is not None                   # the one rule of «waiting»


def waits_on_led(row: Row) -> bool:
    """Whether it leads the others, its turn is over and an order that it gave has no answer yet (`Row.orders_out`): it
    is «waiting» too, for the orders are what it started. Not where it asks its person: that is `blocked`. Unlike one
    that `waits_on_own` nothing of it runs, so a line may be typed there as at any rest (`model/rest`)."""
    return row.orders_out and row.kind == "background" and not row.said_at \
        and (row.state in ("done", "idle") or quiet_at_work(row))            # over, in whichever word its CLI says so


def turn_ended(row: Row) -> bool:
    """Whether a background row says now that nothing of a turn is under way and nobody is asked, in whichever word its
    CLI has for that: `done`, or `idle`, with which some end every turn. Seen after work, it means that the turn ended.
    False where the word is not of now (`said_at`), where the turn was ended from the list or with the app (`cut`), and
    for one that is only `quiet_at_work`: that pair does not say it."""
    if row.kind != "background" or row.said_at or row.cut or quiet_at_work(row):
        return False
    text = _read_words(row).text                                             # never `open`: nothing is known then
    return text in (WORDS_YOUR_TURN, WORDS_AT_REST) or text == WORDS_WAITING and waits_on_led(row)  # its own turn is


def _background_state(row: Row) -> str:
    """The state of a background row, checked: a hand-built row with none, or an unknown one, is refused."""
    if row.state not in STATES and row.state not in REPORTED_STATES:         # `row_from_entry` never builds one
        raise EntryShapeError(f"state {row.state!r} is not one of {STATES}", row.raw)  # never a default
    return row.state                                                         # one of STATES, or said in a terminal


_GROUPS = {"working": Group.WORKING, "done": Group.DONE, "failed": Group.ENDED, "stopped": Group.ENDED,  # not blocked
           "open": Group.DONE, "idle": Group.DONE, "error": Group.ENDED}     # nothing is asked of it, or of a person


def group_of(row: Row) -> Group:
    """The row's group: needs you (blocked, except the first-prompt wait and a question seen, both with done),
    working, done, failed or stopped, interactive. A seen question is in done at once (rows never move,
    so nothing waits for the selection to leave it). A row listed `working` while nothing runs
    (`quiet_at_work`) is in done. A row of the app's record (`recorded`) is ended: it is not running; so is one whose
    terminal is not open (`said_at`): nothing it says is of now."""
    if row.moving:                                                           # it goes on elsewhere, whatever was read of it
        return Group.DONE                                                    # it asks for nothing and does nothing here
    if row.recorded or row.said_at:                                          # drawn from the record; its last word
        return Group.ENDED                                                   # never needs you, never works
    if row.kind == "interactive":                                            # open in another terminal
        return Group.INTERACTIVE                                             # whatever its state says
    if row.asks:                                                             # HAIDES's own question, whatever it does
        return Group.NEEDS_YOU
    state = _background_state(row)                                           # one of STATES
    if state == "blocked":                                                   # waiting on someone
        calm = _first_prompt_wait(row) or _seen(row)                         # no prompt yet; a question seen
        return Group.DONE if calm else Group.NEEDS_YOU                       # the person's turn, or needs you
    if quiet_at_work(row) or waits_on_own(row):                              # nothing of it runs; or not of its turn
        return Group.DONE                                                    # at rest, or waiting
    return _GROUPS[state]                                                    # working, done, ended


_WORDS = {"working": WORDS_WORKING, "done": WORDS_YOUR_TURN, "failed": WORDS_FAILED, "stopped": "stopped",  # not so
          "open": WORDS_OPEN, "idle": WORDS_AT_REST, "error": WORDS_ERROR}   # never «your turn»: that means a turn ended
_WAITS = {WAITING_PERMISSION: WORDS_APPROVAL, WAITING_INPUT: WORDS_QUESTION, WAITING_SIGN_IN: WORDS_SIGN_IN}  # orange


def state_words(row: Row) -> Words:
    """The words for the row's state, with orange for «needs approval», «asks a question», «needs a sign-in» and
    «needs you» only, and never for a word that is not of now (`said_at`). A blocked row with no `waitingFor` and
    `has_prompt` False reads «waiting for your first prompt»; a question the person has seen reads «your turn», not
    orange. A row listed `working` while nothing runs (`quiet_at_work`) reads «at rest»: never «your turn», which is
    told as finished with a sound (`model/notify`), once a round for a `/loop`. A row of the app's record reads
    `WORDS_ASLEEP`, never orange. A row stamped `ready` (`model/ready_mark`) whose words would be «your turn» or «at
    rest» or «waiting» (`waits_on_own`, `waits_on_led`) reads `WORDS_READY`, never orange; any other words outrank the
    stamp (orange first)."""
    words = _read_words(row)                                                 # as the list says it
    if row.said_at:                                                          # it waited then: nobody is asked now
        words = Words(words.text, False)                                     # its hour stands beside them
    calm = words.text in (WORDS_YOUR_TURN, WORDS_AT_REST, WORDS_WAITING)     # nothing outranks the stamp
    return Words(WORDS_READY, False) if row.ready and calm else words        # ready, or as read


def _read_words(row: Row) -> Words:
    """`state_words` of the row as read, whatever its stamp."""
    if row.moving:                                                           # before all that is read of it
        return Words(WORDS_MOVING, False)                                    # until it is there, or here again
    if row.also:                                                             # before whatever each of the two does
        return Words(WORDS_ALSO.format(also=row.also), True)                 # what it is, and what to do
    if row.recorded:                                                         # drawn from the record, asleep
        return Words(WORDS_ASLEEP, False)                                    # a click wakes it; never orange
    if row.kind == "interactive":                                            # read-only here
        return Words(WORDS_ELSEWHERE, False)                                 # never orange
    if row.unbegun:                                                          # its CLI asked, and nobody answered
        return Words(row.unbegun, False)                                     # nobody is asked now
    if row.asks:                                                             # HAIDES asks before it goes on
        return Words(row.asks, True)                                         # like any question
    state = _background_state(row)                                           # one of STATES
    if waits_on_own(row) or waits_on_led(row):                               # its turn is over, something runs on
        return Words(WORDS_WAITING, False)                                   # it goes on by itself: nobody is asked
    if quiet_at_work(row):                                                   # nothing of it runs
        return Words(WORDS_AT_REST, False)                                   # never orange, never «finished»
    if state != "blocked":                                                   # working, done, failed, stopped
        return Words(_WORDS[state], False)                                   # never orange
    if row.waiting_for in _WAITS:                                            # a permission prompt, a question, a login
        return Words(_WAITS[row.waiting_for], True)                          # orange
    if _first_prompt_wait(row):                                              # a session with no prompt yet
        return Words(WORDS_FIRST_PROMPT, False)                              # calm, without orange
    if _seen(row):                                                           # its question seen, nothing said since
        return Words(WORDS_YOUR_TURN, False)                                 # calm: not counted in «n need you»
    return Words(WORDS_NEEDS_YOU, True)                                      # any other blocked entry: orange


def unexplained(row: Row) -> bool:
    """Whether the row stopped and nobody says what for: a CLI may not tell a lost login from a question."""
    return row.state == "blocked" and row.waiting_for not in _WAITS          # no more is known than that it stopped


def without_login(row: Row) -> Row:
    """A row of an account that nobody is signed in to: what it waits for is a sign-in, unless it is at work or says
    itself what it waits for."""
    return replace(row, waiting_for=WAITING_SIGN_IN) if unexplained(row) else row  # read as such everywhere


def drawn_words(row: Row) -> str:
    """The second line's words as the list draws them. A row at rest says none: its dim dot says that it does nothing.
    One whose terminal is not open says what it said last and when; one that ends with the window says so."""
    if row.moving:                                                           # the one word, whatever its terminal said last
        return WORDS_MOVING                                                  # until it is there, or here again
    said = state_words(row).text                                             # of now, or the last
    rests = said in (WORDS_YOUR_TURN, WORDS_AT_REST)                         # nothing is under way
    if row.said_at:                                                          # never bare: it would read as of now
        said = f"{WORDS_AT_REST if rests else said}, {row.said_at}"          # «at rest, 14:20»
    elif rests:                                                              # as every row at rest
        said = ""
    return " · ".join(word for word in (said, WORDS_ENDS if row.ends_with_window else "") if word)


def tone_of(row: Row) -> str:
    """The dot's tone, one of six classes of the sheets: `orange` exactly when the words are orange, `alive` exactly
    when the row is in `Group.WORKING` (the accent, breathing: `accent.css`), `ready` exactly when the words are
    `WORDS_READY` (its own green, lit and still: style.css), `moving` exactly when it goes on with
    another account just now (the card's spinner in the dot's place: loading.css), `waits` exactly when the words are
    `WORDS_WAITING` (its own deep violet, breathing: style.css), `dim` for everything else (the
    person's turn, a row that is not running, an interactive row, whose dot stays hollow)."""
    if row.moving:                                                           # nothing else is said of it meanwhile
        return "moving"
    words = state_words(row)                                                 # the second line's
    if words.orange:                                                         # needs you
        return "orange"                                                      # its words are orange too
    if words.text == WORDS_READY:                                            # finished, nobody looked yet
        return "ready"                                                       # its own green
    if words.text == WORDS_WAITING:                                          # its turn is over, something runs on
        return "waits"                                                       # its own violet
    return "alive" if group_of(row) is Group.WORKING else "dim"              # working; anything else


def hint_of(row: Row) -> str:
    """The first line of the row's hover, in words (the person: «need explanation or hovering»): what the
    words and the dot mean, one line for each case of `state_words`, `needs you:` or `your turn:` first where the two
    groups meet. A row of the app's record says that it is asleep and how it wakes; a row that reads `WORDS_READY`
    says that it finished and was not looked at yet."""
    if state_words(row).text == WORDS_READY:                                 # stamped and at its turn
        return _HINT_READY                                                   # what the green dot means
    if row.moving:                                                           # on its way to another account
        return _HINT_MOVING                                                  # said once
    if row.also:
        return _HINT_ALSO.format(also=row.also)
    if row.recorded:                                                         # drawn from the record, asleep
        return _HINT_ASLEEP                                                  # why it is there, how it wakes
    if row.kind == "interactive":                                            # read-only here
        return WORDS_ELSEWHERE                                               # open in another terminal
    if row.unbegun:                                                          # nor did it ever have a turn
        return hint_not_begun(row.unbegun, row.has_prompt is not False)      # why it stands still, and the way on
    if row.said_at:                                                          # no terminal of it is open
        return f"{drawn_words(row)}: {_HINT_CLOSED}"                         # what it said last, and the way back
    if row.asks:                                                             # HAIDES's own question
        return f"{row.asks} {_HINT_ASKS}"
    state = _background_state(row)                                           # one of STATES
    if waits_on_led(row):                                                    # its orders are out
        return _HINT_LED                                                     # who writes to it, and when
    if quiet_at_work(row):                                                   # nothing of it runs
        return _HINT_IDLE                                                    # nothing is running
    if waits_on_own(row):                                                    # its turn is over, something runs on
        return _HINT_WAITING                                                 # and what comes next
    if state != "blocked":                                                   # working, done, failed, stopped
        return _HINTS[state]                                                 # one line each
    if row.waiting_for in _HINTS_WAITING:                                    # a permission prompt, or a question
        return _HINTS_WAITING[row.waiting_for]                               # needs you
    if _first_prompt_wait(row):                                              # a session with no prompt yet
        return WORDS_FIRST_PROMPT                                            # as its words
    return _HINT_SEEN if _seen(row) else _HINT_NEEDS_YOU                     # seen; any other block


def order_rows(rows: Sequence[Row]) -> tuple[Row, ...]:
    """The rows by the start first seen for each (`first_started_at`, None reading `started_at`), newest first, the
    key as tie-break, whatever the kind and the state («Rows never move»): a new session comes on top and no read moves
    another row, a restart or a wake included. The order by nature: a hand may change it (`model.order.in_order`)."""
    return tuple(sorted(rows, key=lambda r: (-first_start(r), r.key)))       # newest first, then by key


def first_start(row: Row) -> int:
    """The start a row is ordered by: the first one seen for it, else the one listed (`model.order` too)."""
    return row.started_at if row.first_started_at is None else row.first_started_at  # milliseconds


def waited_words(seconds: float) -> str:
    """How long a row has waited, in words, rounded down: nothing under a minute (or
    for a wait the wall clock places in the future), then `3m` … `59m`, `1h` … `23h` (an hour at 60 minutes), `1d` …
    (a day at 24 hours)."""
    minutes = int(seconds // 60) if seconds >= 60 else 0                     # whole minutes, rounded down
    if minutes < 1:                                                          # under a minute, or set back
        return ""                                                            # nothing said
    if minutes < 60:                                                         # under an hour
        return f"{minutes}m"                                                 # `3m`
    hours = minutes // 60                                                    # whole hours
    return f"{hours}h" if hours < 24 else f"{hours // 24}d"                  # `2h`, or whole days


def next_waiting(rows: Sequence[Row], selected: str | None) -> str | None:
    """The row `w` goes to: the orange rows in the order of their wait, longest first,
    equal instants in the list's order (`rows` as given) and a row with no instant last; the one after `selected` in
    that order, the first when `selected` is not one of them, round after the last. None with no orange row, or with
    the only one already selected."""
    waiting = [row for row in rows if state_words(row).orange]               # who needs you, in the list's order
    order = sorted(range(len(waiting)), key=lambda i: (waiting[i].waiting_since is None,  # no instant last
                                                       waiting[i].waiting_since or 0.0, i))  # longest, then the list
    keys = [waiting[i].key for i in order]                                   # by the wait
    if selected not in keys:                                                 # none selected, or a calm row
        return keys[0] if keys else None                                     # the longest wait, or nowhere
    after = keys[(keys.index(selected) + 1) % len(keys)]                     # the next, round after the last
    return None if after == selected else after                              # the only one: nothing changes


def followed_key(rows: Sequence[Row], selected: str | None) -> str | None:
    """Where the selection follows its conversation: when `selected` is an interactive row's key
    `sid:<S>`, no row of `rows`, those of its source, has it any more, and exactly one background row has `session_id` S
    (`/bg` typed in the other terminal, or a bring), that row's key; else None (two candidates are never guessed
    between)."""
    own = split_key(selected)[1] if selected else ""                         # the key its source gave it
    if not own.startswith("sid:") or any(r.key == selected for r in rows):   # not one, or listed
        return None                                                          # nothing to follow
    same = [r.key for r in rows if r.kind == "background" and r.session_id == own[4:]]  # its conversation here
    return same[0] if len(same) == 1 else None                               # the one row, or none


def followed_conversation(rows: Sequence[Row], selected: str | None, drawn: Mapping[str, str]) -> str | None:
    """Where the selection follows a drawn row's conversation: when
    `selected` is a key of `drawn` (a drawn row's key → its conversation), no row of `rows` holds it, and exactly one
    row of `rows`, of either kind, has that conversation (woken under another short id, or open in a plain
    terminal), that row's key; else None (two candidates are never guessed between)."""
    conversation = drawn.get(selected) if selected else None                 # a drawn row's conversation
    if conversation is None or any(r.key == selected for r in rows):         # not one, or its key listed
        return None                                                          # nothing to follow
    same = [r.key for r in rows if r.session_id == conversation]             # its conversation, either kind
    return same[0] if len(same) == 1 else None                               # the one row, or none


NOBODY_WAITS, NOBODY_ELSE_WAITS = "no session needs you", "no other session needs you"  # `w`'s two refusals


def nobody_waits(rows: Sequence[Row], selected: str | None) -> str:
    """Why `w` has nowhere to go, asked when `next_waiting` gives None: `NOBODY_ELSE_WAITS` when the selected row
    is orange (it is then the only one), else
    `NOBODY_WAITS` (no row is orange). The words of `next-waiting`'s refusal."""
    mine = any(row.key == selected and state_words(row).orange for row in rows)  # the selected row waits
    return NOBODY_ELSE_WAITS if mine else NOBODY_WAITS                       # which of the two


def to_stop(row: Row) -> bool:
    """Whether a stop has something to end: a process that lives; or, where the app keeps a CLI's terminals itself, what
    a session was doing when its terminal closed (`said_at`: that word stands), for its CLI's server goes on with it."""
    return row.pid is not None or bool(row.said_at) and row.state in ("working", "blocked")


def actions_for(row: Row) -> tuple[str, ...]:
    """The command names that apply to the row (the key menu shows the keys that apply): none of `stop`,
    `restart`, `delete` or a terminal for an interactive row; `stop` only while there is something to end (`to_stop`).

    An interactive row is only selected (its diff and tree are shown). A background row adds its terminal
    (`keys`, `logs`), `stop`, `restart` and `delete`. A row of the app's record is only
    selected: its open is the wake, a person's. Every row that names a conversation (all but a `pid:`
    row) is also hidden and renamed, whatever its kind."""
    if row.moving:                                                           # it is stopped here and starts there
        return ("select",)                                                   # nothing is done with it until that ends
    named = ("hide", "rename") if row.session_id else ()                     # recorded: the app's own
    if row.kind == "interactive" or row.recorded:                            # read-only, or asleep: no terminal yet
        return ("select", *named)                                            # its diff and tree are still shown
    names = ["select", "logs"]                                               # selected, its output read
    if to_stop(row):                                                         # it runs, or works with no terminal
        names.append("stop")                                                 # only then can it be stopped
    return tuple(names + ["restart", "delete", *named])                      # running or not


def known_folders(rows: Sequence[Row], first: str | None = None) -> tuple[str, ...]:
    """The folders New session knows, each once: `first`, the selected session's, before all others, even with no row
    in it; then by the latest start of a session in each, newest first, and by path where two are equal. A row of the
    app's record counts as any other: a folder is known while every session of it is asleep."""
    latest: dict[str, int] = {}                                              # folder → its latest start
    for row in rows:                                                         # asleep or not
        latest[row.cwd] = max(latest.get(row.cwd, row.started_at), row.started_at)  # the newest kept
    rest = sorted((path for path in latest if path != first), key=lambda path: (-latest[path], path))  # the others
    return (*([first] if first else []), *rest)                              # the one in front, then those


def shown_path(path: str, homes: Sequence[str], host: str = LINUX) -> str:
    """A folder as the person reads it (`~/code/billing`): `~` when `path` is one of `homes`,
    `~/rest` when it lies under one, else `path` unchanged. Compared segment by segment, so `/home/annabel` is not
    under `/home/anna`; a trailing slash names the same folder. `homes` holds the home as the environment gives it
    and the same home resolved on disk (on this machine `/home` is a link to `/var/home`, and a session's folder can
    be written either way); a home that is the root, empty or relative is no home. Lexical: nothing is resolved. Names
    compare as they do on `host` (`model.path_form`), and the rest keeps the path's own spelling."""
    parts = PurePosixPath(path).parts                                        # `/a/b/` → ('/', 'a', 'b')
    for home in homes:                                                       # as given, then resolved
        base = PurePosixPath(home).parts                                     # the home's segments
        whole = is_absolute(home, host) if host == WINDOWS else base[:1] == ("/",)  # from a root
        if len(base) < 2 or not whole:                                       # the root, empty or relative
            continue                                                         # would make every folder `~`
        if [folded(n, host) for n in parts[:len(base)]] == [folded(n, host) for n in base]:  # the home, or under it
            return "/".join(("~", *parts[len(base):]))                       # `~` or `~/rest`
    return path                                                              # outside every home: as written


def find_row(rows: Sequence[Row], name: str) -> Row:
    """The row a command names: by `id`, a unique prefix of it, or its exact name. Raises `SessionNameError` with the
    candidates when none or several answer. Its name is the one that the person gave it (`label`), which the list shows,
    else its CLI's; the CLI's own, under a name that the person gave, answers only where no row is called so.

    The row's own key also names it exactly (`sid:…`, `pid:…`: the only name of an interactive row with none), and
    then no row of another source answers, whatever its id or its name is.
    Exact matches (key, id, the name shown) are tried first, then the names underneath, then prefixes of an id; an empty
    string names nobody."""
    if not name:                                                             # an empty prefix would match every row
        raise SessionNameError(name, ())                                     # names nobody
    exact = [r for r in rows if name in (r.key, r.id, r.label or r.name)]    # the key, the id or the name, exactly
    if any(r.key == name for r in exact):                                    # a key: its own source's rows alone
        exact = [r for r in exact if source_of(r.key) == source_of(name)]    # another's may bear it as an id
    if not exact:                                                            # then what its CLI calls one renamed here
        exact = [r for r in rows if r.name == name]
    if not exact:                                                            # then a prefix of an id
        exact = [r for r in rows if r.id is not None and r.id.startswith(name)]  # background rows only
    if len(exact) != 1:                                                      # none, or ambiguous
        raise SessionNameError(name, [r.key for r in exact])                 # refused with the candidates
    return exact[0]                                                          # the one row

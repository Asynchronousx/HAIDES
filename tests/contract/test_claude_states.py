"""What Claude Code lists of a session and what the app then shows, through the whole backend over a made-up `claude`
that says each pair of `state` and `status`. The pairs are those that Claude Code 2.1.358 was seen to list on 24
December 2026: a turn under way `working/busy`, a plain answer `done/idle`, a background command of its own still running
`done/busy`, a background helper running `working/busy`, an answer that promises to go on later `blocked/idle`, and,
seen twice for five minutes each, `working/idle` after a turn that was over. Whatever ran was `busy`; `idle` never ran.
Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # lines as written
import os                                                                    # a pid that lives: this process's

import pytest                                                                # one table

from ade import launcher                                                     # the real composition
from ade.adapters.env import Env                                             # the environment of a start
from ade.model.carry import at_work                                          # whether a move cuts something short
from ade.model.own import all_listed                                         # whatever is listed is the app's own
from ade.model.rest import rest_of                                           # whether a line may be typed
from ade.model.search import working_rows                                    # the filter «Working»
from tests.contract.made_up_claude import MadeUpClaude, session              # the program; an entry

A = "0000000a"                                                               # the session
TALK = f"00000000-0000-4000-8000-0000{A}"                                    # its conversation
BUSY = {"state": "working", "status": "busy"}                                # a turn, or a helper, under way
QUIET = {"state": "working", "status": "idle"}                               # nothing runs
DONE = {"state": "done", "status": "idle"}                                   # the turn is over
EARLIER, LATER = "2026-11-17T00:00:00.000Z", "2026-11-19T00:00:00.000Z"      # before its process began; since
ENDS = {"over": [("user", "made-up prompt", LATER), ("assistant", "made-up answer", LATER)],  # by itself
        "cut": [("user", "made-up prompt", LATER), ("user", "[Request interrupted by user]", LATER)],  # by Esc
        "before": [("user", "made-up prompt", EARLIER), ("assistant", "made-up answer", EARLIER)],  # only woken since
        "nothing": []}                                                       # nothing is written


def told(config, end: str) -> None:
    """The session's conversation, whose last turn ended so."""
    path = config / "projects" / "-made-up" / f"{TALK}.jsonl"                # where Claude Code keeps it
    path.parent.mkdir(parents=True)
    path.write_text("".join(json.dumps({"type": kind, "timestamp": at, "message": {
        "role": kind, "content": [{"type": "text", "text": text}]}}) + "\n" for kind, text, at in ENDS[end]),
        encoding="utf-8")


class One:
    """The backend over the made-up program, which lists one session with a conversation of its own."""

    def __init__(self, root, said="over"):
        """Built, nothing read. No page: nobody looks at the session."""
        self.claude, self.folder = MadeUpClaude(root), root / "work"
        self.config = self.claude.home / ".claude"
        self.folder.mkdir()
        told(self.config, said)                                              # what its last turn says
        adapters = launcher.adapters_over(Env(self.claude.environment()))    # the real ones
        adapters.claim = all_listed                                          # what is listed is drawn
        self.backend = launcher.build(adapters)

    async def reads(self, **said) -> dict:
        """The list with the session in that state, read once; its row as pushed."""
        entry = session(A, str(self.folder), sessionId=TALK, **{"pid": os.getpid(), **said})
        self.claude.account(self.config, signed_in=True, entries=[entry])
        await self.backend.sessions.poll_once()
        row, = self.backend.hub.state()["rows"]
        return row

    def events(self) -> list[str]:
        """The kinds of the events made so far: each may sound."""
        return [event["kind"] for event in self.backend.hub.state()["events"]]


@pytest.mark.parametrize("said, group, tone, words, spoken, needs, working, cuts, typed", [
    (BUSY, "working", "alive", "working", "working", 0, True, True, False),
    (DONE, "done", "dim", "", "your turn", 0, False, False, True),
    ({"state": "done", "status": "busy"}, "done", "dim", "", "your turn", 0, False, True, True),
    ({"state": "blocked", "status": "idle"}, "needs_you", "orange", "needs you", "needs you", 1, True, True, True),
    (QUIET, "done", "dim", "", "at rest", 0, False, True, True),  # a command it left running would end
])
def test_each_pair_that_claude_code_lists_reads_as_what_it_is(tmp_path, said, group, tone, words, spoken, needs,
                                                             working, cuts, typed):
    # Catches: a session whose turn is over drawn at work because its last turn ended by itself; or one of the readers
    # of the state (dot, words, hover, count, filter, the box before a move, an order's typing) left with another rule.
    async def body():
        one = One(tmp_path)
        pushed, state = await one.reads(**said), one.backend.hub.state()
        row, = one.backend.sessions.shown_rows()
        assert (pushed["group"], pushed["tone"], pushed["words"]) == (group, tone, words)
        assert pushed["hint"].startswith(spoken)                             # the hover, in words
        assert state["need_you"] == needs                                    # the head, the title, the app's icon
        assert bool(working_rows([row])) is working                          # the filter «Working»
        assert at_work(row) is cuts                                          # asked before a move cuts it short
        assert rest_of(row).now is typed                                     # a line of the app's may be typed
    asyncio.run(body())


def seen(root, *reads, said="over") -> list:
    """The dot's tone and the events so far after each of the reads; the conversation's last turn is `said`."""
    async def body():
        one, out = One(root, said), []
        for state in reads:
            row = await one.reads(**state)
            out.append((row["tone"], one.events()))
        return out
    return asyncio.run(body())


def test_a_turn_that_ends_by_way_of_at_rest_reaches_its_person(tmp_path):
    # Catches: a turn that is over told to nobody because its session read «at rest» in between.
    assert seen(tmp_path, BUSY, QUIET, DONE) == [("alive", []), ("ready", []), ("ready", ["finished"])]


def test_one_that_stays_at_rest_has_the_mark_alone(tmp_path):
    # Catches: a turn that is over, and is never listed as done, left grey; or a sound for it.
    assert seen(tmp_path, BUSY, QUIET, QUIET, QUIET) == [("alive", []), *[("ready", [])] * 3]


def test_the_rounds_of_a_loop_never_sound_and_its_end_does(tmp_path):
    # Catches: a sound at each round, or a mark that stays into the next one; or no sound at the real end.
    assert seen(tmp_path, BUSY, QUIET, BUSY, QUIET, BUSY, DONE) == [
        ("alive", []), ("ready", []), ("alive", []), ("ready", []), ("alive", []), ("ready", ["finished"])]


@pytest.mark.parametrize("said, first", [("cut", "waits"), ("before", "alive"), ("nothing", "alive")])
def test_one_stopped_just_woken_or_not_known_has_no_mark(tmp_path, said, first):
    # Catches: a green mark on one that its person stopped with Esc, that was only woken, or that nobody can judge; or
    # one whose turn Esc has ended drawn at work, while something it started runs on (`first`: listed as busy).
    assert seen(tmp_path, BUSY, QUIET, QUIET, said=said) == [(first, []), ("dim", []), ("dim", [])]

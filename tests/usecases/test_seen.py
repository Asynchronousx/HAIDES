"""`usecases/seen` in the real wiring over the fakes: a question at the
end of a turn stops being «needs you» once its live terminal was on a reported screen for a second, and is orange
again once something is said in its conversation. The fake clock gives every instant; every expected value is
written out here.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # transcript lines

import pytest                                                                # tables of cases

from ade import launcher                                                     # a second backend over the same store
from ade.model.command_line import CliError, CliResult, CommandLine          # a list that fails
from ade.model.settings import SEEN_AFTER_S                                  # the bound under test
from ade.model.view import select                                            # the selection
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

ASKS, OTHER, CALM = "0000000a", "0000000b", "0000000c"                       # a question; another; your turn
PROMPT = {"type": "user", "message": {"role": "user", "content": "made-up prompt"}}  # a person's prompt
ANSWER = {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "made-up?"}]}}
SYSTEM = {"type": "system", "subtype": "away_summary", "content": "made-up summary"}  # nobody answered it
MODE = {"type": "permission-mode", "permissionMode": "auto"}                 # nobody answered it either
QUESTION, SEEN = ("needs you", True, "needs_you"), ("", False, "done")  # (words, orange, group): a seen
                                                                             # question is calm at once
WAITS = ({}, {"0000000a": (1_800_000_000.0, 2)})                             # `seen.json` once the question waits (no
                                                                             # mark; its wait from the fake wall clock's
                                                                             # first instant, at two turns)


def jsonl(*lines) -> bytes:
    """Lines as a transcript holds them."""
    return b"".join(json.dumps(line).encode() + b"\n" for line in lines)     # JSON lines


def asks(key: str = ASKS, **fields) -> dict:
    """A running background session that ended its turn with a question: blocked, idle, nothing named."""
    return entry(key, state="blocked", status="idle", **fields)              # the recorded shape


def talk(rig, key: str = ASKS, *lines):
    """The row's conversation: a prompt and an answer that asks, unless other lines are given; its path."""
    sid = f"00000000-0000-4000-8000-{int(key, 16):012x}"                     # `rig.entry`'s conversation id
    return rig.transcripts_reader.write(sid, jsonl(*(lines or (PROMPT, ANSWER))))  # two turns


def shown(rig, key: str = ASKS) -> tuple:
    """The row as pushed: (words, orange, group)."""
    row = next(r for r in rig.hub.state()["rows"] if r["key"] == key)        # as a page draws it
    return row["words"], row["orange"], row["group"]


async def on_screen(rig, key: str = ASKS, visible: bool = True, screen: bool = True, open: bool = True) -> None:
    """A page opens (its window `visible`, its terminal reported on screen or not), the row is selected and, with
    `open`, attached at once (the explicit open); without, the attach rule alone decides (a card for a row with no
    process)."""
    rig.join(visible=visible, on_screen=screen)                              # a page and its reports
    rig.hub.apply(lambda view: select(view, key))                            # selected
    await rig.sessions.poll_once()                                           # listed: the rule runs
    if open:                                                                 # ↵, or a click
        await rig.terminal.attach(rig.row(key), explicit=True)               # attached now


async def polls(rig, *gaps: float) -> list:
    """A poll now, then one after each gap (seconds on the fake clock); the row as pushed after each."""
    await rig.sessions.poll_once()                                           # the look begins here
    seen = [shown(rig)]                                                      # as pushed
    for gap in gaps:                                                         # time passes, then a poll
        await rig.clock.advance(gap)
        await rig.sessions.poll_once()
        seen.append(shown(rig))
    return seen


def test_the_bound_is_the_plans():
    # Catches: «a second» changed in passing.
    assert SEEN_AFTER_S == 1.0


def test_marked_after_a_second_of_its_live_terminal_on_a_reported_screen(tmp_path):
    # Catches: a question that stays «needs you» for days although the person looked at it, or one
    # calmed before its terminal was in sight for a second.
    async def body():
        rig = Rig(tmp_path, [asks()])                                        # one question
        talk(rig)                                                            # a prompt, an answer that asks
        await on_screen(rig)                                                 # a page shows its live terminal
        return await polls(rig, 0.5, 0.5), rig.hub.state()["need_you"], rig.adapters.seen.writes
    seen, need_you, writes = asyncio.run(body())
    assert seen == [QUESTION, QUESTION, SEEN] and need_you == 0              # after one second, not before
    assert writes == [WAITS, ({"0000000a": 2}, {})]                          # its wait; its two turns, the wait ended


def test_never_by_two_polls_a_millisecond_apart(tmp_path):
    # Catches: «two polls with a window visible» as the look (commands poll too, milliseconds apart).
    async def body():
        rig = Rig(tmp_path, [asks()])
        talk(rig)
        await on_screen(rig)
        return await polls(rig, 0.001, 0.001), rig.adapters.seen.writes
    assert asyncio.run(body()) == ([QUESTION] * 3, [WAITS])                  # nothing marked: only its wait written


@pytest.mark.parametrize("how", ["card", "no page", "not on screen", "window hidden"])
def test_never_by_a_card_with_no_page_or_with_the_terminal_out_of_sight(tmp_path, how):
    # Catches: a row calmed while its question was never on screen: a card in the pane (the row not running), no
    # page at all (`Sessions` starts «visible» before any page exists), a panel over the terminal, a hidden window.
    async def body():
        rig = Rig(tmp_path, [asks(pid=None) if how == "card" else asks()])  # not running: the pane shows a card
        talk(rig)
        if how == "no page":                                                 # selected, nothing opened
            rig.hub.apply(lambda view: select(view, ASKS))
        else:
            await on_screen(rig, visible=how != "window hidden", screen=how != "not on screen", open=how != "card")
        return await polls(rig, 2.0, 2.0, 2.0), rig.adapters.seen.writes
    assert asyncio.run(body()) == ([QUESTION] * 4, [WAITS])                  # no mark: only its wait written


@pytest.mark.parametrize("line, again", [(PROMPT, True), (ANSWER, True), (SYSTEM, False), (MODE, False)])
def test_orange_again_once_something_is_said_not_for_a_line_nobody_answered(tmp_path, line, again):
    # Catches: a mark by the file's size (a `system` line would make it orange again) or a seen row that never
    # comes back when the conversation goes on.
    async def body():
        rig = Rig(tmp_path, [asks()])
        path = talk(rig)
        await on_screen(rig)
        await polls(rig, 1.0)                                                # seen
        rig.transcripts_reader.append(path, jsonl(line))                     # one more line
        return await polls(rig)
    assert asyncio.run(body()) == [QUESTION if again else SEEN]


@pytest.mark.parametrize("waiting", ["permission prompt", "input needed"])
def test_a_pending_dialog_stays_orange_however_long_it_is_looked_at(tmp_path, waiting):
    # Catches: a permission prompt or an input calmed by a look: the agent is stopped in the middle of its work.
    async def body():
        rig = Rig(tmp_path, [asks(waitingFor=waiting)])
        talk(rig)
        await on_screen(rig)
        return await polls(rig, 2.0, 2.0), rig.adapters.seen.writes
    seen, writes = asyncio.run(body())
    assert [s[1:] for s in seen] == [(True, "needs_you")] * 3 and writes == [WAITS]  # its wait, no mark


def test_the_marked_row_keeps_its_place_the_order_is_the_first_starts(tmp_path):
    # Catches: the row jumping at the poll that marks it, or when the selection leaves it (rows never move).
    async def body():
        rig = Rig(tmp_path, [asks(startedAt=1794508000001), entry(CALM, startedAt=1794508000002)])  # CALM newer
        talk(rig)
        await on_screen(rig)
        await polls(rig, 1.0)                                                # seen, still selected
        before = [r["key"] for r in rig.hub.state()["rows"]]                 # the list's order
        rig.hub.apply(lambda view: select(view, CALM))                       # the person moves on
        await rig.sessions.poll_once()
        return before, [r["key"] for r in rig.hub.state()["rows"]], shown(rig)
    before, after, row = asyncio.run(body())
    assert before == [CALM, ASKS] and after == [CALM, ASKS] and row == SEEN    # the newer first, both times


def test_kept_across_a_restart_of_the_backend(tmp_path):
    # Catches: every question orange again after a restart of the backend, whether its row is selected or not.
    async def body():
        rig = Rig(tmp_path / "one", [asks(), asks(OTHER)])
        talk(rig)
        talk(rig, OTHER)
        await on_screen(rig)
        await polls(rig, 1.0)                                                # ASKS seen
        kept = dict(rig.adapters.seen.marks)                                 # the file
        again = Rig(tmp_path / "two", [asks(), asks(OTHER)])                 # a new backend
        talk(again)
        talk(again, OTHER)
        again.adapters.seen.marks = dict(kept)                               # over the same file
        await launcher.start(again.backend)                                  # nothing selected: read
        first = shown(again)
        again.hub.apply(lambda view: select(view, ASKS))                     # the person is on it at the next start
        await again.backend.seen.load()                                      # read with it selected
        await again.sessions.poll_once()
        return kept, first, shown(again), shown(again, OTHER)
    kept, first, selected, other = asyncio.run(body())
    assert kept == {"0000000a": 2} and first == SEEN and selected == SEEN and other == QUESTION


def test_an_unreadable_file_reads_as_no_mark_said_once(tmp_path):
    # Catches: a damaged file that stops the start, or one read as marks.
    async def body():
        rig = Rig(tmp_path, [asks()])
        talk(rig)
        rig.adapters.seen.marks, rig.adapters.seen.unreadable = {"0000000a": 2}, "not JSON"  # damaged
        await launcher.start(rig.backend)
        return shown(rig), [e for e in rig.log.events if e[0] == "seen.unreadable"]
    row, said = asyncio.run(body())
    assert row == QUESTION and said == [("seen.unreadable", {"error": "SeenStoreError: seen.json: not JSON"})]


def test_a_failed_or_misshapen_read_drops_no_mark_a_whole_one_does_at_the_next_write(tmp_path):
    # Catches: marks dropped because a read of the list failed or changed shape (every question orange again
    # after one bad read), or marks of deleted sessions kept for ever.
    def failed():
        return CliError("made-up failure", CliResult(CommandLine(("claude",), "/"), 1, "", "made-up"))

    async def look(rig, key):                                                # the person looks at one row
        rig.hub.apply(lambda view: select(view, key))
        await rig.sessions.poll_once()
        await rig.terminal.attach(rig.row(key), explicit=True)
        await polls(rig, 1.0)

    async def body():
        rig = Rig(tmp_path, [asks(), asks(OTHER), asks(CALM)])
        paths = {key: talk(rig, key) for key in (ASKS, OTHER, CALM)}        # three questions
        rig.join()                                                           # one page, on screen
        await look(rig, ASKS)
        await look(rig, OTHER)                                               # two marks
        rig.cli.list_error = failed()                                        # the list fails
        await rig.sessions.poll_once()
        rig.cli.list_error = None
        rig.cli.entries = [asks(), {"kind": "remote"}, asks(CALM)]           # OTHER's entry misshapen
        await look(rig, CALM)                                                # a third mark, written
        after_bad = dict(rig.adapters.seen.marks)
        rig.cli.entries = [asks(), asks(CALM)]                               # OTHER deleted: a whole read
        await rig.sessions.poll_once()
        rig.transcripts_reader.append(paths[CALM], jsonl(PROMPT, ANSWER))   # CALM's conversation goes on
        await polls(rig, 1.0, 1.0)                                           # CALM said more: looked at again
        return after_bad, dict(rig.adapters.seen.marks)
    after_bad, last = asyncio.run(body())
    assert after_bad == {"0000000a": 2, "0000000b": 2, "0000000c": 2}       # nothing dropped by the bad reads
    assert last == {"0000000a": 2, "0000000c": 4}                            # dropped at the next write

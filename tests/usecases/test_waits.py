"""Who waits and since when, through `usecases/seen` and `usecases/sessions` over the fakes:
the app notes on the wall clock when it first saw a row orange in its present wait, keeps it beside the
row's mark in `seen.json`, and drops it when the row stops being orange or its conversation grows. The fake clock
gives every instant (its wall clock starts at 1,800,000,000 s); every expected value is written out here.
"""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # a row of a CLI that says more

from ade import launcher                                                     # a second backend over the same store
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from tests.fakes.source import FakeSource                                    # another CLI
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.usecases.test_seen import ANSWER, PROMPT, asks, jsonl, on_screen, polls, talk  # a question, a look

WAITS, CALM = "0000000a", "0000000c"                                         # a row that waits; a calm one
T0 = 1_800_000_000.0                                                         # the fake wall clock at the start


def approval(key: str = WAITS, **fields) -> dict:
    """A running background row that waits on a permission prompt (a pending dialog)."""
    return entry(key, state="blocked", status="waiting", waitingFor="permission prompt", **fields)


def pushed(rig, key: str = WAITS) -> tuple:
    """(the row's `waited`, the state's `waited`, «n need you») as pushed."""
    state = rig.hub.state()                                                  # what pages draw
    return next(r["waited"] for r in state["rows"] if r["key"] == key), state["waited"], state["need_you"]


def test_a_wait_noted_at_its_first_orange_poll_reads_12m_after_720_s(tmp_path):
    # Catches: no age said for who waits, an age taken from another clock (the poll's monotonic one), or rounded up.
    async def body():
        rig = Rig(tmp_path, [entry(WAITS), entry(CALM)])                     # calm at first
        await rig.sessions.poll_once()                                       # no wait
        before = pushed(rig)
        rig.cli.entries = [approval(), entry(CALM)]                          # it needs approval now
        await rig.sessions.poll_once()                                       # the wait begins at T0
        at_once, writes = pushed(rig), list(rig.adapters.seen.writes)
        await rig.clock.advance(720)                                         # twelve minutes
        await rig.sessions.poll_once()
        return before, at_once, writes, pushed(rig), pushed(rig, CALM)
    before, at_once, writes, later, calm = asyncio.run(body())
    assert before == ("", "", 0) and at_once == ("", "", 1)                  # nothing under a minute
    assert writes == [({}, {WAITS: (T0, None)})]                             # written once, when it began
    assert later == ("12m", "12m", 1) and calm == ("", "12m", 1)             # the row and the head


def test_written_when_a_wait_starts_or_ends_never_at_every_poll(tmp_path):
    # Catches: `seen.json` written at every poll (a disk write a second), or a wait that ends without being written.
    async def body():
        rig = Rig(tmp_path, [approval()])
        for _ in range(4):                                                   # four polls, nothing changes
            await rig.sessions.poll_once()
            await rig.clock.advance(1)
        rig.cli.entries = [entry(WAITS)]                                     # answered: calm
        await rig.sessions.poll_once()
        await rig.sessions.poll_once()
        return rig.adapters.seen.writes, pushed(rig)
    writes, last = asyncio.run(body())
    assert writes == [({}, {WAITS: (T0, None)}), ({}, {})] and last == ("", "", 0)  # its start, its end


def test_a_look_that_marks_a_question_seen_drops_its_wait(tmp_path):
    # Catches: a question the person looked at still counted as waiting (its age in the head, `w` going to it).
    async def body():
        rig = Rig(tmp_path, [asks()])                                        # a question at the end of a turn
        talk(rig)                                                            # its two turns
        await on_screen(rig)                                                 # a page shows its live terminal
        first = dict(rig.adapters.seen.waits)                                # the wait began at that poll
        await rig.clock.advance(120)                                         # two minutes
        await polls(rig, 1.0)                                                # looked at for a second: marked
        return first, pushed(rig), rig.adapters.seen.waits, rig.adapters.seen.marks
    first, last, waits, marks = asyncio.run(body())
    assert first == {WAITS: (T0, 2)} and last == ("", "", 0) and waits == {} and marks == {WAITS: 2}


def test_a_grown_conversation_starts_the_wait_again_at_the_new_instant(tmp_path):
    # Catches: the age of a wait the person already answered (a new question after the answer is a new wait), or the
    # turns read only for questions, never for a pending dialog.
    async def body():
        rig = Rig(tmp_path, [approval()])                                    # a pending dialog: counted too
        path = talk(rig)                                                     # two turns
        await rig.sessions.poll_once()                                       # the wait begins at T0, at two turns
        await rig.clock.advance(300)
        rig.transcripts_reader.append(path, jsonl(PROMPT, ANSWER))           # four turns: the conversation went on
        await rig.sessions.poll_once()                                       # a new wait at T0 + 300
        again = dict(rig.adapters.seen.waits)
        await rig.clock.advance(720)
        await rig.sessions.poll_once()
        return again, pushed(rig)
    again, later = asyncio.run(body())
    assert again == {WAITS: (T0 + 300, 4)} and later == ("12m", "12m", 1)    # not 17m


def test_turns_that_cannot_be_read_neither_start_nor_end_a_wait(tmp_path):
    # Catches: an unreadable conversation read as a grown one (the age reset at every failed read), or as an end.
    async def body():
        rig = Rig(tmp_path, [approval()])
        talk(rig)                                                            # two turns
        await rig.sessions.poll_once()                                       # the wait begins at T0, at two turns
        reader, real = rig.transcripts_reader, rig.transcripts_reader.read_from  # the fake's own read
        async def refused(path, offset):                                     # the disk refuses
            raise OSError(5, "made-up input/output error")
        reader.read_from = refused
        await rig.clock.advance(400)
        await rig.sessions.poll_once()                                       # unreadable: nothing changes
        during = dict(rig.adapters.seen.waits)
        reader.read_from = real                                              # readable again, the same two turns
        await rig.clock.advance(400)
        await rig.sessions.poll_once()
        return during, rig.adapters.seen.waits, len(rig.adapters.seen.writes), pushed(rig)
    during, after, writes, last = asyncio.run(body())
    assert during == after == {WAITS: (T0, 2)} and writes == 1 and last == ("13m", "13m", 1)


def test_a_row_whose_turns_are_never_known_still_waits_from_its_first_orange_poll(tmp_path):
    # Catches: a wait that needs a readable conversation to begin (the orange begins it; no turns means no change).
    async def body():
        rig = Rig(tmp_path, [approval()])                                    # no conversation written at all
        await rig.sessions.poll_once()
        await rig.clock.advance(61)
        await rig.sessions.poll_once()
        return rig.adapters.seen.waits, pushed(rig)
    assert asyncio.run(body()) == ({WAITS: (T0, None)}, ("1m", "1m", 1))


def test_a_read_that_is_not_whole_keeps_the_waits_a_whole_one_drops_a_row_gone(tmp_path):
    # Catches: waits lost after one misshapen read of the list (every age back to nothing), or kept for ever.
    async def body():
        rig = Rig(tmp_path, [approval(), approval(CALM)])                    # two waits
        await rig.sessions.poll_once()
        rig.cli.entries = [approval(CALM), {"kind": "remote"}]               # WAITS missing, the read misshapen
        await rig.clock.advance(5)
        await rig.sessions.poll_once()
        kept = dict(rig.adapters.seen.waits)                                 # nothing written: nothing ended
        rig.cli.entries = [approval()]                                       # CALM gone, a whole read
        await rig.clock.advance(5)
        await rig.sessions.poll_once()
        rig.cli.entries = [approval()]                                       # nothing changes
        rig.cli.entries.append(entry("0000000d", state="blocked", status="waiting", waitingFor="input needed"))
        await rig.sessions.poll_once()                                       # a new wait: written, CALM's dropped
        return kept, rig.adapters.seen.waits
    kept, last = asyncio.run(body())
    assert kept == {WAITS: (T0, None), CALM: (T0, None)}                     # both kept
    assert last == {WAITS: (T0, None), "0000000d": (T0 + 10, None)}          # CALM's gone at the next write


def test_a_cli_that_says_since_when_a_session_waits_is_believed(tmp_path):
    # Catches: a session that has waited for two hours in another terminal read as one that begins to wait now; a wait
    # that begins again whenever its CLI writes down another instant; one that begins in a moment still to come.
    async def body():
        rig, other = Rig(tmp_path, []), FakeSource("lists")                  # a CLI that lists its sessions itself
        rig.backend.sources.add(other)
        first, second = (replace(row_from_entry(approval(key)), waiting_since=T0 + off)
                         for key, off in ((WAITS, -7200), (CALM, 60)))
        other.rows = (first, second)
        await rig.sessions.poll_once("lists/")
        began, said = dict(rig.adapters.seen.waits), pushed(rig, f"lists/{WAITS}")
        other.rows = (replace(first, waiting_since=T0 + 10), second)         # it waits still
        await rig.clock.advance(60)
        await rig.sessions.poll_once("lists/")
        return began, said, rig.adapters.seen.waits, pushed(rig, f"lists/{WAITS}")
    began, said, after, later = asyncio.run(body())
    assert began == {f"lists/{WAITS}": (T0 - 7200, None), f"lists/{CALM}": (T0, None)} == after
    assert said == ("2h", "2h", 2) == later


def test_kept_across_a_new_seen_on_the_same_store(tmp_path):
    # Catches: every age back to nothing after a restart of the app.
    async def body():
        rig = Rig(tmp_path / "one", [approval()])
        await rig.sessions.poll_once()                                       # the wait begins at T0
        again = Rig(tmp_path / "two", [approval()])                          # a new backend
        again.adapters.seen.marks, again.adapters.seen.waits = {}, dict(rig.adapters.seen.waits)  # the same file
        await again.clock.advance(3 * 3600)                                  # three hours later
        await launcher.start(again.backend)                                  # read at start, then a poll
        return pushed(again)
    assert asyncio.run(body()) == ("3h", "3h", 1)


def test_a_file_with_marks_only_loads_with_no_wait(tmp_path):
    # Catches: a `seen.json` written before this change (marks only) refused, its marks lost.
    async def body():
        rig = Rig(tmp_path, [asks(), approval(CALM)])
        talk(rig)                                                            # two turns: the mark matches
        rig.adapters.seen.marks, rig.adapters.seen.waits = {WAITS: 2}, {}    # as the store reads an old file
        await launcher.start(rig.backend)
        state = rig.hub.state()
        return [(r["key"], r["words"], r["waited"]) for r in state["rows"]], rig.adapters.seen.waits
    rows, waits = asyncio.run(body())
    assert rows == [(CALM, "needs approval", ""), (WAITS, "", "")]  # the mark kept (calm: no words); CALM from now
    assert waits == {CALM: (T0, None)}


def test_a_failed_write_is_logged_and_the_wait_stays_in_memory(tmp_path):
    # Catches: a full disk that loses the wait or stops the poll.
    async def body():
        rig = Rig(tmp_path, [approval()])
        rig.adapters.seen.unwritable = "made-up: no space left"              # the disk refuses
        await rig.sessions.poll_once()
        await rig.clock.advance(180)
        await rig.sessions.poll_once()
        return pushed(rig), [e[0] for e in rig.log.events if e[0] == "seen.unwritten"]
    assert asyncio.run(body()) == (("3m", "3m", 1), ["seen.unwritten"])


def test_the_turns_of_a_pending_dialog_cost_one_read_of_its_file(tmp_path):
    # Catches: a second read of a conversation file in the same poll (the read `has_prompt` already makes) for a
    # row with a pending dialog; such a row's `has_prompt` is never asked.
    async def body():
        rig = Rig(tmp_path, [approval()])
        talk(rig)
        reader, real, reads = rig.transcripts_reader, rig.transcripts_reader.read_from, []
        async def counted(path, offset):                                     # every read of a file, recorded
            reads.append(offset)
            return await real(path, offset)
        reader.read_from = counted
        await rig.sessions.poll_once()
        return reads
    reads = asyncio.run(body())
    assert reads == [0]                                                      # one read, from the start

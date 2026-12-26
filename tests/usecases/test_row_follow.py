"""The name and the pin follow the row («the row is the person's unit»: a `/clear` or a `/branch` keeps the row, so
it keeps what the person gave it), through the table over the fakes: a renamed, pinned background row listed under a
new conversation is pushed at that very read with its label, pinned, at its place; the conversation left is in the
history under its label, not pinned; restored, it is a second row, not pinned, and while its row runs another
conversation the restore is refused with nothing written; a fork of the row's new conversation is named after
the label. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.model.record import HIDDEN, LOST                                    # the states
from ade.usecases.commands.table import PAGE_CALLER                          # the page
from tests.fakes.fork_source import FakeForkSource                           # the forks' job files
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring over the fakes
from tests.usecases.test_hide import LOW, MID, OUTSIDE, TOP, sid, three      # three listed rows; a script
from tests.usecases.test_pin import drawn, pin                               # (key, pinned) as pushed; a pin
from tests.usecases.test_record_fork import F, P, arrives, forked, label, owned, parent  # an own session's fork

CLEARED = "00000000-0000-4000-8000-0000000000ee"                             # `/clear`: a new conversation
LATER = 1794508000999                                                        # a start after every row's
S1, S2 = "00000000-0000-4000-8000-0000000000b1", "00000000-0000-4000-8000-0000000000b2"  # a terminal's two
TAKEN = {"ok": False, "error": "restore: its session runs another conversation now (after /clear or /branch): type "
                               "/resume in that session to go back to this one"}  # the refusal, as answered


async def named(rig, key: str, text: str) -> None:
    """`key` renamed `text` and pinned, as the person does on the page."""
    await rig.table.call("rename", {"session": key, "label": text}, PAGE_CALLER)  # its name
    await pin(rig, key)                                                      # on top


def hold(rig) -> asyncio.Event:
    """Every resume waits until the event is set (a labelled entry's wake passes its name too)."""
    gate, resume = asyncio.Event(), rig.cli.run_resume                       # held; the fake's own

    async def held(line):
        """Recorded once let go."""
        await gate.wait()                                                    # until the case lets it go
        return await resume(line)                                            # as the fake does
    rig.cli.run_resume = held                                                # this rig's `claude` only
    return gate                                                              # set by the case


def pushed(rig, key: str) -> tuple:
    """The pushed row `key`: its name, Claude Code's name, its pin."""
    row = next(r for r in rig.hub.state()["rows"] if r["key"] == key)       # as the page draws it
    return row["name"], row["listed_name"], row["pinned"]                    # what the person reads


def test_a_cleared_background_row_is_pushed_named_pinned_and_at_its_place_at_the_same_read(tmp_path):
    # Catches: a renamed, pinned row read by its new conversation's first prompt (the person's «General»), pushed
    # unpinned for one read, or placed by the new conversation's start (it would jump on top once unpinned).
    async def body():
        rig = await three(tmp_path)                                          # TOP, MID, LOW
        await named(rig, LOW, "my parser")                                   # LOW named, on top
        before, first = drawn(rig), rig.row(LOW).first_started_at           # its place, its first start
        rig.cli.entries = [entry(TOP), entry(MID), entry(LOW, sessionId=CLEARED, startedAt=LATER)]  # `/clear`
        await rig.sessions.poll_once()                                       # the ONE read that lists it
        at_once = drawn(rig), pushed(rig, LOW), rig.row(LOW).first_started_at  # pushed by that read
        await pin(rig, LOW)                                                  # unpinned now
        return before, first, at_once, drawn(rig)
    before, first, (rows, names, placed), unpinned = asyncio.run(body())
    assert rows == before == [(LOW, True), (TOP, False), (MID, False)]      # pinned at that very read
    assert names == ("my parser", "made-up text 0000000a", True) and placed == first  # its name; its place
    assert unpinned == [(TOP, False), (MID, False), (LOW, False)]            # back at its own place, not the start's


def test_the_conversation_left_is_in_the_history_under_its_label_and_holds_no_pin(tmp_path):
    # Catches: the history naming the conversation left by Claude Code's name only, or a pin kept on it.
    async def body():
        rig = await three(tmp_path)
        await named(rig, LOW, "my parser")                                   # LOW named, on top
        rig.cli.entries = [entry(TOP), entry(MID), entry(LOW, sessionId=CLEARED)]  # `/clear`
        await rig.sessions.poll_once()
        history = (await rig.table.call("history", {}, PAGE_CALLER))["result"]  # the hidden, last hidden first
        left = rig.adapters.record.record.entries[sid(LOW)]                  # as written
        return [(h["session_id"], h["name"]) for h in history], (left.state, left.label, left.pinned_at)
    assert asyncio.run(body()) == ([(sid(LOW), "my parser")], (HIDDEN, "my parser", None))


def test_a_restored_conversation_left_is_a_second_row_not_pinned(tmp_path):
    # Catches: a restore that hands the row's pin back to the conversation left (two pinned rows for one), or that
    # takes the name or the pin from the row that carries on.
    async def body():
        rig = Rig(tmp_path, [entry(TOP), interactive(sessionId=S1)])         # a plain terminal, own
        await rig.sessions.load_record()
        await rig.sessions.poll_once()                                       # both recorded
        rig.adapters.process_end.cli = rig.cli                               # a wake can run
        rig.join()                                                           # a page
        await named(rig, f"sid:{S1}", "my shell")                            # named, on top
        rig.cli.entries = [entry(TOP), interactive(sessionId=S2)]            # `/clear`: the same pid, a new id
        await rig.sessions.poll_once()                                       # carried by its pid
        carried = drawn(rig), pushed(rig, f"sid:{S2}")                       # the row, under its new key
        gate = hold(rig)                                                     # the restore's wake held
        answer = await rig.table.call("restore", {"session_id": S1}, PAGE_CALLER)  # back from the history
        await rig.settle()
        rows, state = drawn(rig), rig.adapters.record.record.entries[S1].state  # asleep beside the row
        gate.set()                                                           # the wake let go
        await rig.settle()
        return carried, answer["ok"], rows, state
    carried, ok, rows, state = asyncio.run(body())
    assert carried == ([(f"sid:{S2}", True), (TOP, False)], ("my shell", None, True))
    assert ok and state == LOST and rows == [(f"sid:{S2}", True), (f"sid:{S1}", False), (TOP, False)]  # by start


async def cleared(tmp_path) -> Rig:
    """TOP, MID, LOW listed; LOW named and pinned, then `/clear`ed: its conversation left is hidden, its row runs the
    new one under the same short id."""
    rig = await three(tmp_path)                                              # TOP, MID, LOW
    await named(rig, LOW, "my parser")                                       # LOW named, on top
    rig.cli.entries = [entry(TOP), entry(MID), entry(LOW, sessionId=CLEARED)]  # `/clear`
    await rig.sessions.poll_once()                                           # carried; the conversation left hidden
    return rig                                                               # for the case


async def refused_restore(rig, caller) -> tuple:
    """`restore` of LOW's conversation left by `caller` while LOW runs the new one: the answer, and whether the
    record, its writes, Claude Code's lines, the history and the rows (pushed, then after one more read) stayed."""
    left, writes, lines = rig.sessions.record.entry(sid(LOW)), len(rig.adapters.record.writes), len(rig.cli.lines)
    history, rows = (await rig.table.call("history", {}, PAGE_CALLER))["result"], drawn(rig)  # before
    answer = await rig.table.call("restore", {"session_id": sid(LOW)}, caller)  # refused, or not
    await rig.settle()                                                       # anything it started
    kept = (rig.sessions.record.entry(sid(LOW)) == left, len(rig.adapters.record.writes) == writes,
            len(rig.cli.lines) == lines, drawn(rig) == rows)                 # nothing written, read or pushed
    await rig.sessions.poll_once()                                           # one more read
    again = (await rig.table.call("history", {}, PAGE_CALLER))["result"] == history, drawn(rig) == rows  # the same
    return answer, kept, again, (left.state, left.hidden_at is not None, left.label)


def test_a_restore_while_its_row_runs_another_conversation_is_refused_and_writes_nothing(tmp_path):
    # Catches: a restore that answers a failure after writing the entry lost (out of the history, drawn nowhere
    # until the row ends), or one that draws it in place of the row that carries on.
    async def body():
        rig = await cleared(tmp_path)                                        # LOW runs the new conversation
        rig.join()                                                           # a page
        return await refused_restore(rig, PAGE_CALLER)                       # the person's restore
    answer, kept, again, left = asyncio.run(body())
    assert answer == TAKEN and kept == (True, True, True, True) and again == (True, True)
    assert left == (HIDDEN, True, "my parser")                               # still the history's, named


def test_an_outside_caller_gets_the_same_refusal(tmp_path):
    # Catches: a script told «a person's» (it could not have restored it either), or a write made for it.
    async def body():
        rig = await cleared(tmp_path)                                        # LOW runs the new conversation
        return await refused_restore(rig, OUTSIDE)                           # a script's restore
    answer, kept, again, _ = asyncio.run(body())
    assert answer == TAKEN and kept == (True, True, True, True) and again == (True, True)


def test_once_its_row_ended_the_conversation_left_is_restored_asleep_at_its_place_and_selected(tmp_path):
    # Catches: the refusal outliving the row that caused it (a restore that never works again).
    async def body():
        rig = await cleared(tmp_path)                                        # LOW runs the new conversation
        rig.adapters.process_end.cli = rig.cli                               # a wake can run
        rig.join()                                                           # a page
        rig.cli.entries = [entry(TOP), entry(MID)]                           # LOW's row ended
        await rig.sessions.poll_once()                                       # no row lists its key now
        gate = hold(rig)                                                     # the restore's wake held
        answer = await rig.table.call("restore", {"session_id": sid(LOW)}, PAGE_CALLER)  # back from the history
        await rig.settle()
        shown = drawn(rig), rig.hub.view.selected, rig.sessions.record.entry(sid(LOW)).state  # asleep, selected
        gate.set()                                                           # the wake let go
        await rig.settle()
        return answer["ok"], shown
    ok, (rows, selected, state) = asyncio.run(body())
    assert ok and state == LOST and selected == LOW                          # lost: drawn asleep, selected
    assert rows == [(TOP, False), (MID, False), (LOW, False)]                # at its place, not pinned


def test_a_fork_of_a_renamed_row_cleared_in_the_same_read_is_named_after_the_label(tmp_path):
    # Catches: a fork of the row's new conversation named after Claude Code's name, the label left behind.
    async def body():
        new = "00000000-0000-4000-8000-0000000000a2"                         # P's new conversation
        rig = await owned(tmp_path, FakeForkSource({F: new}))                # P own; the fork's file names `new`
        await rig.table.call("rename", {"session": P, "label": "my parser"}, PAGE_CALLER)  # P named
        one = await arrives(rig, parent(sessionId=new), forked())            # the `/clear` and the fork at once
        two = await arrives(rig, parent(sessionId=new), forked())            # the next read takes the fork
        return one, two, label(rig, F), rig.sessions.record.entry(new).label  # the fork's; the row's new one
    assert asyncio.run(body()) == ([P], [F, P], "my parser - Fork", "my parser")

"""`move` through the table over the fakes (the list put in order by hand): a session above or under the one named, at
once and with no read of the list; a new session still on top; the place kept through a restart, a wake, a `/clear`, a
hide and its restore; the border of the pinned rows; every session back in the order of their starts; refusals in words
that change nothing; the filter; an outside caller and the quiet period; then acts chosen at random, restarts among
them, against a plain list. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async
import random                                                                # the acts, by fixed seeds
from dataclasses import replace                                              # a record with one entry less

import pytest                                                                # cases

from ade.adapters.record_store import RecordRead                             # an order that could not be read
from ade.model import own as rules                                           # the real claim policy
from ade.model.record import HIDDEN                                          # a hidden entry
from ade.usecases.commands.table import PAGE_CALLER                          # the page
from tests.usecases.rig import Rig, Sink, entry, interactive                 # the real wiring over the fakes
from tests.usecases.test_hide import LOW, MID, OUTSIDE, TOP, sid, three      # three listed rows, MID selected
from tests.usecases.test_recorded_rows import L, after, before               # a row asleep after a restart

NEW = "0000000d"                                                             # a session started after the three
HOW = "move: name the session and one neighbour (`before` or `after`), or `newest` alone: nothing was moved"


def drawn(rig) -> list:
    """The pushed rows' keys, in order, a pinned one with a `*`, one put by hand with a `+`."""
    return [r["key"] + "*" * r["pinned"] + "+" * r.get("placed", False) for r in rig.hub.state()["rows"]]  # as drawn


async def move(rig, key: str, caller=PAGE_CALLER, **args) -> dict:
    """`move` of `key`, with `before` or `after`, and `pinned` when given."""
    return await rig.table.call("move", {"session": key, **args}, caller)    # through the table


def test_a_session_is_put_above_or_under_the_one_named_and_the_answer_says_where(tmp_path):
    # Catches: a row on the wrong side of its neighbour, or an answer the page could not say aloud.
    async def body():
        rig = await three(tmp_path)                                          # TOP, MID, LOW; MID selected
        seen = [await move(rig, LOW, before=TOP), drawn(rig)]                # the last one on top
        seen += [await move(rig, LOW, after=TOP), drawn(rig)]                # under the first
        seen += [await move(rig, TOP, after=MID), drawn(rig), [r["number"] for r in rig.hub.state()["rows"]]]  # the end
        return seen
    seen = asyncio.run(body())
    assert seen[0] == {"ok": True, "result": {"key": LOW, "place": 1, "of": 3, "pinned": False}}
    assert seen[1] == [LOW + "+", TOP, MID]                                  # one number: the row moved
    assert seen[2]["result"] == {"key": LOW, "place": 2, "of": 3, "pinned": False} and seen[3] == [TOP, LOW + "+", MID]
    assert seen[4]["result"]["place"] == 3 and seen[5] == [LOW + "+", MID, TOP + "+"]
    assert seen[6] == [1, 2, 3]                                              # the numbers are places


def test_a_move_reads_no_list_moves_no_selection_opens_nothing_and_raises_no_event(tmp_path):
    # Catches: a move that asks Claude Code for the list (which can fail), selects or opens its row, or notifies.
    async def body():
        rig = await three(tmp_path)
        was = (len(rig.cli.lines), rig.hub.view.selected, rig.hub.state()["events"], len(rig.ptys), rig.fed())
        done = await move(rig, LOW, before=TOP)
        return done, was, (len(rig.cli.lines), rig.hub.view.selected, rig.hub.state()["events"], len(rig.ptys), rig.fed())
    done, was, now = asyncio.run(body())
    assert done["ok"] is True, done
    assert now == was and was[1] == MID                                      # nothing read, selected, sent or said


def test_a_new_session_comes_on_top_and_the_next_reads_keep_the_order(tmp_path):
    # Catches: a new session under the rows put by hand, or a read of the list that puts them back.
    async def body():
        rig = await three(tmp_path)
        await move(rig, LOW, before=TOP)                                     # LOW TOP MID
        await rig.sessions.poll_once()                                       # a read
        kept = drawn(rig)
        rig.cli.entries = [entry(NEW), entry(TOP), entry(MID), entry(LOW)]   # one more
        await rig.sessions.poll_once()
        return kept, drawn(rig)
    assert asyncio.run(body()) == ([LOW + "+", TOP, MID], [NEW, LOW + "+", TOP, MID])


async def again(tmp_path, one: Rig, then: list) -> Rig:
    """The app started again over the record of `one`, with `then` listed."""
    two = Rig(tmp_path / "2", then)                                          # another start
    two.adapters.record.record = one.adapters.record.record                  # the same files
    two.settings.load()                                                      # the defaults, pushed
    await two.sessions.load_record()                                         # what was kept
    await two.sessions.poll_once()                                           # the first read
    return two


def test_the_order_is_kept_across_a_restart_for_a_row_asleep_and_for_the_one_a_wake_lists_again(tmp_path):
    # Catches: the order lost with the app, an asleep row back at its start's place, or a woken one.
    async def body():
        one = Rig(tmp_path / "1", before())                                  # the first start: L and the others
        await one.sessions.load_record(); await one.sessions.poll_once()
        keys = [r["key"] for r in one.hub.state()["rows"]]                   # as its starts order them
        assert keys.index(L) != 0
        await move(one, L, before=keys[0])                                   # L on top
        two = await again(tmp_path, one, after())                            # restarted: L no longer listed
        asleep = drawn(two)
        two.cli.entries = [*after(), entry(L, cwd="/home/user/project-9", startedAt=1794508000990)]  # woken: listed
        await two.sessions.poll_once()
        return asleep[0], next(r for r in one.hub.state()["rows"] if r["key"] == L)["recorded"], drawn(two)[0]
    assert asyncio.run(body()) == (L + "+", False, L + "+")


def test_a_clear_keeps_the_row_where_it_was_put(tmp_path):
    # Catches: a row that jumps back to its start's place at a `/clear`, or a number left on the conversation it left.
    async def body():
        rig = await three(tmp_path)
        await move(rig, LOW, before=TOP)
        cleared = "00000000-0000-4000-8000-0000000000ee"                     # `/clear`: a new conversation
        rig.cli.entries = [entry(TOP), entry(MID), entry(LOW, sessionId=cleared)]  # the same row, a new id
        await rig.sessions.poll_once()
        kept = rig.adapters.record.record.entries                            # as written
        return drawn(rig), kept[sid(LOW)].place, kept[sid(LOW)].state, kept[cleared].place is not None
    assert asyncio.run(body()) == ([LOW + "+", TOP, MID], None, HIDDEN, True)


def test_a_hidden_session_comes_back_where_it_was_put(tmp_path):
    # Catches: the place lost at a hide: restored, the row would stand at its start's place.
    async def body():
        rig = await three(tmp_path)
        await move(rig, LOW, before=MID)                                     # TOP LOW MID
        await rig.table.call("hide", {"session": LOW}, PAGE_CALLER)          # hidden
        gone = drawn(rig)
        await rig.table.call("restore", {"session_id": sid(LOW)}, PAGE_CALLER)  # back from the history
        await rig.sessions.poll_once()
        return gone, drawn(rig)
    assert asyncio.run(body()) == ([TOP, MID], [TOP, LOW + "+", MID])


def test_the_border_of_the_pinned_rows_is_crossed_only_when_asked(tmp_path):
    # Catches: a row put above a pinned one that is not pinned, or one put under the last that stays so.
    async def body():
        rig = await three(tmp_path)
        await rig.table.call("pin", {"session": LOW}, PAGE_CALLER)           # LOW* TOP MID
        seen = [await move(rig, MID, before=LOW), drawn(rig)]                # above a pinned row: pinned, on top
        seen += [await move(rig, MID, after=TOP), drawn(rig)]                # under one that is not: not pinned
        seen += [await move(rig, TOP, after=LOW, pinned=False), drawn(rig)]  # the border: under the last pinned, not one
        seen += [await move(rig, TOP, after=LOW, pinned=True), drawn(rig)]   # the border: the last pinned
        seen += [await move(rig, TOP, before=MID, pinned=False), drawn(rig)]  # back: the first of the others
        return seen
    seen = asyncio.run(body())
    assert all(a["ok"] for a in seen[::2]) and [a["result"]["pinned"] for a in seen[::2]] == [True, False, False, True, False]
    assert seen[1::2] == [[MID + "*", LOW + "*", TOP], [LOW + "*", TOP, MID], [LOW + "*", TOP, MID],
                          [LOW + "*", TOP + "*", MID], [LOW + "*", TOP, MID]]


def test_every_session_back_in_the_order_of_their_starts_the_pins_as_they_are(tmp_path):
    # Catches: «newest first» that leaves a number (a hidden session's too), or that takes the pins away.
    async def body():
        rig = await three(tmp_path)
        rig.cli.entries = [entry(NEW), entry(TOP), entry(MID), entry(LOW)]   # four
        await rig.sessions.poll_once()
        await move(rig, LOW, before=NEW); await move(rig, MID, before=NEW)   # LOW MID NEW TOP
        await rig.table.call("pin", {"session": TOP}, PAGE_CALLER)           # TOP* on top
        await rig.table.call("hide", {"session": LOW}, PAGE_CALLER)          # one moved row hidden
        was = drawn(rig)
        done = await rig.table.call("move", {"newest": True}, PAGE_CALLER)
        kept = rig.adapters.record.record.entries                            # as written
        return was, done, drawn(rig), [e.place for e in kept.values()], await rig.table.call("move", {"newest": True}, PAGE_CALLER)
    was, done, now, places, twice = asyncio.run(body())
    assert was == [TOP + "*", MID + "+", NEW] and done == {"ok": True, "result": {"moved": 2}}
    assert now == [TOP + "*", NEW, MID] and places == [None] * 4
    assert twice == {"ok": True, "result": {"moved": 0}}                     # nothing left to put back


REFUSED = [({}, HOW), ({"session": LOW}, HOW), ({"before": TOP}, HOW), ({"session": LOW, "before": TOP, "after": MID}, HOW),
           ({"session": LOW, "newest": True}, HOW), ({"newest": True, "before": TOP}, HOW), ({"newest": False}, HOW),
           ({"session": LOW, "before": TOP, "newest": True}, HOW),                       # a whole move, and all back
           ({"session": LOW, "before": LOW}, f"move: {LOW} cannot be its own neighbour: nothing was moved"),
           ({"session": LOW, "before": "0000000f"}, "no single session is named '0000000f'"),
           ({"session": "0000000f", "before": LOW}, "no single session is named '0000000f'")]


@pytest.mark.parametrize("args, words", REFUSED)
def test_too_little_too_much_or_a_neighbour_that_is_gone_moves_nothing(tmp_path, args, words):
    # Catches: a bare `move` that puts the whole list back, or a row that lands somewhere when its neighbour is gone.
    async def body():
        rig = await three(tmp_path)
        await move(rig, MID, before=TOP)                                     # MID TOP LOW
        writes = len(rig.adapters.record.writes)
        return await rig.table.call("move", args, PAGE_CALLER), drawn(rig), len(rig.adapters.record.writes) - writes
    assert asyncio.run(body()) == ({"ok": False, "error": words}, [MID + "+", TOP, LOW], 0)


def test_a_pid_row_a_session_not_own_and_one_with_no_entry_yet_are_refused_in_words(tmp_path):
    # Catches: a row with no conversation moved in silence, a session the person never opened, a number that is lost.
    async def body():
        rig = Rig(tmp_path, [entry(MID), entry("000000b7", pid=4343), entry(LOW), interactive(sessionId=None, pid=5353)],
                  claim=rules.claimed)                                       # the real policy: none own yet
        await rig.sessions.load_record(); await rig.sessions.poll_once()
        await rig.sessions.record.mark([rig.row(MID), rig.row(LOW), rig.row("pid:5353")])  # three of them own
        await rig.sessions.poll_once()
        said = [await move(rig, "pid:5353", after=MID), await move(rig, "000000b7", after=MID),
                await move(rig, MID, after="000000b7")]                      # the moved one, the neighbour
        said.append(await move(rig, MID, after="pid:5353"))                  # a `pid:` row may be the neighbour
        shown = drawn(rig)
        record = rig.sessions.record                                         # LOW own by its key, not merged yet
        record._record = replace(record._record, pending=record._record.pending | {LOW},
                                 entries={k: e for k, e in record._record.entries.items() if k != sid(LOW)})
        said += [await move(rig, LOW, before=MID), await move(rig, MID, before=LOW)]  # the moved one, the neighbour
        return said, shown
    said, rows = asyncio.run(body())
    outside = "made-up text 000000b7 runs outside the app: `adopt` it first, or open it from the new-session panel"
    assert said[0]["error"] == ("move: pid:5353 names no conversation (a row known by its process only): nothing was "
                                "moved")
    assert said[1]["error"] == outside and said[2]["error"] == outside
    at = [key.rstrip("+") for key in rows]                                   # the three own rows, in order
    assert said[3]["ok"] is True and at.index(MID) == at.index("pid:5353") + 1  # right under it
    late = f"move: {LOW} has no entry in the app's record yet (its conversation was listed a moment ago): nothing was " \
           "moved; try again"                                                # its number would be lost
    assert said[4] == {"ok": False, "error": late} and sorted(at) == sorted(["pid:5353", MID, LOW])
    assert said[5]["ok"] is True                                             # as a neighbour it may stand: nothing to keep


def test_a_backend_with_no_record_says_so(tmp_path):
    # Catches: a move answered as done that nothing keeps.
    async def body():
        rig = await three(tmp_path)
        rig.sessions._polls[""].record = None                                # built with no `Recorder`
        return await move(rig, LOW, before=TOP), await rig.table.call("move", {"newest": True}, PAGE_CALLER)
    words = {"ok": False, "error": "move: this backend keeps no record of sessions: nothing was done"}
    assert asyncio.run(body()) == (words, words)


def test_the_filter_s_rows_follow_a_move_at_once(tmp_path):
    # Catches: the filter's results left in the old order until the next read of the list.
    async def body():
        rig = await three(tmp_path)
        await rig.table.call("filter", {"text": "made-up"}, PAGE_CALLER)     # every row matches
        await move(rig, LOW, before=TOP)
        return rig.hub.state()["search"]["keys"]
    assert asyncio.run(body()) == [LOW, TOP, MID]


def test_an_outside_caller_may_move_and_is_held_by_the_quiet_period(tmp_path):
    # Catches: a move closed to callers (unlike `pin`), or one that moves the list under the person's keys.
    async def body():
        rig = await three(tmp_path)
        free = await move(rig, LOW, OUTSIDE, before=TOP)                     # no key pressed yet
        page = rig.terminal.join(Sink())                                     # one page
        rig.terminal.report(page, "input", False)                            # the person pressed a key
        return free["ok"], await move(rig, MID, OUTSIDE, before=LOW), drawn(rig)
    assert asyncio.run(body()) == (True, {"ok": False, "error": "the person is at the keys of HAIDES now: try again in a few seconds"},
                                   [LOW + "+", TOP, MID])


def test_an_order_that_cannot_be_read_is_said_once_and_the_list_is_there(tmp_path):
    # Catches: a damaged `order.json` passed over in silence, or one that empties the list.
    async def body():
        rig = await three(tmp_path)
        two = Rig(tmp_path / "2", [entry(TOP), entry(MID), entry(LOW)])
        kept = rig.adapters.record.record                                    # the record, whole

        async def read(stamp):
            """The record, and why its order gave nothing."""
            return RecordRead(kept, None, order_problem="/made-up/order.json: cannot be read: made-up")
        two.adapters.record.read = read
        await two.sessions.load_record(); await two.sessions.poll_once()
        return drawn(two), [e for e in two.log.events if e[0] == "order.unreadable"]
    rows, said = asyncio.run(body())
    assert rows == [TOP, MID, LOW] and len(said) == 1 and "/made-up/order.json" in str(said[0])


async def acts(tmp_path, seed: int) -> None:
    """Sixty acts chosen at random through the table, each checked against a plain list handled by hand: moves (most),
    pins, new sessions, hides, reads, and a restart of the app over the same record."""
    rng, count = random.Random(seed), 4                                      # fixed; the sessions started so far
    listed = [entry(f"{n:08x}", startedAt=1794508000000 + n) for n in range(1, 5)]  # a millisecond apart: little room
    rig = Rig(tmp_path / "0", listed)
    await rig.sessions.load_record(); await rig.sessions.poll_once()
    pinned, others = [], [f"{n:08x}" for n in (4, 3, 2, 1)]                  # by hand: newest first
    for i in range(60):
        await rig.clock.advance(1)                                           # a second passes
        act, keys = rng.choice(("move",) * 5 + ("pin", "new", "hide", "read", "restart")), [*pinned, *others]
        if act == "new" or len(keys) < 3:                                    # started now: on top of the others
            count += 1; listed = [*listed, entry(f"{count:08x}", startedAt=1794508000000 + count)]
            rig.cli.entries = listed; others.insert(0, f"{count:08x}")
            await rig.sessions.poll_once()
        elif act == "read":                                                  # nothing changes
            await rig.sessions.poll_once()
        elif act == "restart":                                               # the same files, a new process
            kept, rig = rig, Rig(tmp_path / str(i + 1), listed)
            rig.adapters.record.record = kept.adapters.record.record
            await rig.clock.advance(i + 1)                                   # the wall clock goes on over a restart
            await rig.sessions.load_record(); await rig.sessions.poll_once()
        elif act == "hide":                                                  # out of the list, and gone from Claude Code
            key = rng.choice(keys); assert (await rig.table.call("hide", {"session": key}, PAGE_CALLER))["ok"]
            listed = [e for e in listed if e["id"] != key]; rig.cli.entries = listed
            (pinned if key in pinned else others).remove(key); await rig.sessions.poll_once()
        elif act == "pin":                                                   # one pinned: on top
            key = rng.choice(others) if others else keys[0]
            assert (await rig.table.call("pin", {"session": key, "pinned": True}, PAGE_CALLER))["ok"]
            (pinned if key in pinned else others).remove(key); pinned.insert(0, key)
        else:                                                                # beside another
            key, near = rng.sample(keys, 2)
            side, to = rng.choice(("before", "after")), rng.choice((None, True, False))
            answer = await move(rig, key, **{side: near}, **({} if to is None else {"pinned": to}))
            assert answer["ok"], answer
            to = near in pinned if to is None else to
            (pinned if key in pinned else others).remove(key)
            group = pinned if to else others
            group.insert(group.index(near) + (side == "after") if near in group else (len(group) if to else 0), key)
            assert answer["result"]["place"] == [*pinned, *others].index(key) + 1
        assert [k.rstrip("+") for k in drawn(rig)] == [k + "*" for k in pinned] + others, (seed, i, act)


@pytest.mark.parametrize("seed", range(6))
def test_acts_at_random_and_restarts_keep_the_order_of_a_plain_list(tmp_path, seed):
    # Catches: a number lost on the way to the file and back, or a read, a hide or a restart that moves another row.
    asyncio.run(acts(tmp_path, seed))

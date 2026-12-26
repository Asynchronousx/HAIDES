"""`move` with two sources' lists side by side (`tests/usecases/two_rig`): one order over both, each number in the record
of its own source (the app's own wiring gives each a file), a read of either list that moves nothing, a source not read
yet whose rows come back where they were. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # an entry with no number

from ade.adapters.record_store import RecordRead                             # a read whose order is damaged
from ade.usecases.commands.table import PAGE_CALLER                          # the page
from tests.fakes.record_store import FakeRecordStore                         # the two files
from tests.usecases.rig import Rig                                           # the real wiring over the fakes
from tests.usecases.two_rig import A, B, OTHER, beside, drawn, entry, its, read, there  # the two lists

C, D, E = "0000000c", "0000000d", "0000000e"                                 # three more short ids
SID_A, SID_B = (f"00000000-0000-4000-8000-0000000000{end}" for end in ("0a", "0b"))  # the conversations of A and B
T = 1794508000000                                                            # a made-up start (ms)
HERE = [entry(A, startedAt=T), entry(C, startedAt=T + 120000)]               # Claude Code's two
THERE = there(B, startedAt=T + 60000), there(D, startedAt=T + 180000)        # the other's: all four a minute apart
NATURAL = [its(D), C, its(B), A]                                             # by their starts, newest first


def two(root, here=HERE, others=THERE, kept=None, recorded=True) -> Rig:
    """The app over both lists, nothing read yet: Claude Code's record over the file `kept`, the other's over the file of
    its own beside it (`FakeRecordStore.of`). `recorded` False: the other has no record, which no build does."""
    rig = Rig(root, list(here), record=kept)                                 # the default source
    if not recorded:                                                         # only here
        rig.sessions._recorder = lambda source: None                         # asked as it joins
    rig.other = beside(rig, *others)                                         # it joins
    return rig


def files() -> tuple[FakeRecordStore, FakeRecordStore]:
    """Two files of records, empty: Claude Code's, and the other source's beside it."""
    first = FakeRecordStore()                                                # `record.json`
    return first, first.of(OTHER)                                            # `record-made-up.json`


async def started(rig: Rig) -> Rig:
    """What each file keeps read, then both lists."""
    await rig.sessions.load_record(); await read(rig)
    return rig


async def move(rig: Rig, key: str, **args):
    """`move` of `key` from the page: the answer's result, or its words."""
    answer = await rig.table.call("move", {"session": key, **args}, PAGE_CALLER)
    return answer.get("result") or answer["error"]


def test_a_row_stands_between_the_other_s_and_a_read_of_either_list_moves_nothing(tmp_path):
    # Catches: an order kept a source at a time, or a row put back by the read of a list it is not of.
    async def case():
        rig = await started(two(tmp_path))
        seen = [drawn(rig), await move(rig, A, after=its(D)), drawn(rig)]    # between a row of each
        for key in (its(A), "", its(A)):                                     # each list read again
            await rig.sessions.poll_once(key); seen.append(drawn(rig))
        return seen, [row["key"] for row in rig.hub.state()["rows"] if row.get("placed")]
    seen, placed = asyncio.run(case())
    order = [its(D), A, C, its(B)]
    assert seen[0] == NATURAL and seen[1] == {"key": A, "place": 2, "of": 4, "pinned": False}
    assert seen[2:] == [order] * 4 and placed == [A]


def test_each_number_is_kept_by_the_record_of_its_own_source_and_read_again(tmp_path):
    # Catches: the other source's number lost with the app, or written under a key its own record does not know; the same
    # conversation in both sources moved as one.
    async def case():
        first, second = files()
        rig = await started(two(tmp_path / "1", others=(*THERE, there(A, startedAt=T - 60000)), kept=first))
        moves = [await move(rig, its(A), before=its(D)), await move(rig, A, before=C)]  # the two of one conversation
        kept = [{sid: e.place is not None for sid, e in store.record.entries.items()} for store in (first, second)]
        again = await started(two(tmp_path / "2", others=(*THERE, there(A, startedAt=T - 60000)), kept=first))
        return moves, drawn(rig), kept, drawn(again)
    moves, order, kept, after = asyncio.run(case())
    assert [m["place"] for m in moves] == [1, 3] and order == [its(A), its(D), A, C, its(B)] == after
    assert kept[0][SID_A] is True and sum(kept[0].values()) == 1             # Claude Code's A, in its own file
    assert kept[1][SID_A] is True and sum(kept[1].values()) == 1             # the other's A, in the other's


def test_a_source_not_read_yet_finds_its_rows_where_they_were(tmp_path):
    # Catches: a number dropped, or a row put elsewhere, because the other list is slow or cannot be read.
    async def case():
        first, _second = files()
        rig = await started(two(tmp_path / "1", kept=first))
        await move(rig, C, after=its(B))                                     # D B C A
        late = two(tmp_path / "2", kept=first)                               # a new start
        await late.sessions.load_record(); await late.sessions.poll_once()   # only Claude Code's list is read
        seen = [drawn(late)]
        await move(late, A, before=C); await move(late, A, after=C)          # its two rows swapped, and swapped back
        seen.append(drawn(late)); await late.sessions.poll_once(its(A))      # and now the other one
        return drawn(rig), seen, drawn(late)
    order, alone, late = asyncio.run(case())
    assert order == [its(D), its(B), C, A] == late and alone == [[C, A]] * 2


def test_no_room_between_two_gives_a_few_numbers_each_in_its_record_at_once(tmp_path):
    # Catches: one record changed and the other a moment later (a read between the two draws half of the move).
    async def case():
        (first, second), held = files(), asyncio.Event()
        rig = await started(two(tmp_path, here=[entry(A, startedAt=T), entry(C, startedAt=T + 9000)],
                                others=[there(B, startedAt=T)], kept=first))
        write = first.write
        async def slow(record):
            """The first file's write, held until the test lets it go."""
            await held.wait(); await write(record)
        first.write = slow
        asked = asyncio.get_running_loop().create_task(move(rig, C, after=A))  # A and B started together: no room
        await asyncio.sleep(0); await asyncio.sleep(0)                       # changed, its first file not written yet
        await rig.sessions.poll_once(its(B)); during = drawn(rig)            # a read of the other list meanwhile
        held.set(); answer = await asked
        kept = [sorted(sid[-2:] for sid, e in store.record.entries.items() if e.place is not None) for store in (first, second)]
        return answer, during, drawn(rig), kept
    answer, during, after, kept = asyncio.run(case())
    assert during == after == [A, C, its(B)] and answer["place"] == 2
    assert kept == [["0a", "0c"], ["0b"]]                                    # each file its own


def test_a_source_with_no_record_is_refused_in_words_and_nothing_changes(tmp_path):
    # Catches: a move answered as done that nothing keeps, of its own row or of one a gap needs a number for; «newest
    # first» that stops at such a source.
    async def case():
        rig = await started(two(tmp_path, here=[*HERE, entry(E, startedAt=T + 60000)], recorded=False))  # E and B: one start
        order = drawn(rig)
        seen = [await move(rig, its(B), before=C), await move(rig, A, after=E)]  # its own row; no room without its number
        same = drawn(rig) == order; await move(rig, A, before=C); placed = drawn(rig)
        back = await rig.table.call("move", {"newest": True}, PAGE_CALLER)
        return order, seen, same, placed, back["result"], drawn(rig)
    order, seen, same, placed, back, after = asyncio.run(case())
    assert order == [its(D), C, E, its(B), A] == after and same
    assert seen[0] == "move: this backend keeps no record of sessions: nothing was done"
    assert seen[1].startswith(f"move: {A} has no entry in the app's record yet")
    assert placed == [its(D), A, C, E, its(B)] and back == {"moved": 1}


def test_a_damaged_order_of_the_other_source_is_said_as_its_own_and_costs_no_other_row_its_place(tmp_path):
    # Catches: a line of the log that does not say whose order is lost; the first source's order gone with it.
    async def case():
        first, second = files()
        rig = await started(two(tmp_path / "1", kept=first))
        await move(rig, A, before=its(D)); await move(rig, its(B), before=A)  # B A D C: one of each moved
        moved, whole = drawn(rig), second.record

        async def read(stamp):
            """The other's record, its order damaged."""
            bare = {sid: replace(e, place=None) for sid, e in whole.entries.items()}  # no number
            return RecordRead(replace(whole, entries=bare), None, order_problem="/made-up/order-made-up.json: damaged")
        second.read = read
        again = await started(two(tmp_path / "2", kept=first))               # a new start
        return moved, drawn(again), [e for e in again.log.events if e[0].endswith("unreadable")]
    moved, order, said = asyncio.run(case())
    assert moved == [its(B), A, its(D), C] and order == [A, its(D), C, its(B)]  # B by its start; A where it was put
    assert said == [("order.unreadable", {"error": "/made-up/order-made-up.json: damaged", "name": "Made-up CLI"})], said


def test_every_session_of_both_goes_back_to_the_order_of_the_starts(tmp_path):
    # Catches: a way back that forgets one source's record, or its files.
    async def case():
        first, second = files()
        rig = await started(two(tmp_path, kept=first))
        await move(rig, A, before=its(D)); await move(rig, its(B), before=its(D))
        moved = drawn(rig); back = await rig.table.call("move", {"newest": True}, PAGE_CALLER)
        left = [e.place for store in (first, second) for e in store.record.entries.values()]
        return moved, back["result"], drawn(rig), left
    moved, back, order, left = asyncio.run(case())
    assert moved == [A, its(B), its(D), C] and back == {"moved": 2} and order == NATURAL and left == [None] * 4

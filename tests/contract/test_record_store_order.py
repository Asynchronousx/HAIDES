"""Contract of `adapters.record_store` for the order put by hand: a row's number is kept in `order.json` and read back
on its entry; `record.json` never holds it, byte for byte, so that the public build before it (0.1.0, whose own reader is
kept whole in `tests/fixtures/release-0.1.0`) reads the record as its own and leaves `order.json` alone; the file is
written only when a number changed, and there is none while nobody moved a row; one that cannot be read gives no number,
says why, and the record is whole; each source has its own. The same file keeps which sessions were started to have a
Git worktree of their own. Only inside `tmp_path`; every expected value is written out here.
"""
import asyncio                                                               # the store's methods are coroutines
import json                                                                  # the files' text
import os                                                                    # a disk that refuses
from dataclasses import replace                                              # an entry changed
from pathlib import Path                                                     # folders

import pytest                                                                # both sides, cases

from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.record_store import RecordRead, RecordStore                # under test
from ade.model.record import HIDDEN, OPEN, Entry, Record                     # what is kept
from tests.contract.release_0_1_0 import record_store                        # 0.1.0's own reader
from tests.contract.test_record_store_pin import UNPINNED, environ, path_of  # the bytes before the pin; the folders
from tests.fakes.record_store import FakeRecordStore                         # the same contract, in memory

S1, S2, S3 = (f"00000000-0000-4000-8000-0000000000{n}" for n in ("a1", "b2", "c3"))  # made-up conversations
STAMP, NUMBER = "20270115T080000Z", 1794508000000.5                          # the caller's stamp; a number between two
WORK = "claude@work"                                                         # the id of a second account


def order_of(root: Path) -> Path:
    """`order.json` under the test's data folder."""
    return path_of(root).with_name("order.json")                             # beside `record.json`


def one(place: "float | None" = None, **changed) -> Record:
    """The entry `UNPINNED` holds, with a number by hand (None: none), other fields as given."""
    entry = Entry(S1, "000000a1", 4242, "background", "made-up a", "my parser", "/home/user/project-1", 1, 2.0, OPEN)
    return Record("/made-up-config", {S1: replace(entry, place=place, **changed)})  # one own conversation


def beside(record: Record, session_id: str, place: "float | None") -> Record:
    """`record` with one more entry."""
    more = replace(record.entries[S1], session_id=session_id, place=place)   # the same row, another conversation
    return replace(record, entries={**record.entries, session_id: more})     # both


def real(root: Path) -> RecordStore:
    """A start of the app on the test's folders."""
    return RecordStore(Env(environ(root)))                                   # nothing of the person's


@pytest.mark.parametrize("side", ["real", "fake"])
@pytest.mark.parametrize("state", [OPEN, HIDDEN])
def test_a_number_by_hand_is_written_and_read_back(tmp_path, side, state):
    # Catches: the order lost at a restart of the app; a hidden session's lost (it would come back elsewhere).
    fake, kept = FakeRecordStore(), one(NUMBER, state=state, hidden_at=3.0 if state == HIDDEN else None)

    async def body():
        await (real(tmp_path) if side == "real" else fake).write(kept)       # a row was moved
        return await (real(tmp_path) if side == "real" else fake).read(STAMP)  # a new start
    assert asyncio.run(body()) == RecordRead(kept, None)
    if side == "real":                                                       # the file itself
        assert order_of(tmp_path).read_text(encoding="utf-8") == \
            f'{{\n "places": {{\n  "{S1}": {NUMBER}\n }},\n "version": 1\n}}\n'
        assert order_of(tmp_path).stat().st_mode & 0o777 == 0o600            # the person's only


def test_record_json_never_holds_the_number(tmp_path):
    # Catches: a key 0.1.0 does not know in the record (it sets the whole file aside: every session leaves the list).
    asyncio.run(real(tmp_path).write(one(NUMBER)))                           # a row was moved
    assert path_of(tmp_path).read_text(encoding="utf-8") == UNPINNED         # the bytes of a record nobody ordered


def test_the_sessions_of_a_worktree_are_kept_beside_the_record_too(tmp_path):
    # Catches: such a key in `record.json` (0.1 sets the whole file aside); a session that was to keep out of the folder
    # and edits in it, once the app was closed and opened again; a word about worktrees where nobody asked for one.
    kept = replace(one(), own_trees=frozenset({S1, "000000b2"}))             # one goes by its row: nothing said in it
    asyncio.run(real(tmp_path).write(kept))
    assert path_of(tmp_path).read_text(encoding="utf-8") == UNPINNED         # as if there were none
    assert json.loads(order_of(tmp_path).read_text(encoding="utf-8")) == {
        "version": 1, "places": {}, "own_trees": [S1, "000000b2"]}
    async def later():
        store = real(tmp_path)                                               # a new start
        assert await store.read(STAMP) == RecordRead(kept, None)
        await store.write(one())                                             # both are gone
    asyncio.run(later())
    assert json.loads(order_of(tmp_path).read_text(encoding="utf-8")) == {"version": 1, "places": {}}


def test_those_begun_outside_are_kept_there_as_well(tmp_path):
    # Catches: a session that is told a name which its shell does not find, once HAIDES was closed and opened again; a
    # word about it where there is none; a list that no build wrote, taken.
    kept = replace(one(), outside=frozenset({S1, "pid:7"}))
    asyncio.run(real(tmp_path).write(kept))
    assert path_of(tmp_path).read_text(encoding="utf-8") == UNPINNED         # as if there were none
    assert json.loads(order_of(tmp_path).read_text(encoding="utf-8")) == {"version": 1, "places": {}, "outside": [S1, "pid:7"]}
    assert asyncio.run(real(tmp_path).read(STAMP)) == RecordRead(kept, None)
    order_of(tmp_path).write_text('{"version": 1, "places": {}, "outside": [7]}', encoding="utf-8")
    read = asyncio.run(real(tmp_path).read(STAMP))
    assert read.record == one() and "outside holds a value" in read.order_problem


def test_the_public_build_reads_the_record_and_leaves_the_order_alone(tmp_path, monkeypatch):
    # Catches: going back to 0.1.0 with more lost than the order, or the order not found again after it.
    asyncio.run(real(tmp_path).write(one(NUMBER, pinned_at=1_800_000_000.0015)))  # moved, and moved among the pinned
    kept = order_of(tmp_path).read_bytes()                                   # the order
    before = record_store(monkeypatch)                                       # its own code, whole, as published

    async def public():
        store = before.RecordStore(Env(environ(tmp_path)))                   # a start of 0.1.0 on the same folder
        read = await store.read(STAMP)
        await store.write(replace(read.record, entries={**read.record.entries,  # it runs a while: a session more
                                  S2: replace(read.record.entries[S1], session_id=S2, pinned_at=None)}))
        return read
    read = asyncio.run(public())
    assert read.set_aside is None and read.record == one(pinned_at=1_800_000_000.0015)  # whole; only the order is not seen
    assert order_of(tmp_path).read_bytes() == kept                           # never touched
    again = asyncio.run(real(tmp_path).read(STAMP)).record                   # this build again
    assert (again.entries[S1].place, again.entries[S2].place) == (NUMBER, None)  # where it was put; the new one: nature


def test_there_is_no_file_until_a_row_is_moved_and_it_is_written_only_when_a_number_changes(tmp_path):
    # Catches: a file for a list nobody put in order; a second write to the disk at every save of the record.
    async def body():
        store, order = real(tmp_path), order_of(tmp_path)
        await store.read(STAMP); await store.write(one())                    # a first start, a session, no order
        assert not order.exists()
        await store.write(one(NUMBER)); first = order.stat().st_ino          # moved: a file
        await store.write(one(NUMBER, label="another name"))                 # another field of the entry
        assert order.stat().st_ino == first                                  # not written again
        await store.write(one(NUMBER + 1))                                   # moved again
        assert order.stat().st_ino != first and json.loads(order.read_text(encoding="utf-8"))["places"] == {S1: NUMBER + 1}
        await store.write(one())                                             # back at its own start's place
        assert json.loads(order.read_text(encoding="utf-8"))["places"] == {}
    asyncio.run(body())


def test_a_number_whose_conversation_left_goes_at_the_next_change_and_not_before(tmp_path):
    # Catches: numbers of forgotten sessions kept for ever; or an order thrown away because the record was set aside.
    asyncio.run(real(tmp_path).write(beside(one(NUMBER), S2, NUMBER + 1)))   # two rows moved
    kept = order_of(tmp_path).read_bytes()
    path_of(tmp_path).write_text(UNPINNED, encoding="utf-8")                 # the second left the record (in 0.1.0)

    async def body():
        store = real(tmp_path)
        read = await store.read(STAMP)
        assert read == RecordRead(one(NUMBER), None)                         # its number belongs to nobody
        await store.write(read.record); assert order_of(tmp_path).read_bytes() == kept  # nothing changed: as it was
        await store.write(beside(read.record, S3, NUMBER + 2))               # another row moved
    asyncio.run(body())
    assert json.loads(order_of(tmp_path).read_text(encoding="utf-8"))["places"] == {S1: NUMBER, S3: NUMBER + 2}


@pytest.mark.parametrize("text, why", [
    ("{", "cannot be read"), ("\xff", "cannot be read"), ("[" * 100_000, "cannot be read"), ("[]", "is expected"),
    ('{"version": 2, "places": {}}', "is expected"), ('{"version": true, "places": {}}', "is expected"),
    ('{"places": {}}', "is expected"), ('{"version": 1, "places": []}', "is expected"),
    ('{"version": 1, "places": {"a": "1"}}', "not a number"), ('{"version": 1, "places": {"a": true}}', "not a number"),
    ('{"version": 1, "places": {"a": NaN}}', "not a number"), ('{"version": 1, "places": {"": 1}}', "not a number"),
    ('{"version": 1, "places": {"a": 1' + "0" * 400 + "}}", "not a number"),
    ('{"version": 1, "places": {"a": 1' + "0" * 5000 + "}}", "cannot be read"),
    ('{"version": 1, "places": {}, "own_trees": {"a": 1}}', "not a name"),
    ('{"version": 1, "places": {"a": 1}, "own_trees": [1]}', "not a name"),
    ('{"version": 1, "places": {"a": 1}, "own_trees": [""]}', "not a name"),
    ('{"version": 1, "places": {}, "came_with": {"a": ["b"]}}', "not a conversation and its file"),
    ('{"version": 1, "places": {}, "came_with": {"a": ["b", 1]}}', "not a conversation and its file"),
    ('{"version": 1, "places": {}}' + " " * 1024 * 1024, "is expected")])
def test_a_file_that_cannot_be_read_gives_no_number_says_why_and_costs_no_session(tmp_path, text, why):
    # Catches: a damaged order that stops the start, empties the list, or is taken as an order.
    asyncio.run(real(tmp_path).write(one()))                                 # a record
    order_of(tmp_path).write_bytes(text.encode("latin-1"))                   # and a damaged order beside it
    read = asyncio.run(real(tmp_path).read(STAMP))
    assert read.record == one() and read.set_aside is None                   # every session is there
    assert read.order_problem.startswith(f"{order_of(tmp_path)}: ") and why in read.order_problem  # named, with why

    async def moved():
        store = real(tmp_path)
        await store.read(STAMP); await store.write(one(label="another"))     # nothing moved: let be
        assert order_of(tmp_path).read_bytes() == text.encode("latin-1")
        await store.write(one(NUMBER))                                       # the first move writes it whole
    asyncio.run(moved())
    assert asyncio.run(real(tmp_path).read(STAMP)) == RecordRead(one(NUMBER), None)


def test_each_source_s_order_is_in_a_file_of_its_own_and_a_damaged_one_costs_that_order_alone(tmp_path):
    # Catches: a second account's numbers written over the first one's (they may hold the same conversation); one damaged
    # order that loses both.
    async def body():
        await real(tmp_path).write(one(NUMBER))                              # moved in the one
        await real(tmp_path).of(WORK).write(one(NUMBER + 1))                 # and the same conversation in the other
        files = {path.name for path in path_of(tmp_path).parent.iterdir()}
        read = [(await real(tmp_path).of(source).read(STAMP)).record for source in ("", WORK)]
        order_of(tmp_path).with_name(f"order-{WORK}.json").write_text("{", encoding="utf-8")  # half of a file
        return files, read, [await real(tmp_path).of(source).read(STAMP) for source in ("", WORK)]
    files, read, after = asyncio.run(body())
    assert files == {"record.json", "record.json.whole", "order.json",
                     f"record-{WORK}.json", f"record-{WORK}.json.whole", f"order-{WORK}.json"}
    assert read == [one(NUMBER), one(NUMBER + 1)]                            # each its own
    assert after[0] == RecordRead(one(NUMBER), None)                         # the first as it was
    assert after[1].record == one() and f"order-{WORK}.json: " in after[1].order_problem  # its rows by their starts; said


def test_a_disk_that_refuses_the_order_is_said_and_asked_again(tmp_path, monkeypatch):
    # Catches: an order taken as written when it was not (the next write would skip it: lost at a restart).
    replace_, refused = os.replace, []

    def full(source, target):                                                # the disk refuses one of the two files
        if str(target).endswith("order.json") and not refused:
            refused.append(target); raise OSError(28, "No space left on device")
        return replace_(source, target)

    async def body():
        store = real(tmp_path)
        await store.read(STAMP)
        with pytest.raises(OSError, match="No space left"):                  # the caller logs it, and is due again
            await store.write(one(NUMBER))
        assert path_of(tmp_path).exists() and not list(tmp_path.rglob("*.tmp"))  # the record is kept; nothing left over
        await store.write(one(NUMBER))                                       # the next due write
    monkeypatch.setattr(os, "replace", full)
    asyncio.run(body())
    assert asyncio.run(real(tmp_path).read(STAMP)).record == one(NUMBER)


@pytest.mark.parametrize("moved", ({"went": WORK, "state": HIDDEN, "hidden_at": 3.0}, {"came": True}), ids=("left", "came"))
def test_where_a_conversation_went_on_is_there_at_the_next_start(tmp_path, moved):
    # Catches: a second row, or a second History entry, of one conversation after a restart of the app; and one that
    # came and reads as a question nobody asked.
    async def body():
        await real(tmp_path).write(one(**moved))                             # it moved
        kept = [name for name in ("order.json", "away.json") if order_of(tmp_path).with_name(name).exists()]
        return kept, (await real(tmp_path).read(STAMP)).record.entries[S1]
    kept, entry = asyncio.run(body())
    assert (entry.went, entry.came) == (moved.get("went"), moved.get("came", False))
    assert kept == (["away.json"] if "went" in moved else ["order.json"])   # one that went: in no file 0.1 reads

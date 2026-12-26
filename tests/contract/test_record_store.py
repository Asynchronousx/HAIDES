"""Contract of `adapters.record_store`: `record.json` beside `seen.json`, only inside `tmp_path` with the
app's folders pointed there; the fake answers the same reads and writes in memory. A file that cannot be read is set
aside under the stamp the caller gives, never overwritten. Every expected value is written out here.
"""
import asyncio                                                               # the store's methods are coroutines
import json                                                                  # the file's text
import os                                                                    # a file's mode
import stat                                                                  # the mode's bits
from pathlib import Path                                                     # folders

import pytest                                                                # both sides; cases

from ade.adapters import record_store                                        # the module, for its write
from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.record_store import RecordRead, RecordStore                # under test
from ade.model.record import HIDDEN, LOST, OPEN, Entry, Record               # what is kept
from tests.fakes.record_store import FakeRecordStore                         # the same contract, in memory

S1, S2 = "00000000-0000-4000-8000-0000000000a1", "00000000-0000-4000-8000-0000000000b2"  # made-up conversations
STAMP = "20270115T080000Z"                                                   # the caller's stamp
EMPTY = Record(None, {})                                                     # a first start's record


def environ(root: Path) -> dict[str, str]:
    """The app's folders under the test's own folder; nothing of the person's."""
    return {"HOME": str(root / "home"), "XDG_CONFIG_HOME": str(root / "config"), "XDG_DATA_HOME": str(root / "data")}


def files_under(root: Path) -> list[str]:
    """Every file under `root`, relative, sorted (hidden temporary files included)."""
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file())


def sample() -> Record:
    """Two entries of every kind of value."""
    return Record("/made-up-config", {
        S1: Entry(S1, "000000a1", 4242, "background", "made-up a", None, "/home/user/project-1", 1794508000001,
                  1800000000.5, OPEN, None),
        S2: Entry(S2, None, None, "interactive", None, "my label", "/home/user/project-2", 1794508000002,
                  1800000001.0, HIDDEN, 1800000002.25)})


@pytest.mark.parametrize("side", ["real", "fake"])
def test_what_is_written_is_what_the_next_start_reads(tmp_path, side):
    # Catches: a record kept in memory only (every session forgotten at a restart), or a first start that fails
    # because no file was ever written.
    fake = FakeRecordStore()

    def store():                                                             # a new start over the same folders
        return RecordStore(Env(environ(tmp_path))) if side == "real" else fake

    async def body():
        first = await store().read(STAMP)                                    # a first start: no file
        await store().write(sample())                                        # every field
        second = await store().read(STAMP)                                   # read back
        await store().write(Record("/made-up-config", {S1: replace_state(sample().entries[S1], LOST)}))  # whole
        return first, second, await store().read(STAMP)
    first, second, third = asyncio.run(body())
    assert first == RecordRead(EMPTY, None) and second == RecordRead(sample(), None)
    assert third == RecordRead(Record("/made-up-config", {S1: replace_state(sample().entries[S1], LOST)}), None)


def replace_state(entry: Entry, state: str) -> Entry:
    """An entry in another state."""
    return Entry(**{**entry.__dict__, "state": state})                       # a copy


def test_the_file_is_private_whole_and_beside_seen_json(tmp_path):
    # Catches: a file other users can read, a temporary file left behind, or the file written elsewhere.
    asyncio.run(RecordStore(Env(environ(tmp_path))).write(sample()))
    path = tmp_path / "data" / "haides" / "record.json"
    assert files_under(tmp_path) == ["data/haides/record.json", "data/haides/record.json.whole"]  # no temporary name left
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o600                      # the person's only
    assert stat.S_IMODE(os.stat(path.with_name("record.json.whole")).st_mode) == 0o600  # its copy too
    assert stat.S_IMODE(os.stat(path.parent).st_mode) == 0o700              # its folder too
    data = json.loads(path.read_text(encoding="utf-8"))                      # the shape
    assert data == {"version": 2, "folder": "/made-up-config", "pending": [], "bring_over": False, "entries": {
        S1: {"id": "000000a1", "pid": 4242, "kind": "background", "name": "made-up a", "label": None,
             "cwd": "/home/user/project-1", "first_started_at": 1794508000001, "last_listed": 1800000000.5,
             "state": "open", "hidden_at": None},
        S2: {"id": None, "pid": None, "kind": "interactive", "name": None, "label": "my label",
             "cwd": "/home/user/project-2", "first_started_at": 1794508000002, "last_listed": 1800000001.0,
             "state": "hidden", "hidden_at": 1800000002.25}}}


def test_a_failed_write_leaves_no_temporary_file_and_the_old_file_whole(tmp_path, monkeypatch):
    # Catches: a half-written record (every entry lost at the next start) or a temporary file left in the folder.
    store = RecordStore(Env(environ(tmp_path)))                              # the real store
    asyncio.run(store.write(sample()))                                       # a good file first
    before = (tmp_path / "data" / "haides" / "record.json").read_text(encoding="utf-8")

    def refuse(fd):                                                          # the disk refuses at the flush
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(record_store.os, "fsync", refuse)                    # the store's own `os`
    with pytest.raises(OSError):                                             # raised as it is
        asyncio.run(store.write(Record("/made-up-config", {})))
    assert files_under(tmp_path) == ["data/haides/record.json", "data/haides/record.json.whole"]  # no temporary name left
    assert (tmp_path / "data" / "haides" / "record.json").read_text(encoding="utf-8") == before  # whole


@pytest.mark.parametrize("text", ["", "{", '{"version": 2}', "\x00\x00"])
def test_a_damaged_file_is_set_aside_and_its_last_whole_copy_takes_its_place(tmp_path, text):
    # Catches: every session of the list lost to a file that was cut short; a copy read but not put back, so that a start
    # that writes nothing leaves the next one with none.
    async def body():
        await RecordStore(Env(environ(tmp_path))).write(sample())            # one whole write
        path.write_text(text, encoding="utf-8")                              # then the damage
        first = await RecordStore(Env(environ(tmp_path))).read(STAMP)        # a start, which writes nothing
        return first, await RecordStore(Env(environ(tmp_path))).read(STAMP)  # and the next
    path = tmp_path / "data" / "haides" / "record.json"
    first, second = asyncio.run(body())
    assert (first.record, first.whole) == (sample(), True)                   # nothing of the list is missing
    assert first.set_aside.startswith(f"record.json.unreadable-{STAMP}: ")   # said, with the file's new name
    assert path.with_name(f"record.json.unreadable-{STAMP}").read_text(encoding="utf-8") == text  # as found
    assert (second.record, second.set_aside, second.whole) == (sample(), None, False)  # a file like any other


def test_a_copy_that_is_damaged_too_gives_an_empty_record_and_is_left_alone(tmp_path):
    # Catches: a start ended by the second damaged file, or a copy believed without the check of the file itself.
    async def body():
        await RecordStore(Env(environ(tmp_path))).write(sample())
        for name in ("record.json", "record.json.whole"):
            (tmp_path / "data" / "haides" / name).write_text("{", encoding="utf-8")
        return await RecordStore(Env(environ(tmp_path))).read(STAMP)
    read = asyncio.run(body())
    assert (read.record, read.whole) == (EMPTY, False) and read.set_aside is not None
    assert files_under(tmp_path) == [f"data/haides/record.json.{end}" for end in (f"unreadable-{STAMP}", "whole")]


GOOD_ENTRY = {"id": None, "pid": None, "kind": "interactive", "name": None, "label": None, "cwd": "/home/user/p",
              "first_started_at": 1, "last_listed": 2.0, "state": "lost", "hidden_at": None}


@pytest.mark.parametrize("text", [
    "{not json", "[]", '{"version": 3, "folder": null, "entries": {}, "pending": [], "bring_over": false}',
    '{"version": 1, "folder": null}',
    '{"version": 1, "folder": 3, "entries": {}}', '{"version": 1, "folder": null, "entries": []}',
    json.dumps({"version": 1, "folder": None, "entries": {S1: {**GOOD_ENTRY, "state": "asleep"}}}),
    json.dumps({"version": 1, "folder": None, "entries": {S1: {**GOOD_ENTRY, "pid": "4242"}}}),
    json.dumps({"version": 1, "folder": None, "entries": {S1: {**GOOD_ENTRY, "first_started_at": True}}}),
    json.dumps({"version": 1, "folder": None, "entries": {S1: {**GOOD_ENTRY, "kind": "remote"}}}),
    json.dumps({"version": 1, "folder": None, "entries": {S1: {k: v for k, v in GOOD_ENTRY.items() if k != "cwd"}}}),
    json.dumps({"version": 1, "folder": None, "entries": {"": GOOD_ENTRY}}),
    b"\xff\xfe not utf-8",
], ids=["not-json", "a-list", "another-version", "no-entries", "folder", "entries-list", "state", "pid", "bool-start",
        "kind", "no-cwd", "empty-id", "not-utf8"])
def test_an_unreadable_file_is_set_aside_under_the_stamp_given_and_an_empty_record_is_read(tmp_path, text):
    # Catches: a damaged record overwritten (every entry lost for good), refused at start (the app does not start),
    # or renamed with an instant the store read from a clock of its own.
    path = tmp_path / "data" / "haides" / "record.json"
    path.parent.mkdir(parents=True)
    path.write_bytes(text if isinstance(text, bytes) else text.encode("utf-8"))
    read = asyncio.run(RecordStore(Env(environ(tmp_path))).read(STAMP))
    assert read.record == EMPTY and read.set_aside is not None and "record.json.unreadable-" + STAMP in read.set_aside
    assert files_under(tmp_path) == [f"data/haides/record.json.unreadable-{STAMP}"]  # renamed, not overwritten


def test_the_fake_sets_aside_and_refuses_as_the_real_store_does():
    # Catches: a fake that cannot make the use case meet an unreadable file or a disk that refuses.
    fake = FakeRecordStore()                                                 # in memory
    fake.unreadable = "made-up damage"                                       # the test damages it
    read = asyncio.run(fake.read(STAMP))                                     # set aside, as the real one does
    fake.unwritable = "No space left on device"                              # the disk refuses
    with pytest.raises(OSError):                                             # as the system raises
        asyncio.run(fake.write(sample()))
    assert read.record == EMPTY and read.set_aside == f"record.json.unreadable-{STAMP}: made-up damage"
    assert fake.aside == [STAMP] and fake.unreadable is None and fake.writes == []

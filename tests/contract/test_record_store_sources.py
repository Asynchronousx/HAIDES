"""Contract of `adapters.record_store` for more than one source: each has a file of its own in the same folder, the
default one's named as it always was; one that is damaged is set aside alone; and the public build before this one
(0.1.0, whose own reader is kept whole in `tests/fixtures/release-0.1.0`) reads its record in that folder as its own and
leaves everything else there alone. Only inside `tmp_path`; every expected value is written out here.
"""
import asyncio                                                               # the store's methods are coroutines
import json                                                                  # a file's text
from pathlib import Path                                                     # folders

import pytest                                                                # both sides; the two damaged in turn

from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.record_store import RecordRead, RecordStore                # under test
from ade.adapters.sources_store import SourcesStore                          # the list of the added ones
from ade.model.record import HIDDEN, OPEN, Entry, Record                     # what is kept
from ade.model.source_list import AddedSource                                # one added source
from tests.contract.release_0_1_0 import record_store                        # 0.1.0's own reader
from tests.contract.test_record_store_pin import UNPINNED, environ, path_of  # the default one's bytes; the folders
from tests.fakes.record_store import FakeRecordStore                         # the same contract, in memory

S1, STAMP = "00000000-0000-4000-8000-0000000000a1", "20270115T080000Z"      # a conversation; the caller's stamp
WORK = "claude@work"                                                         # the id of a second account
ENTRY = Entry(S1, "000000a1", 4242, "background", "made-up a", "my parser", "/home/user/project-1", 1, 2.0, OPEN)
HERE = Record("/made-up-config", {S1: ENTRY})                                # what `UNPINNED` holds
COPIED = Entry(S1, "000000a1", None, "background", "made-up a", None, "/home/user/project-1", 1, 2.0, HIDDEN, 3.0)
THERE = Record("/made-up-work", {S1: COPIED}, frozenset({"pid:777"}))        # the same conversation, hidden there


def real(root: Path) -> RecordStore:
    """A start of the app on the test's folders."""
    return RecordStore(Env(environ(root)))                                   # nothing of the person's


def kept(root: Path) -> "dict[str, bytes]":
    """Every file of the data folder, by its name."""
    return {path.name: path.read_bytes() for path in path_of(root).parent.iterdir()}  # as they are on disk


@pytest.mark.parametrize("side", ["real", "fake"])
def test_each_source_reads_what_it_wrote(tmp_path, side):
    # Catches: one record for two sources (a conversation both hold hidden for both), or another's lost at a restart.
    fake = FakeRecordStore()

    def start():                                                             # a new start over the same folder
        return real(tmp_path) if side == "real" else fake

    async def body():
        await start().write(HERE)
        nothing = await start().of(WORK).read(STAMP)                         # none was written yet
        await start().of(WORK).write(THERE)
        return nothing, [await store.read(STAMP) for store in (start(), start().of(""), start().of(WORK))]
    nothing, read = asyncio.run(body())
    assert nothing == RecordRead(Record(None, {}), None)                     # a first start for it
    assert read == [RecordRead(HERE, None), RecordRead(HERE, None), RecordRead(THERE, None)]


def test_the_default_one_keeps_its_file_and_its_bytes(tmp_path):
    # Catches: `record.json` renamed or written otherwise once a second source is there (no session after the update).
    async def body():
        await real(tmp_path).of(WORK).write(THERE)
        await real(tmp_path).write(HERE)
        await real(tmp_path).of(WORK).write(THERE)
    asyncio.run(body())
    assert sorted(kept(tmp_path)) == ["record-claude@work.json", "record-claude@work.json.whole",
                                      "record.json", "record.json.whole"]    # one each and its copy, nothing else
    assert path_of(tmp_path).read_text(encoding="utf-8") == UNPINNED         # as the build before wrote it
    other = path_of(tmp_path).with_name("record-claude@work.json")
    assert other.stat().st_mode & 0o777 == 0o600                             # as private
    assert json.loads(other.read_text(encoding="utf-8"))["pending"] == ["pid:777"]  # its own keys: its name says whose


@pytest.mark.parametrize("damaged, whole", [("record.json", WORK), ("record-claude@work.json", "")])
def test_a_damaged_file_costs_its_own_source_alone(tmp_path, damaged, whole):
    # Catches: one file that cannot be read emptying the list of every source; or taking another's copy.
    async def body():
        await real(tmp_path).write(HERE)
        await real(tmp_path).of(WORK).write(THERE)
        path_of(tmp_path).with_name(damaged).write_text("{", encoding="utf-8")  # half of a file
        before = kept(tmp_path)
        read = {source: await real(tmp_path).of(source).read(STAMP) for source in ("", WORK)}
        return before, read
    before, read = asyncio.run(body())
    lost = read.pop("" if whole else WORK)
    assert lost.record == (HERE if whole else THERE) and lost.whole and lost.set_aside.startswith(f"{damaged}.unreadable-{STAMP}: ")  # named
    assert read == {whole: RecordRead(THERE if whole else HERE, None)}       # the other as it was
    before[f"{damaged}.unreadable-{STAMP}"] = before[damaged]                # renamed, its bytes kept
    before[damaged] = before[f"{damaged}.whole"]                             # its copy in its place
    assert kept(tmp_path) == before                                          # and nothing else touched


def test_the_public_build_reads_its_record_and_leaves_the_rest_alone(tmp_path, monkeypatch):
    # Catches: going back to 0.1.0 with its own list set aside as unreadable, or with an account's list gone after it.
    async def written():
        await real(tmp_path).write(HERE)
        await real(tmp_path).of(WORK).write(THERE)
        await SourcesStore(Env(environ(tmp_path))).write([AddedSource(WORK, "claude", "work", "/home/user/.work")])
    asyncio.run(written())
    before = kept(tmp_path)
    old = record_store(monkeypatch).RecordStore(Env(environ(tmp_path)))      # a start of 0.1.0 on this folder

    async def back():
        read = await old.read(STAMP)
        await old.write(read.record)                                         # as it writes it, a poll later
        return read
    read = asyncio.run(back())
    assert (read.record, read.set_aside, read.v1_copy) == (HERE, None, None)  # its own, whole
    assert kept(tmp_path) == before and sorted(before) == [
        "record-claude@work.json", "record-claude@work.json.whole", "record.json", "record.json.whole", "sources.json"]

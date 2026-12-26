"""Contract of `adapters.carry_file`: `carry.json`, the move of a session under way, only inside `tmp_path` with the app's
folders pointed there; the fake answers the same reads and writes in memory.
"""
import asyncio
import json
import stat
from dataclasses import replace

import pytest

from ade.adapters.carry_file import CarryFile                                # under test
from ade.adapters.env import Env
from ade.model.carry import Kept, Look, Under                                # what is kept
from tests.contract.test_record_store_pin import environ, path_of            # the folders
from tests.fakes.carry_file import FakeCarryFile                             # the same contract, in memory

BEGUN = Under("0000000a", "s-1", "claude@work", "/p/caff\u00e8", "/h/s-1.jsonl", True, 1_800_000_000_123, "the bill",
              ("claude@work/0000000b",))
CAME = Under(*[getattr(BEGUN, name) for name in ("key", "conversation", "to", "folder", "file", "ran", "at", "name",
                                                 "known")], new="claude@work/0000000c", look=Look("the bill", 12.5, None, 1_700))
LATE = replace(BEGUN, first="s-0", place="/r/caffe", sent=True, said="started 0000000c")


def file_of(root):
    """Where the file is."""
    return path_of(root).with_name("carry.json")


@pytest.fixture(params=["real", "fake"])
def store(request, tmp_path):
    """Both sides of the contract."""
    return CarryFile(Env(environ(tmp_path))) if request.param == "real" else FakeCarryFile()


@pytest.mark.parametrize("kept", [Kept(), Kept(BEGUN), Kept(CAME, (LATE,)), Kept(None, (LATE, BEGUN))])
def test_what_is_written_is_read_back_and_a_first_start_has_none(store, kept):
    # Catches: a field of a move lost on the way: the next start would then not know what to end.
    async def body():
        first = await store.read()
        await store.write(kept)
        return first, await store.read()
    assert asyncio.run(body()) == (Kept(), kept)


def test_the_file_is_private_whole_and_alone(tmp_path):
    # Catches: a file others can read, or a temporary one left behind.
    asyncio.run(CarryFile(Env(environ(tmp_path))).write(Kept(BEGUN)))
    path = file_of(tmp_path)
    assert json.loads(path.read_text())["under"]["conversation"] == "s-1"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600 and [p.name for p in path.parent.iterdir()] == ["carry.json"]


@pytest.mark.parametrize("text", ["", "{", "[]", "[" * 100_000, '{"version": 2, "under": null, "late": []}',
                                  '{"version": 1}', '{"version": 1, "under": {"key": "a"}, "late": []}',
                                  '{"version": 1, "under": null, "late": {"a": 1}}'])
def test_a_damaged_file_or_a_later_ones_says_nothing(tmp_path, text):
    # Catches: a start that fails on it.
    store = CarryFile(Env(environ(tmp_path)))
    asyncio.run(store.write(Kept(BEGUN)))
    file_of(tmp_path).write_text(text)
    assert asyncio.run(store.read()) == Kept()


def test_a_write_that_fails_is_raised_and_leaves_the_last_one(tmp_path, monkeypatch):
    # Catches: a move that goes on with nothing written, or half a file.
    store = CarryFile(Env(environ(tmp_path)))
    asyncio.run(store.write(Kept(BEGUN)))

    def full(*_):
        raise OSError(28, "No space left on device")
    monkeypatch.setattr("ade.adapters.carry_file.moved", full)
    with pytest.raises(OSError):
        asyncio.run(store.write(Kept(CAME)))
    assert asyncio.run(store.read()) == Kept(BEGUN)
    assert [p.name for p in file_of(tmp_path).parent.iterdir()] == ["carry.json"]

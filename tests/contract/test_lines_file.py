"""Contract of `adapters.lines_file`: `lines.json`, what a person has still to see, only inside `tmp_path`; the real one
and the one in memory."""
import asyncio
import json
import stat

import pytest

from ade.adapters.env import Env
from ade.adapters.lines_file import LinesFile
from tests.contract.test_record_store_pin import environ, path_of
from tests.fakes.lines_file import FakeLinesFile

LINES = {"claude@work/0000000b": "it stands in «plan»", "0000000a": "two versions"}


@pytest.fixture(params=["real", "fake"])
def store(request, tmp_path):
    """Both sides of the contract."""
    return LinesFile(Env(environ(tmp_path))) if request.param == "real" else FakeLinesFile()


def test_what_is_written_is_read_back_in_its_order(store):
    """A first start has none."""
    async def body():
        first = await store.read()
        await store.write(LINES)
        return first, list((await store.read()).items())
    assert asyncio.run(body()) == ({}, list(LINES.items()))


def test_the_file_is_private_and_alone(tmp_path):
    """Nobody else reads it, and nothing half made is left."""
    asyncio.run(LinesFile(Env(environ(tmp_path))).write(LINES))
    path = path_of(tmp_path).with_name("lines.json")
    assert stat.S_IMODE(path.stat().st_mode) == 0o600 and [one.name for one in path.parent.iterdir()] == ["lines.json"]


@pytest.mark.parametrize("text", ("", "{", "[]", "[" * 100_000, '{"version": 2, "lines": []}', '{"version": 1}',
                                  '{"version": 1, "lines": [["a"]]}', '{"version": 1, "lines": {"a": 1}}'))
def test_a_damaged_file_says_nothing(tmp_path, text):
    """And the start goes on."""
    store = LinesFile(Env(environ(tmp_path)))
    asyncio.run(store.write(LINES))
    path_of(tmp_path).with_name("lines.json").write_text(text)
    assert asyncio.run(store.read()) == {}


def test_a_value_of_another_kind_is_left_out(tmp_path):
    """The others count."""
    store = LinesFile(Env(environ(tmp_path)))
    asyncio.run(store.write(LINES))
    path_of(tmp_path).with_name("lines.json").write_text(json.dumps({"version": 1, "lines": [["a", 1], ["b", "x"]]}))
    assert asyncio.run(store.read()) == {"b": "x"}

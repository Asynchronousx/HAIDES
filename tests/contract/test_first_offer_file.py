"""Contract of `adapters.first_offer_file`: `first_offer.json`, only inside `tmp_path`. Would catch: a person who updates
from an earlier version asked as if they had just begun, an answer that is not kept, a damaged file that asks again.
"""
import asyncio                                                               # the adapter is async
import json                                                                  # what the file holds

import pytest                                                                # one case for each folder

from ade.adapters.first_offer_file import FirstOfferFile                     # under test
from ade.adapters.record_store import RecordStore                            # the app's list, really written
from ade.model.own import claimed                                            # the real rule
from tests.fakes.env import FakeEnv                                          # every folder inside the test's
from tests.usecases.rig import Rig, interactive                              # the whole app, for its first files


def data(tmp_path) -> "tuple[FirstOfferFile, object]":
    """The adapter, and the data folder it looks in (not made)."""
    env = FakeEnv(tmp_path)
    return FirstOfferFile(env), env.app_dirs().data


def test_a_first_start_is_new_and_what_is_written_is_read_again(tmp_path):
    # Catches: a first start taken for a later one because its folder is not there, or is there and empty; the window's
    # own folder, or a write cut short, taken for a file of the app's.
    file, folder = data(tmp_path)
    assert asyncio.run(file.read()) == "new"                                 # no folder at all
    (folder / "shell").mkdir(parents=True), (folder / "shell" / "window.json").write_text("{}")  # the window's own
    (folder / ".first_offer.json.abc.tmp").write_text("")                    # a write that a power cut ended
    assert asyncio.run(file.read()) == "new"
    for word in ("open", "over"):
        asyncio.run(file.write(word))
        assert asyncio.run(file.read()) == word                              # the next start's
        assert json.loads((folder / "first_offer.json").read_text()) == {"version": 1, "offer": word}
    assert sorted(one.name for one in folder.iterdir()) == [".first_offer.json.abc.tmp", "first_offer.json", "shell"]
    assert (folder / "first_offer.json").stat().st_mode & 0o777 == 0o600     # the person's alone


@pytest.mark.parametrize("name", ["record.json", "layout.json", "seen.json", "record.json.unreadable-20260101T000000Z"])
def test_the_folder_of_an_earlier_version_is_never_a_first_start(tmp_path, name):
    # Catches: somebody who comes from 0.1.1 asked for sessions they left out on purpose.
    file, folder = data(tmp_path)
    folder.mkdir(parents=True)
    (folder / name).write_text("{}")
    assert asyncio.run(file.read()) == "over"


def test_a_run_that_started_no_session_left_a_list_of_its_own_all_the_same(tmp_path):
    # Catches: somebody who only looked at 0.1.1 taken for new: a first read of the list writes the app's own, empty.
    file, folder = data(tmp_path)
    env = FakeEnv(tmp_path)

    async def body():
        rig = Rig(tmp_path / "app", [interactive()], claim=claimed, record=RecordStore(env))
        await rig.sessions.load_record()
        await rig.sessions.poll_once()
        return rig.hub.state()["rows"]
    assert asyncio.run(body()) == [] and (folder / "record.json").exists()
    assert asyncio.run(file.read()) == "over"


@pytest.mark.parametrize("text", ["", "[]", "{", '{"version": 1, "offer": 3}', "\udcff"])
def test_a_damaged_file_never_asks_again(tmp_path, text):
    # Catches: an answer forgotten because the disk spoiled it.
    file, folder = data(tmp_path)
    folder.mkdir(parents=True)
    (folder / "first_offer.json").write_bytes(text.encode("utf-8", "surrogateescape"))
    assert asyncio.run(file.read()) == "over"

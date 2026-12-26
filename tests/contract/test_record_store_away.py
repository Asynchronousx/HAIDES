"""A conversation that went on with another account is in a file of its own (`adapters/away_file`): the published builds
before this one read `record.json`, and would offer it in their History, to be started a second time."""
import asyncio                                                               # a store waits for the disk
import json                                                                  # the files
from dataclasses import replace                                              # an entry that went, or came back

import pytest                                                                # a disk that refuses

from ade.adapters import record_store                                        # its write, made to fail
from ade.adapters.env import Env                                             # where the files are
from ade.adapters.record_store import RecordStore                            # the store
from ade.model.record import HIDDEN, OPEN, Entry, Record                     # what it keeps
from tests.contract.release_0_1_0 import record_store as old_store           # 0.1.0's own reader

STAYS = Entry("one", "1", None, "background", "a", None, "/p", 1, 2.0, OPEN)
WENT = Entry("two", "2", None, "background", "b", "mine", "/p", 1, 2.0, HIDDEN, hidden_at=3.0, went="claude@work")
BACK = replace(WENT, went=None, state=OPEN, hidden_at=None)


def _store(tmp_path):
    """Over a folder of the test's own, with that folder."""
    env = Env({"HOME": str(tmp_path), "XDG_DATA_HOME": str(tmp_path / "data")})
    return RecordStore(env), env.app_dirs().data


def _run(work):
    """One call."""
    return asyncio.run(work)


def _record(*entries):
    """With these."""
    return Record("/c", {one.session_id: one for one in entries})


def _ids(path):
    """The conversations in a file."""
    return sorted(json.loads(path.read_text())["entries"])


def test_it_is_in_its_own_file_and_read_as_before(tmp_path):
    """There, and back again."""
    store, data = _store(tmp_path)
    _run(store.write(_record(STAYS, WENT)))
    assert _ids(data / "record.json") == ["one"] and _ids(data / "away.json") == ["two"]
    other = _store(tmp_path)[0]
    assert _run(other.read("x")).record.entries == {"one": STAYS, "two": WENT}
    _run(other.write(_record(STAYS, BACK)))
    assert _ids(data / "record.json") == ["one", "two"] and _ids(data / "away.json") == []
    assert _run(_store(tmp_path)[0].read("x")).record.entries["two"] == BACK


def test_the_published_build_does_not_know_of_it(tmp_path, monkeypatch):
    """0.1.0's own reader, kept whole: nothing of it to bring back."""
    store, data = _store(tmp_path)
    _run(store.write(_record(STAYS, WENT)))
    there = _run(old_store(monkeypatch).RecordStore(Env({"HOME": str(tmp_path), "XDG_DATA_HOME": str(data.parent)})).read("x"))
    assert there.set_aside is None and set(there.record.entries) == {"one"}


def test_a_record_that_no_conversation_left_has_no_such_file(tmp_path):
    """Nothing is written for nothing."""
    store, data = _store(tmp_path)
    _run(store.write(_record(STAYS)))
    assert not (data / "away.json").exists()


def test_what_an_earlier_build_wrote_in_the_record_goes_to_its_own_file_at_the_first_read(tmp_path):
    """Hidden there, and its account in `order.json`."""
    store, data = _store(tmp_path)
    _run(store.write(_record(STAYS, replace(WENT, went=None))))
    (data / "order.json").write_text(json.dumps({"version": 1, "places": {}, "went": {"two": "claude@work"}}))
    assert _run(_store(tmp_path)[0].read("x")).record.entries["two"] == WENT
    assert _ids(data / "record.json") == ["one"] and _ids(data / "away.json") == ["two"]
    assert "went" not in json.loads((data / "order.json").read_text())


def test_one_that_an_older_build_began_anew_meanwhile_is_still_away(tmp_path):
    """It wrote it in the record: both hold it, and its row stands where it went."""
    store, data = _store(tmp_path)
    _run(store.write(_record(STAYS, BACK)))
    text = (data / "record.json").read_text()
    _run(store.write(_record(STAYS, WENT)))
    (data / "record.json").write_text(text)
    assert _run(_store(tmp_path)[0].read("x")).record.entries["two"] == WENT


@pytest.mark.parametrize("first, then", ((BACK, WENT), (WENT, BACK)), ids=("it goes", "it comes back"))
@pytest.mark.parametrize("fails", (1, 2, 3))
def test_a_disk_that_refuses_at_any_step_loses_none(tmp_path, monkeypatch, first, then, fails):
    """As it was, or as it is to be: never neither."""
    store, _ = _store(tmp_path)
    _run(store.write(_record(STAYS, first)))
    count, real = [0], record_store._write

    def write(path, text):
        """The nth write is refused."""
        count[0] += 1
        if count[0] == fails:
            raise OSError(28, "full")
        real(path, text)
    monkeypatch.setattr(record_store, "_write", write)
    try:
        _run(store.write(_record(STAYS, then)))
    except OSError:
        pass
    monkeypatch.setattr(record_store, "_write", real)
    assert _run(_store(tmp_path)[0].read("x")).record.entries["two"] in (first, then)


def test_one_that_cannot_be_read_is_set_aside_and_the_record_stays(tmp_path):
    """And why is said."""
    store, data = _store(tmp_path)
    _run(store.write(_record(STAYS, WENT)))
    (data / "away.json").write_text("{")
    read = _run(_store(tmp_path)[0].read("x"))
    assert read.record.entries == {"one": STAYS} and "away.json.unreadable-x" in read.order_problem
    assert (data / "away.json.unreadable-x").read_text() == "{"

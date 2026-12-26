"""Contract of `adapters.held_store`: the sessions the app has started of a described CLI, one file for each source,
only inside `tmp_path`; the fake answers the same reads and writes in memory. Would catch: a session lost at a restart,
a damaged file that is written over, and one source that writes into another's file.
"""
import asyncio                                                               # the store's methods are coroutines
import json                                                                  # the file as it is on the disk
import os                                                                    # a file's rights
import stat                                                                  # the rights' bits
import threading                                                             # which thread touches the disk
from dataclasses import asdict, replace                                      # an entry as the file holds it

import pytest                                                                # both sides; expected refusals

from ade.adapters import held_store                                          # the module, for its thread and its move
from ade.adapters.held_store import HeldRead, HeldStore                      # under test
from ade.model.held.entry import Entry                                       # one session
from ade.model.held.first import First                                       # what one is started anew with
from tests.fakes.env import FakeEnv                                          # the app's folders, in the test's own
from tests.fakes.held_store import FakeHeldStore                             # the same contract, in memory

ONE = Entry("0123456789abcdef0123456789abcdef", "/work", 1_800_000_000_123, "theirs", "mend the bill", "blocked",
            "permission", 1_800_000_000.5, True)                             # every field set
TWO = Entry("fedcba9876543210fedcba9876543210", "/w\udcffrk", 5)             # none, and a folder that is no text
THREE = Entry("0" * 32, "/work", 6, "third", model="m-1", effort="high")     # of a CLI that forgets what it was given
WHOLE, OURS = ({name: value for name, value in asdict(one).items() if name not in ("model", "effort", "first")}
               for one in (ONE, replace(TWO, folder="/work")))               # as the file holds them


@pytest.fixture(params=["real", "fake"])
def store(request, tmp_path):
    """Each side of the contract."""
    return HeldStore(FakeEnv(tmp_path)) if request.param == "real" else FakeHeldStore()


def of(root, name="held-codex.json"):
    """A source's file."""
    return FakeEnv(root).app_dirs().data / name


def put(root, content: "str | bytes") -> None:
    """The file as something else has left it."""
    of(root).parent.mkdir(parents=True)
    of(root).write_bytes(content if isinstance(content, bytes) else content.encode())


def test_what_is_written_is_what_is_read(store):
    """Whole and in order, each source its own; with no file there is none, and nothing is wrong."""
    # Catches: a field that does not come back, a session under another source.
    async def test():
        assert await store.read("codex") == HeldRead((), None)
        await store.write("codex", [ONE, TWO])
        await store.write("agy", [TWO])
        assert await store.read("codex") == HeldRead((ONE, TWO)) and await store.read("agy") == HeldRead((TWO,))
        await store.write("codex", [THREE, ONE])
        assert await store.read("codex") == HeldRead((THREE, ONE))           # one with a model beside one without
        await store.write("codex", [])
        assert await store.read("codex") == HeldRead(()) and await store.read("agy") == HeldRead((TWO,))
    asyncio.run(test())


def test_what_a_session_is_started_anew_with(store):
    """Beside a session that has begun, whole: a prompt of several lines, what was chosen, or nothing at all."""
    # Catches: a first prompt cut or lost on the way to the disk.
    async def test():
        waits = [replace(ONE, id=None, first=First("mend\n the «bill»", "m-1", None, True)), replace(TWO, first=First())]
        await store.write("codex", [*waits, THREE])
        assert await store.read("codex") == HeldRead((*waits, THREE))
        await store.write("codex", [ONE])
        assert await store.read("codex") == HeldRead((ONE,))
    asyncio.run(test())


def test_an_older_build_reads_the_file(tmp_path):
    """It refuses a session with a field it does not know, and with it the whole file: what it does not know stands
    beside the sessions, and only while there is some. What a newer build adds there is passed over in its turn."""
    # Catches: every session of a person gone from the list after they went back to the build of before.
    async def test():
        store, path = HeldStore(FakeEnv(tmp_path)), of(tmp_path)
        await store.write("codex", [replace(ONE, first=First("mend the bill"))])
        there = json.loads(path.read_text(encoding="utf-8"))
        assert there["version"] == 1 and there["sessions"] == [WHOLE]
        assert there["first"] == {ONE.session: {"prompt": "mend the bill", "model": None, "effort": None,
                                                "worktree": False}}
        there["first"][ONE.session]["more"], there["first"]["f" * 32] = 1, "of no session"
        path.write_text(json.dumps({**there, "more": 1}), encoding="utf-8")
        assert (await store.read("codex")).entries == (replace(ONE, first=First("mend the bill")),)
        await store.write("codex", [ONE])
        assert "first" not in json.loads(path.read_text(encoding="utf-8"))
    asyncio.run(test())


def test_the_file_is_the_person_s_alone(tmp_path):
    """Its name, its rights and those of its folder; nothing beside it."""
    # Catches: what somebody works on, open to every user of the PC; a temporary file left behind.
    asyncio.run(HeldStore(FakeEnv(tmp_path)).write("codex", [ONE]))
    path = of(tmp_path)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600 and stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert os.listdir(path.parent) == ["held-codex.json"]
    assert json.loads(path.read_text(encoding="utf-8")) == {"version": 1, "sessions": [WHOLE]}


@pytest.mark.parametrize("content, why", [
    ("", "not JSON"), ("{", "not JSON"), (b"\xff\xfe", "not JSON"), ("[]", "another version or shape"),
    ('{"version": 2, "sessions": []}', "another version or shape"), ('{"version": 1}', "another version or shape"),
    (json.dumps({"version": 1, "sessions": [OURS, OURS]}), "a session twice"),
    (json.dumps({"version": 1, "sessions": ["x"]}), "a session of another shape"),
    (json.dumps({"version": 1, "sessions": [{**OURS, "more": 1}]}), "a session of another shape"),
    (json.dumps({"version": 1, "sessions": [{**OURS, "started": "x"}]}), "a session's started is of another type"),
    (json.dumps({"version": 1, "sessions": [{**OURS, "started": True}]}), "a session's started is of another type"),
    (json.dumps({"version": 1, "sessions": [{**OURS, "begun": 1}]}), "a session's begun is of another type"),
    (json.dumps({"version": 1, "sessions": [{**OURS, "session": "../../x"}]}), "a session's own id is of another form"),
    (json.dumps({"version": 1, "sessions": [{**OURS, "state": "gone"}]}), "a session's state is not a known one"),
    (json.dumps({"version": 1, "sessions": [OURS], "first": []}), "another version or shape"),
    (json.dumps({"version": 1, "sessions": [OURS], "first": {OURS["session"]: {"prompt": 7}}}),
     "what a session is started with is of another shape"),
    (json.dumps({"version": 1, "sessions": [{**OURS, "model": 7}]}), "a session's model is of another type"),
    ("[" * 200_000, "")], ids=range(18))
def test_a_file_that_cannot_be_used_is_set_aside(tmp_path, content, why):
    """It is kept under another name, whole, and said; the next write makes a new one, and a second damaged file has a
    name of its own."""
    # Catches: a list of sessions lost for good because one byte of it was wrong.
    put(tmp_path, content)
    store, path = HeldStore(FakeEnv(tmp_path)), of(tmp_path)

    async def test():
        read = await store.read("codex")
        assert read.entries == () and read.set_aside.startswith(f"{path}.unreadable-1: {why}")
        assert not path.exists() and path.with_name(path.name + ".unreadable-1").read_bytes() == \
            (content if isinstance(content, bytes) else content.encode())
        assert await store.read("codex") == HeldRead(())                     # as if there had been none
        await store.write("codex", [ONE])
        assert (await store.read("codex")).entries == (ONE,)
        path.write_text("{", encoding="utf-8")
        assert (await store.read("codex")).set_aside.startswith(f"{path}.unreadable-2: ")
    asyncio.run(test())


def test_a_file_that_is_too_long_is_not_read(tmp_path, monkeypatch):
    """Far above any real one it is damage."""
    # Catches: a start that reads for minutes.
    monkeypatch.setattr(held_store, "_BOUND", 100)
    put(tmp_path, "x" * 101)
    assert "larger than 100 bytes" in asyncio.run(HeldStore(FakeEnv(tmp_path)).read("codex")).set_aside


def test_one_that_cannot_even_be_moved_is_an_error(tmp_path, monkeypatch):
    """The caller must know: it may write nothing over it."""
    # Catches: the only copy of a list, taken away by the first write.
    put(tmp_path, "{")

    def refused(*_):
        """No right to rename."""
        raise PermissionError(13, "Permission denied")
    monkeypatch.setattr(held_store.os, "replace", refused)
    with pytest.raises(OSError, match="Permission denied"):
        asyncio.run(HeldStore(FakeEnv(tmp_path)).read("codex"))
    assert of(tmp_path).read_text(encoding="utf-8") == "{"


def test_a_write_that_fails_leaves_the_old_file(tmp_path, monkeypatch):
    """A full disk: the list of before stands, nothing lies beside it, and the error is told."""
    # Catches: half a file after a crash, or a write that failed and nobody knows.
    store = HeldStore(FakeEnv(tmp_path))
    asyncio.run(store.write("codex", [ONE]))

    def full(*_):
        """No space."""
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(held_store.os, "fsync", full)
    with pytest.raises(OSError, match="No space"):
        asyncio.run(store.write("codex", [TWO]))
    assert asyncio.run(store.read("codex")).entries == (ONE,) and os.listdir(of(tmp_path).parent) == ["held-codex.json"]


def test_the_disk_is_touched_off_the_loop(tmp_path, monkeypatch):
    """Both ways."""
    # Catches: a window that stands still while a slow disk is written.
    threads = []
    for name in ("_read", "_write"):
        real = getattr(held_store, name)
        monkeypatch.setattr(held_store, name,
                            lambda *a, real=real: threads.append(threading.current_thread()) or real(*a))
    store = HeldStore(FakeEnv(tmp_path))
    asyncio.run(store.write("codex", [replace(ONE)]))
    asyncio.run(store.read("codex"))
    assert len(threads) == 2 and threading.main_thread() not in threads

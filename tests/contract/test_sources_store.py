"""Contract of `adapters.sources_store`: `sources.json`, the sources a person added beside the default one, only inside
`tmp_path` with the app's folders pointed there; the fake answers the same reads and writes in memory. Every expected
value is written out here.
"""
import asyncio                                                               # the store's methods are coroutines
import json                                                                  # a file with one value changed
import stat                                                                  # the mode's bits
import threading                                                             # which thread read and wrote

import pytest                                                                # both sides; damaged files

from ade.adapters import sources_store                                       # the module, for its move
from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.sources_store import SourcesRead, SourcesStore             # under test
from ade.model.source_list import AddedSource                                # one added source
from tests.contract.test_record_store_pin import environ, path_of            # the folders
from tests.fakes.sources_store import FakeSourcesStore                       # the same contract, in memory

STAMP = "20270115T080000Z"                                                   # the caller's stamp
WORK = AddedSource("claude@work", "claude", "work", "/home/user/.claude-work")  # a second account
OTHER = AddedSource("made-up", "made-up", "Made-up CLI", None)               # another CLI, its own default folder
TEXT = """{
 "version": 1,
 "sources": [
  {
   "id": "claude@work",
   "cli": "claude",
   "label": "work",
   "home": "/home/user/.claude-work"
  },
  {
   "id": "made-up",
   "cli": "made-up",
   "label": "Made-up CLI",
   "home": null
  }
 ]
}
"""                                                                          # the whole file


def file_of(root):
    """`sources.json` under the test's data folder."""
    return path_of(root).with_name("sources.json")                           # beside `record.json`


def real(root) -> SourcesStore:
    """A start of the app on the test's folders."""
    return SourcesStore(Env(environ(root)))                                  # nothing of the person's


@pytest.mark.parametrize("side", ["real", "fake"])
def test_what_is_added_is_there_at_the_next_start(tmp_path, side):
    # Catches: an account gone after a restart, the order lost, or a first start that fails for want of a file.
    fake = FakeSourcesStore()

    def start():                                                             # a new start over the same folder
        return real(tmp_path) if side == "real" else fake

    async def body():
        first = await start().read(STAMP)                                    # nothing was ever added
        await start().write([OTHER])
        await start().write([WORK, OTHER])                                   # whole: in this order
        return first, await start().read(STAMP)
    assert asyncio.run(body()) == (SourcesRead((), None), SourcesRead((WORK, OTHER), None))


def test_the_file_is_private_and_whole_and_there_is_none_before_it(tmp_path):
    # Catches: a file others can read, a temporary one left behind, or one written by a start that only reads.
    asyncio.run(real(tmp_path).read(STAMP))
    assert not path_of(tmp_path).parent.exists()                             # nothing made by a read
    asyncio.run(real(tmp_path).write([WORK, OTHER]))
    assert [path.name for path in path_of(tmp_path).parent.iterdir()] == ["sources.json"]  # alone
    assert stat.S_IMODE(file_of(tmp_path).stat().st_mode) == 0o600           # the person's only
    assert file_of(tmp_path).read_text(encoding="utf-8") == TEXT             # as written


@pytest.mark.parametrize("text, why", [
    ("{", "Expecting"), ("[]", "another version or shape"),
    ("[" * 1_000_000, "while decoding"),                                     # past the parser's stack on every host
    (TEXT.replace('"version": 1', '"version": 2'), "another version or shape"),
    (TEXT.replace('"cli": "claude",', ""), "not a source of id, cli, label, home"),
    (TEXT.replace('"id": "made-up"', '"id": "claude@work"'), "one id stands for two sources"),
    (TEXT.replace('"id": "made-up"', '"id": ""'), "not a source that can be added: ''"),
    (TEXT.replace('"id": "made-up"', '"id": "a/b"'), "not a source that can be added: 'a/b'"),
    (TEXT.replace('"home": null', '"home": ""'), "not a source that can be added"),
    (TEXT.replace('"home": null', '"home": 3'), "not a source that can be added"),
    (TEXT.replace('"home": null', '"home": "~/x"'), "the folder of made-up is not an absolute path: ~/x"),
])
def test_a_damaged_file_is_set_aside_whole_with_why(tmp_path, text, why):
    # Catches: an account read by a guess (its sessions started in another folder), a start that stops on the file, or
    # the file written over.
    path = file_of(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    read = asyncio.run(real(tmp_path).read(STAMP))
    aside = path.with_name(f"sources.json.unreadable-{STAMP}")               # beside it
    assert read.sources == () and read.set_aside.startswith(f"{aside.name}: ") and why in read.set_aside
    assert not path.exists() and aside.read_text(encoding="utf-8") == text   # renamed, every byte kept


def test_that_one_is_used_with_nobody_signed_in_is_kept_beside_it_alone(tmp_path):
    # Catches: the mark lost at the next start, one written for every account, or a word that is no yes taken for one.
    keyed = AddedSource("one", "one", "One", None, unsigned=True)            # the person's word
    asyncio.run(real(tmp_path).write([WORK, keyed]))
    data = json.loads(file_of(tmp_path).read_text(encoding="utf-8"))
    assert [one.get("unsigned", "not there") for one in data["sources"]] == ["not there", True]
    assert asyncio.run(real(tmp_path).read(STAMP)) == SourcesRead((WORK, keyed), None)
    data["sources"][1]["unsigned"] = "yes"                                   # by hand
    file_of(tmp_path).write_text(json.dumps(data), encoding="utf-8")
    assert [one.unsigned for one in asyncio.run(real(tmp_path).read(STAMP)).sources] == [False, False]


def test_an_account_with_no_name_and_the_first_one_s_name_are_kept(tmp_path):
    # Catches: a name given to the first account, or taken away from another, that is lost at the next start; an account
    # without one written so that an older version takes the whole file for damaged (it refuses an empty label).
    plain = AddedSource("claude@2", "claude", "", "/home/user/.claude-2")    # nobody named it
    asyncio.run(real(tmp_path).write([WORK, plain], "home"))
    data = json.loads(file_of(tmp_path).read_text(encoding="utf-8"))
    assert data["first_name"] == "home" and data["version"] == 1             # the same file to both
    assert [(one["label"], one.get("unnamed", "not there")) for one in data["sources"]] == [
        ("work", "not there"), ("claude@2", True)]                           # a label that an older one can read
    assert asyncio.run(real(tmp_path).read(STAMP)) == SourcesRead((WORK, plain), None, "home")
    asyncio.run(real(tmp_path).write([WORK]))                                # and taken away
    assert "first_name" not in json.loads(file_of(tmp_path).read_text(encoding="utf-8"))


def test_the_number_of_an_account_is_kept_and_a_file_without_any_is_read(tmp_path):
    # Catches: a number lost at the next start; a file from before numbers, or one changed by hand, taken for damaged.
    second = AddedSource("claude@2", "claude", "", "/home/user/.claude-2", number=2)
    asyncio.run(real(tmp_path).write([second]))
    data = json.loads(file_of(tmp_path).read_text(encoding="utf-8"))
    assert data["sources"] == [{"id": "claude@2", "cli": "claude", "label": "claude@2", "home": "/home/user/.claude-2",
                                "number": 2, "unnamed": True}]               # beside what an older version reads
    assert asyncio.run(real(tmp_path).read(STAMP)).sources == (second,)
    for other in (None, "2", True, 0, -1, 2.0):                              # none there, or no number
        data["sources"][0]["number"] = other
        file_of(tmp_path).write_text(json.dumps(data), encoding="utf-8")
        assert [one.number for one in asyncio.run(real(tmp_path).read(STAMP)).sources] == [0]


def test_a_field_of_a_later_version_is_passed_over(tmp_path):
    # Catches: every account forgotten because the person went back to this version for a day.
    path, later = file_of(tmp_path), json.loads(TEXT)
    later["more"], later["sources"][0]["mark"] = True, "w"                   # what a later one added
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(later), encoding="utf-8")
    assert asyncio.run(real(tmp_path).read(STAMP)) == SourcesRead((WORK, OTHER), None)


@pytest.mark.parametrize("side", ["real", "fake"])
def test_a_list_that_could_not_be_read_again_is_never_written(tmp_path, side):
    # Catches: a file the next start sets aside, with every account in it.
    store = real(tmp_path) if side == "real" else FakeSourcesStore()

    async def body():
        await store.write([WORK])
        with pytest.raises(ValueError, match="one id stands for two sources"):
            await store.write([WORK, WORK])
        return await store.read(STAMP)
    assert asyncio.run(body()) == SourcesRead((WORK,), None)                 # as it was
    if side == "real":                                                       # a rule of the file system
        with pytest.raises(ValueError, match="not an absolute path"):
            asyncio.run(store.write([AddedSource("x", "x", "x", "x")]))      # it would follow the folder of a start


def test_a_disk_that_refuses_leaves_the_file_and_no_temporary_one(tmp_path, monkeypatch):
    # Catches: half a file after a full disk, or its pieces left in the folder; the loop held while the disk works.
    store, threads = real(tmp_path), []
    asyncio.run(store.write([WORK]))

    def refuse(*_):                                                          # the last step fails
        threads.append(threading.current_thread() is threading.main_thread())
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(sources_store.os, "replace", refuse)
    with pytest.raises(OSError, match="No space left"):
        asyncio.run(store.write([OTHER]))
    monkeypatch.undo()
    assert [path.name for path in path_of(tmp_path).parent.iterdir()] == ["sources.json"] and threads == [False]
    assert asyncio.run(store.read(STAMP)) == SourcesRead((WORK,), None)      # as it was


def test_the_folder_of_an_account_is_made_once_empty_and_for_its_person_alone(tmp_path):
    # Catches: a folder others can read, or one that was there changed in any way.
    store, folder, there = real(tmp_path), tmp_path / "claude-work", tmp_path / "there"
    there.mkdir(), (there / "kept").write_text("made up"), there.chmod(0o755)  # one with something in it
    before = there.stat()

    async def body():
        return [await store.make(str(path)) for path in (folder, folder, there)]
    assert asyncio.run(body()) == [True, False, False]                       # only what was not there
    assert stat.S_IMODE(folder.stat().st_mode) == 0o700 and list(folder.iterdir()) == []
    after = there.stat()
    assert (after.st_mode, after.st_mtime_ns) == (before.st_mode, before.st_mtime_ns)  # taken as it is
    assert [path.name for path in there.iterdir()] == ["kept"] and not file_of(tmp_path).exists()


@pytest.mark.parametrize("side", ["real", "fake"])
def test_a_folder_the_disk_refuses_is_an_error_and_nothing_is_made(tmp_path, side):
    # Catches: a file taken for an account's folder, or a whole path made out of one mistyped name.
    store, file = real(tmp_path) if side == "real" else FakeSourcesStore(), str(tmp_path / "a-file")
    if side == "real": (tmp_path / "a-file").write_text("made up")           # on the disk
    else: store.files.add(file), store.absent.add(str(tmp_path / "not-there" / "work"))  # as the test says
    with pytest.raises(NotADirectoryError, match="a file has that name"):
        asyncio.run(store.make(file))
    with pytest.raises(FileNotFoundError):                                   # the folder it would stand in
        asyncio.run(store.make(str(tmp_path / "not-there" / "work")))
    assert [path.name for path in tmp_path.iterdir()] == (["a-file"] if side == "real" else [])  # nothing was made


def test_a_folder_is_told_by_where_it_leads(tmp_path):
    # Catches: one account's folder added again under a link's name; a folder not there yet that has no answer.
    (tmp_path / "work").mkdir(), (tmp_path / "by-link").symlink_to(tmp_path / "work")  # two names of one
    asked = [str(tmp_path / name) for name in ("by-link", "work", "by-link/in-it", "not-there")]
    where = asyncio.run(real(tmp_path).real(asked))
    root = str(tmp_path.resolve())                                           # the test's own folder may be a link
    assert where == (f"{root}/work", f"{root}/work", f"{root}/work/in-it", f"{root}/not-there")  # in order

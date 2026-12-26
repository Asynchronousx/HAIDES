"""Contract of `adapters.starts_store`: `starts.json`, what is kept of the starts a person made, only inside `tmp_path`
with the app's folders pointed there; the fake answers the same reads and writes in memory. Every expected value is
written out here.
"""
import asyncio                                                               # the store's methods are coroutines
import stat                                                                  # the mode's bits
import threading                                                             # which thread wrote

import pytest                                                                # both sides; damaged files

from ade.adapters import starts_store                                        # the module, for its move
from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.starts_store import StartsRead, StartsStore                # under test
from ade.model.starts import LastChoice, Starts                              # what is kept
from tests.contract.test_record_store_pin import environ, path_of            # the folders
from tests.fakes.starts_store import FakeStartsStore                         # the same contract, in memory

STAMP = "20270115T080000Z"                                                   # the caller's stamp
KEPT = Starts((("/home/user/p", "claude@work"),), (("claude@work", LastChoice("opus", None)),))
ODD = Starts((("/home/user/caf\udce9 \u00e0", ""),))                         # a name with a byte that is no UTF-8
TEXT = """{
 "version": 1,
 "folders": [
  {
   "folder": "/home/user/p",
   "source": "claude@work"
  }
 ],
 "accounts": [
  {
   "source": "claude@work",
   "model": "opus",
   "effort": null
  }
 ]
}
"""                                                                          # the whole file


def file_of(root):
    """`starts.json` under the test's data folder."""
    return path_of(root).with_name("starts.json")                            # beside `record.json`


def real(root) -> StartsStore:
    """A start of the app on the test's folders."""
    return StartsStore(Env(environ(root)))                                   # nothing of the person's


@pytest.mark.parametrize("side", ["real", "fake"])
def test_what_is_kept_is_there_at_the_next_start(tmp_path, side):
    # Catches: a folder's account forgotten after a restart, or a first start that fails for want of a file.
    fake = FakeStartsStore()

    def start():                                                             # a new start over the same folder
        return real(tmp_path) if side == "real" else fake

    async def body():
        first = await start().read(STAMP)                                    # nothing was ever kept
        await start().write(ODD)
        odd = await start().read(STAMP)                                      # byte for byte that folder
        await start().write(KEPT)
        with pytest.raises(ValueError, match="no folder in"):
            await start().write(Starts((("", ""),)))                         # what could not be read again
        return first, odd, await start().read(STAMP)
    assert asyncio.run(body()) == (StartsRead(Starts(), None), StartsRead(ODD, None), StartsRead(KEPT, None))


def test_the_file_is_private_and_whole_and_there_is_none_before_it(tmp_path):
    # Catches: a file others can read, a temporary one left behind, or one written by a start that only reads.
    asyncio.run(real(tmp_path).read(STAMP))
    assert not path_of(tmp_path).parent.exists()                             # nothing made by a read
    asyncio.run(real(tmp_path).write(KEPT))
    assert [path.name for path in path_of(tmp_path).parent.iterdir()] == ["starts.json"]  # alone
    assert stat.S_IMODE(file_of(tmp_path).stat().st_mode) == 0o600           # the person's only
    assert file_of(tmp_path).read_text(encoding="utf-8") == TEXT             # as written


@pytest.mark.parametrize("text, why", [
    ("{", "Expecting"), ("[" * 1_000_000, "while decoding"), ("\\x00", "Expecting"),
    (TEXT.replace('"version": 1', '"version": 2'), "another version or shape"),
    (TEXT.replace('"/home/user/p"', "3"), "no folder in"),
])
def test_a_damaged_file_is_set_aside_whole_with_why(tmp_path, text, why):
    # Catches: a start that stops on the file, or the file written over.
    path = file_of(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    read = asyncio.run(real(tmp_path).read(STAMP))
    aside = path.with_name(f"starts.json.unreadable-{STAMP}")                # beside it
    assert read.starts == Starts() and read.set_aside.startswith(f"{aside.name}: ") and why in read.set_aside
    assert not path.exists() and aside.read_text(encoding="utf-8") == text   # renamed, every byte kept


def test_a_disk_that_refuses_leaves_the_file_and_no_temporary_one(tmp_path, monkeypatch):
    # Catches: half a file after a full disk, or its pieces left in the folder; the loop held while the disk works.
    store, threads = real(tmp_path), []
    asyncio.run(store.write(KEPT))

    def refuse(*_):                                                          # the last step fails
        threads.append(threading.current_thread() is threading.main_thread())
        raise OSError(28, "No space left on device")
    monkeypatch.setattr(starts_store.os, "replace", refuse)
    with pytest.raises(OSError, match="No space left"):
        asyncio.run(store.write(Starts()))
    monkeypatch.undo()
    assert [path.name for path in path_of(tmp_path).parent.iterdir()] == ["starts.json"] and threads == [False]
    assert asyncio.run(store.read(STAMP)) == StartsRead(KEPT, None)          # as it was

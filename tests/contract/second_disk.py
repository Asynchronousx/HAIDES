"""A disk that takes a name in any case and with its accents written either way, as the second host's does, over the real
one of the machine the suite runs on: each path is looked up name by name, and `spelled` gives the names as they are on
the disk. `disk` gives this one where the machine's own disk is not of that kind, and the host's own where it is, so that
the same tests are tried on a machine of each kind.
"""
from __future__ import annotations

import os                                                                    # the real disk
import unicodedata                                                           # an accented letter, one character or two
from pathlib import Path                                                     # a test's folder

from ade.adapters import hosted                                              # this host's own disk
from ade.adapters.fs_reader import FsReader, Shifting, _shifting             # the first host's; its rule


def alike(name: str) -> str:
    """A name as such a disk compares it."""
    return unicodedata.normalize("NFD", name).casefold()                     # no case, each accent on its own


def otherwise(path: Path | str) -> str:
    """The same path as somebody else may write it: every letter in the other case, each accent the other way."""
    text = str(path).swapcase()                                              # `/HOME/U/cAFÉ`
    return unicodedata.normalize("NFD", text) if os.name == "posix" else text  # the third host takes accents as they are


def there(path: str) -> str:
    """Where `path` is on the real disk, name by name; as it was asked from the first one that is not there."""
    done = "/"                                                               # from the top
    for name in path.split("/"):                                             # each in turn
        inside = os.listdir(done) if name not in ("", ".", "..") and os.path.isdir(done) else []  # what stands there
        exact = name if name in inside else next((one for one in inside if alike(one) == alike(name)), name)  # the one
        done = os.path.join(done, exact)                                     # one down
    return os.path.normpath(done) if ".." not in path.split("/") else done   # `..` after a link is the system's


class SecondDisk(FsReader):
    """The real disk read as one of that kind. A path is followed as it was asked, and not spelled anew, as there."""

    async def kind_of(self, path):
        """Of the name that is there."""
        return await super().kind_of(there(path))                            # whatever its case

    async def read_bytes(self, path, max_bytes):
        """Of the file that is there."""
        return await super().read_bytes(there(path), max_bytes)              # whatever its case

    async def resolve(self, path):
        """Each link followed, each other name left as it was asked."""
        return _followed(path, False)                                        # as `realpath` does there

    async def resolve_shared(self, path):
        """The same, refused where each process sees its own."""
        return _followed(path, True)                                         # a step at a time

    async def spelled(self, path):
        """As the names are on the disk."""
        return there(path)                                                   # what that system says of an open folder


def _followed(path: str, shared: bool) -> str:
    """`path` with every link followed, as asked otherwise; `OSError` when it is not there."""
    done, left = "/", path.split("/")[::-1]                                  # known so far; the names to go, last first
    while left:                                                              # the next one
        name = left.pop()                                                    # as written
        if name in ("", ".", ".."):                                          # none, or one up
            done = os.path.dirname(done) if name == ".." else done           # from where the links led
            continue                                                         # the next one
        here = os.path.join(done, name)                                      # one down
        if shared and _shifting(here):                                       # another place for each process
            raise Shifting(13, "another place for each process", path)       # as the real one says
        if os.path.islink(there(here)):                                      # a link
            said = os.readlink(there(here))                                  # its own text
            done, left = "/" if said.startswith("/") else done, left + said.split("/")[::-1]  # its names first
            continue                                                         # the next one
        os.lstat(there(here))                                                # there, or refused as the disk refuses
        done = here                                                          # as it was asked
    return done                                                              # every link behind it


def disk(folder: Path) -> FsReader:
    """This host's own disk when it takes the names in `folder`, a test's, in any case; else a stand-in of that kind."""
    (folder / "One").mkdir(exist_ok=True)                                    # one name
    return hosted.fs() if (folder / "oNE").exists() else SecondDisk()        # found by another, or not

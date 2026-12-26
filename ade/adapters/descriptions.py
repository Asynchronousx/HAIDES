"""The coding CLIs described by a file (`model/cli_description`), read from two folders: those that come with the app,
in `ade/clis/`, and the person's own, in `clis/` of the config folder. Only read, never written.

- **One broken file never hides the others**: it is named beside them, with the wrong key and why.
- **A person's own file wins** over the app's of the same name; while it is broken, the app's stays in use.
"""
from __future__ import annotations

import asyncio                                                               # the disk, in a worker thread
import os                                                                    # what a folder holds
import stat                                                                  # a regular file?
from dataclasses import dataclass                                            # what the folders hold
from pathlib import Path                                                     # the files

from ade.adapters.env import Env                                             # the config folder
from ade.model.cli_description import Description, DescriptionError, parse   # what a file says

SHIPPED = Path(__file__).resolve().parents[1] / "clis"                       # beside the code, frozen with it
OWN = "clis"                                                                 # in the config folder
SUFFIX = ".toml"                                                             # `codex.toml` describes `codex`
LONGEST = 64 * 1024                                                          # bytes: a description takes one or two KiB
FILES_MAX = 100                                                              # in one folder


@dataclass(frozen=True)
class BadFile:
    """A file that cannot be used."""
    path: str                                                                # which one
    message: str                                                             # the wrong key, and why


@dataclass(frozen=True)
class Found:
    """What the two folders hold."""
    good: tuple[Description, ...] = ()                                       # one per name: by their places, then those
                                                                             # without one by their names
    bad: tuple[BadFile, ...] = ()                                            # the others, each with its reason


class Descriptions:
    """The two folders, read at each call."""

    def __init__(self, env: Env, shipped: Path = SHIPPED):
        """`shipped`: the folder of the app's own (a check gives one of its own)."""
        self._env, self._shipped = env, shipped                              # where both lie

    async def read(self) -> Found:
        """Every description that can be used, and every file that cannot."""
        return await asyncio.to_thread(self.now)                             # small files, off the loop

    def file_of(self, name: str) -> Path | None:
        """The file that describes the CLI `name`, the person's own before the app's, whether it can be used or not;
        None when neither folder has one."""
        folders = (self._env.app_dirs().config / OWN, self._shipped)         # the one that wins first
        found = (path for folder in folders for path in _files(folder, []) if path.stem == name)  # listed names only
        return next(found, None)

    def file_for(self, program: str) -> Path | None:
        """The file that describes the CLI whose program is `program`; None when no file that can be used names it."""
        return next((self.file_of(one.name) for one in self.now().good if one.program == program), None)

    @staticmethod
    def at(path: Path) -> Description:
        """What one file says, wherever it lies. `DescriptionError` with the wrong key and why, or why it cannot be
        read at all."""
        try:
            return parse(_text(path), path.stem)                             # whole, or not at all
        except (OSError, UnicodeDecodeError) as error:                       # no such file, no rights, no text
            raise DescriptionError("", _why(error)) from error

    def now(self) -> Found:
        """`read`, in this thread: for a client, which has no loop."""
        good, bad = {}, []                                                   # name → description; the broken ones
        for folder in (self._shipped, self._env.app_dirs().config / OWN):    # the person's last: it wins
            for path in _files(folder, bad):                                 # each on its own
                try:
                    good[path.stem] = parse(_text(path), path.stem)          # whole, or not at all
                except (DescriptionError, OSError, UnicodeDecodeError) as error:  # a wrong key, no rights, no text
                    bad.append(BadFile(str(path), _why(error)))              # said, and the next one is read
        inner = sorted(good.values(), key=lambda one: (one.place is None, one.place or 0, one.name))
        return Found(tuple(inner), tuple(bad))


def _files(folder: Path, bad: list[BadFile]) -> list[Path]:
    """The description files in `folder`, by name; none when there is no such folder. One that cannot be listed goes
    into `bad`."""
    try:
        names = sorted(name for name in os.listdir(folder) if name.endswith(SUFFIX) and not name.startswith("."))
    except FileNotFoundError:                                                # the person has none
        return []
    except OSError as error:                                                 # a file of that name, no rights
        bad.append(BadFile(str(folder), _why(error)))                        # said once
        return []
    for name in names[FILES_MAX:]:                                           # past what anyone keeps by hand
        bad.append(BadFile(str(folder / name), f"not read: only the first {FILES_MAX} files are"))
    return [folder / name for name in names[:FILES_MAX]]


def _text(path: Path) -> str:
    """A file's text; `DescriptionError` for what is no regular file or is too long."""
    if not stat.S_ISREG(os.stat(path).st_mode):                              # a pipe would never end
        raise DescriptionError("", "not a regular file")
    with open(path, "rb") as handle:                                         # read only
        data = handle.read(LONGEST + 1)                                      # one byte more tells «too long»
    if len(data) > LONGEST:                                                  # no description
        raise DescriptionError("", f"longer than {LONGEST} bytes")
    return data.decode("utf-8-sig")                                          # a mark some editors put first is no text


def _why(error: Exception) -> str:
    """What is wrong, in words that do not repeat the path."""
    if isinstance(error, OSError):                                           # the system's own words
        return f"cannot be read: {error.strerror or error}"
    return "not UTF-8 text" if isinstance(error, UnicodeDecodeError) else str(error)  # else the key and why

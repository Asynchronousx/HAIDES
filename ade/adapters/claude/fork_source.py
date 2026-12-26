"""A background session's job file, read for `forkParentSessionId`, the parent's `sessionId` of a fork (`/fork`),
`worktreePath`, the Git worktree the session moved into, and what the session is woken with: its conversation
(`resumeSessionId`) and its options (`respawnFlags`, both read on 2.1.358). The ONE module that names
`<config dir>/jobs/<short id>/`.

The file is Claude Code's own and documented nowhere (read on 2.1.346, a JSON object; the first field's name is in the
installed binaries 2.1.341, 2.1.345 and 2.1.346, NOT verified below 2.1.341; the second was read on 2.1.356): it is
read leniently, and its absence is never an error. One file is read, and `kept` asks whether the folder `tmp` beside it,
the session's scratch files, holds anything (nothing of what): nothing is
written, nothing logged (no name, no path, no id). Every case but an object read whole gives None, never an exception:

- the id is used as ONE path component only when it is 4 to 32 lower-case hexadecimal digits (a short id's shape:
  nothing else can leave `jobs/`); any other id opens nothing;
- `jobs/<id>` or its `state.json` a symbolic link, a file that is not regular, or one over `JOB_BYTES`: not read;
- content that is not a JSON object: None. An object names a parent, or a worktree, only by a non-empty string field.

`parent` and `worktree` are plain functions: the caller takes them off the event loop (`usecases.record`, one hop per
read; `at_rest`, one for all the sessions of a read).
"""
from __future__ import annotations

import json                                                                  # the file's content
import re                                                                    # a short id's shape
import stat as modes                                                         # a regular file
from pathlib import Path                                                     # the job's folder

from ade.adapters.env import Env                                             # the config folder, read at each call
from ade.model.fork import JobFile                                           # what a file read whole says

SHORT_ID = re.compile(r"[0-9a-f]{4,32}")                                     # one path component, nothing else
JOB_BYTES = 256 * 1024                                                       # the most a job file is read
FIELD = "forkParentSessionId"                                                # the parent's whole `sessionId`
WORKTREE = "worktreePath"                                                    # the folder it moved into, whole
RESUMES, READS = "resumeSessionId", "linkScanPath"                           # the conversation it is woken with
FLAGS = "respawnFlags"                                                       # the options it is woken with


class ForkSource:
    """Claude Code's job files, under `env.config_dir()` read at each call."""

    def __init__(self, env: Env):
        """Nothing is read until `parent`."""
        self._env = env                                                      # never the default `~/.claude` assumed

    def parent(self, short_id: str) -> JobFile | None:
        """What the job file of `short_id` says of a parent, read whole (`JobFile`: the one it names, or none); None
        when no file was read whole: an id of another shape, no file, a link, not a regular file, over `JOB_BYTES`, not
        a JSON object, a disk that refuses."""
        said = self._said(short_id)                                          # the one file, or nothing
        return None if said is None else JobFile(_named(said, FIELD))        # read whole: a parent, or none

    def worktree(self, short_id: str) -> str | None:
        """The worktree the job file of `short_id` names, as written; None when it names none, or when no file was read
        whole, as for `parent`."""
        return _named(self._said(short_id) or {}, WORKTREE)                  # a folder, or none

    def resumes(self, short_id: str) -> str | None:
        """The conversation that `short_id` is woken with, whole: after a `/clear` Claude Code's list names the one
        before it once the session rests (2.1.358). None: the file names none, or its two words for it differ."""
        said = self._said(short_id) or {}
        named, read = _named(said, RESUMES), _named(said, READS)             # the id; the file it follows
        return named if named and read and Path(read).stem == named else None  # one word alone is not believed

    def kept(self, short_id: str) -> tuple[object, bool, bool] | None:
        """The options that `short_id` is woken with, as written; whether its scratch folder holds anything; and whether
        it has a worktree. None: its file was not read whole, and nothing is known."""
        said = self._said(short_id)
        if said is None:
            return None
        try:
            scratch = any((self._env.config_dir() / "jobs" / short_id / "tmp").iterdir())  # one look: what is in it is
        except FileNotFoundError:                                            # its person's
            scratch = False                                                  # there is none
        except OSError:                                                      # not known: as if it held something
            scratch = True
        return said.get(FLAGS), scratch, _named(said, WORKTREE) is not None

    def _said(self, short_id: str) -> dict[str, object] | None:
        """The object in the job file of `short_id`; None when no file was read whole."""
        if not isinstance(short_id, str) or SHORT_ID.fullmatch(short_id) is None:  # never a path of its own
            return None                                                      # nothing opened
        try:
            data = _read(self._env.config_dir() / "jobs" / short_id)         # the one file, or nothing
        except (OSError, ValueError):                                        # gone, refused, a name the system refuses
            return None                                                      # nothing said
        return None if data is None else _object(data)                       # what is in it


def _read(folder: Path) -> bytes | None:
    """`folder/state.json`'s bytes; None when the folder or the file is a link, the file is not regular, or it is
    over `JOB_BYTES` (checked by `stat` first, and again on what was read)."""
    path = folder / "state.json"                                             # the job's state
    if folder.is_symlink() or path.is_symlink():                             # a link: never followed
        return None                                                          # nothing read
    info = path.stat()                                                       # not a link: the file itself
    if not modes.S_ISREG(info.st_mode) or info.st_size > JOB_BYTES:          # a folder, a pipe, too big
        return None                                                          # nothing read
    data = path.read_bytes()                                                 # small: whole
    return data if len(data) <= JOB_BYTES else None                          # grown meanwhile: refused


def _object(data: bytes) -> dict[str, object] | None:
    """The JSON object a job file's bytes are; None for any other content."""
    try:
        value = json.loads(data)                                             # UTF-8 (or 16, 32) JSON
    except (ValueError, RecursionError):                                     # not JSON, not text, nested too deep
        return None                                                          # not read whole
    return value if isinstance(value, dict) else None                        # a list, a string: not a job file's shape


def _named(said: dict[str, object], field: str) -> str | None:
    """The non-empty string the object holds under `field`, or None."""
    value = said.get(field)                                                  # only some job files have it
    return value if isinstance(value, str) and value else None               # any other kind names nothing

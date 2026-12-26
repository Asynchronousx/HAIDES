"""One file's lines for the Diff tab and the file pane: confined, then git's lines or an untracked
file read as added, capped, each line with its syntax pieces. A part of `usecases/changes`, apart because reading
one file is a job of its own;
`Changes.file_diff` is its public face. The colours are computed in a worker thread (1 MB took 1.6 s on the
loop); an answer for a file the page has left meanwhile is dropped by the page (`js/filepane.js`, `js/diff.js`).
"""
from __future__ import annotations

import asyncio                                                               # the colours, in a worker thread
import posixpath                                                             # path arithmetic: no disk
from typing import Awaitable, Callable, Sequence                             # the status reader; the lines

from ade.adapters.fs_reader import DIR, BinaryFile, FsReader                 # a folder; one not text; the disk
from ade.adapters.highlighter import Highlighter                             # the five syntax classes
from ade.model.changes import Status, StatusReport                           # what git says of the file
from ade.model.difftext import EMPTY, Line, cap_lines, lineless, parse_diff, untracked_as_added  # one file's lines
from ade.model.outside import offered                                        # what another program may open
from ade.model.paths import OutsideRoot, unreadable                          # the checkout itself; a file that is gone
from ade.model.settings import DIFF_MAX_BYTES, DIFF_MAX_LINES                # the caps per file's diff
from ade.model.state import FileDiffState, LineState                         # the page's shapes
from ade.model.session import Row                                            # a session
from ade.usecases._checkout import (CLOSED, NOT_A_REPOSITORY, Checkout, Failed, Locator, git_problem,  # reads,
                                    literal, problem)                        # words

DIFF = ("diff", "--no-color", "--no-ext-diff", "--no-textconv", "--no-renames", "HEAD", "--")  # git's own lines
NOTHING = f"{NOT_A_REPOSITORY}: nothing to compare"                          # the note outside a repository
NO_GIT = "git is not installed: nothing to compare"                          # the note on a machine that has none
UNREAD = "the changes could not be read: nothing to compare"                 # the words when git failed
BINARY_MARK = b"Binary files "                                               # git's line for a binary file
StatusOf = Callable[..., Awaitable[StatusReport]]                            # `git status` of a checkout (and paths)


def unsaid(where: Checkout) -> str | None:
    """What is said in the place of a checkout's changes: None when git answered there and its changes can be read."""
    if where.git_dir is not None:                                            # a repository, and git answered
        return None                                                          # its changes
    if where.missing:                                                        # no git on this machine
        return NO_GIT                                                        # the same words for every folder
    return NOTHING if where.outside else CLOSED if where.closed is not None else UNREAD  # none, not run, or git failed


class FileLines:
    """Reads one file's lines for a row; keeps nothing between calls."""

    def __init__(self, fs: FsReader, locator: Locator, highlighter: Highlighter | None = None):
        """The readers it asks, git through `locator`; with no highlighter every line is one plain piece."""
        self._fs, self._locator, self._highlighter = fs, locator, highlighter  # the outside world

    async def read(self, row: Row, path: str, status_of: StatusOf) -> FileDiffState:
        """`path`'s lines against HEAD: confined, then git's status of that one file, then `git diff HEAD` or the
        untracked read; a conflict, a submodule, a binary file or an unchanged one named, not drawn."""
        where = await self._locator.locate(row)                              # the root it is confined to
        rel = await self._locator.confine(where.root, path)                  # inside, after every link
        if not rel:                                                          # the checkout itself
            raise OutsideRoot("file-diff names a file of the checkout, not the checkout itself")
        said = unsaid(where)                                                 # what stands for its changes, if anything
        if said == UNREAD:                                                   # git failed: an error, with its words
            raise Failed(where.problem or problem(UNREAD))                   # never drawn as an empty file
        if said is not None:                                                 # not a repository, or git is not run there
            answer = await self._state(rel, (), note=said)                   # said, not drawn as empty
            return answer if where.closed is None else {**answer, "raw": where.closed}  # with why, on hover
        report = await status_of(where, rel)                                 # what git says of this one file
        entry = next((e for e in report.entries if e.path == rel), None)     # its record, when it changed
        if entry is None:                                                    # git says nothing of it
            return await self._state(rel, (), note=await self._unnamed(where.root, rel))  # said, not drawn as empty
        if not entry.drawable:                                               # a conflict or a submodule
            return await self._state(rel, (), note=entry.status.value)       # named with its status
        if entry.status is Status.UNTRACKED or report.no_commit:             # git prints nothing for it
            return await self._untracked(where.root, rel)                    # every line added
        ran = await self._locator.ask(where, *DIFF, literal(rel))            # git's own lines
        if ran.code != 0:                                                    # failed or timed out
            raise Failed(git_problem("diff", ran))                           # with git's words
        if any(line.startswith(BINARY_MARK) for line in ran.stdout.split(b"\n")):  # no lines to draw
            return await self._state(rel, (), note=Status.BINARY.value)      # named, not drawn
        lines = parse_diff(ran.stdout)
        if not lines and not ran.cut:                                        # a mode, or an empty new file
            return await self._state(rel, (), note=lineless(ran.stdout))     # said, not drawn as empty
        return await self._capped(rel, lines, ran.cut)                       # up to the caps, the cut stated

    async def _unnamed(self, root: str, rel: str) -> str:
        """What a path is that git names nowhere: unchanged or ignored, or a folder. One that is not there raises
        `OSError` in the app's words: a new file that was deleted, which git never knew."""
        kind = await self._fs.kind_of(posixpath.join(root, rel))             # every link was followed already
        if kind is None:                                                     # deleted since
            raise unreadable(rel, FileNotFoundError())
        return f"{rel}: a folder, not a file" if kind == DIR else "no change against HEAD"

    async def _untracked(self, root: str, rel: str) -> FileDiffState:
        """An untracked file's lines, every one added, read up to the cap; a binary file named, not drawn."""
        try:
            text, cut = await self._fs.read_text(posixpath.join(root, rel), DIFF_MAX_BYTES)  # confined already
        except BinaryFile:                                                   # not text
            return await self._state(rel, (), note=Status.BINARY.value)      # named, not drawn
        if not text and not cut:                                             # no line of it to draw
            return await self._state(rel, (), note=EMPTY)
        return await self._capped(rel, untracked_as_added(text), cut)        # up to the caps, the cut stated

    async def _capped(self, rel: str, lines: tuple[Line, ...], source_cut: bool) -> FileDiffState:
        """The lines up to the caps; how many were left out when that is known (None when the read itself was cut:
        git's output, or the file, was larger than what was read). The lines of a new file are the file: one that is
        cut says whether it can be opened outside the app, as its text does (`usecases/tree`)."""
        kept, capped = cap_lines(lines, DIFF_MAX_LINES, DIFF_MAX_BYTES)      # up to whichever cap comes first
        more = len(lines) - len(kept) if capped and not source_cut else None  # counted, or not known
        answer = await self._state(rel, kept, cut=capped or source_cut, more=more)  # the cut stated
        new = answer["cut"] and all(line.kind == "+" for line in lines)      # nothing of it was there before
        return FileDiffState(**answer, outside=offered(rel)) if new else answer

    async def _state(self, rel: str, lines: Sequence[Line], note: str | None = None, cut: bool = False,
                     more: int | None = None) -> FileDiffState:
        """The answer of `file-diff`: each line with its numbers and its syntax pieces (coloured in a worker
        thread), the cut, or a note."""
        if self._highlighter is None:                                        # one plain piece each: nothing to wait for
            painted = self._painted(rel, lines)                              # at once
        else:                                                                # the colours take time
            painted = await asyncio.to_thread(self._painted, rel, lines)     # off the loop
        return FileDiffState(path=rel, lines=[LineState(kind=x.kind, old=x.old, new=x.new, text=x.text, pieces=p)
                                              for x, p in zip(lines, painted)], cut=cut, more=more, note=note)

    def _painted(self, rel: str, lines: Sequence[Line]) -> list[list[list[str]]]:
        """Each line's `[class, text]` pieces: the new side (context and added lines) highlighted as one text and
        the old side (removed lines) as another, so a line keeps the context of its neighbours; plain without a
        highlighter, or for a line the highlighter gave nothing for."""
        if self._highlighter is None:                                        # no classes: one plain piece each
            return [[["", x.text]] for x in lines]                           # as written
        sides = {side: iter(self._highlighter.tokens(rel, "\n".join(x.text for x in lines if (x.kind == "-") == side)))
                 for side in (False, True)}                                  # the two texts, split by line
        return [[[cls, piece] for cls, piece in next(sides[x.kind == "-"], [])] or [["", x.text]] for x in lines]

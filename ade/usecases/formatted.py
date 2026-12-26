"""A file with two views (`model.file_views`) as the pane draws it formatted: its text, read as `file` reads it, given to
the maker its row names, its blocks of code split by the highlighter. Read-only. A file longer than what is read is not
made into pieces: half a file is no page. The making and the colours run in a worker thread: 1 MB written against the
Markdown parser took it 1.5 s. No view is known here by its name.
"""
from __future__ import annotations

import asyncio                                                               # the worker thread
import posixpath                                                             # a file's name

from ade.adapters.fs_reader import FsReader                                  # the disk
from ade.adapters.highlighter import Highlighter                             # the five syntax classes
from ade.model.file_views import TABLE, TwoViews, two_views                  # who makes a file's pieces
from ade.model.markdown import Block                                         # a piece that may hold code
from ade.model.paths import unreadable                                       # a refusal's words
from ade.model.session import Row                                            # a session
from ade.model.settings import FILE_MAX_BYTES                                # what is read of a file
from ade.model.state import FormattedState                                   # the answer
from ade.model.views.shape import Made, NotFormatted, Source                 # what a maker is given and makes
from ade.usecases.changes import Changes                                     # the root, confinement
from ade.usecases.checkout_file import read_file                             # the one way to a file's text

ONE_VIEW = "it has no other view"                                            # a name no row takes


def _over(most: int) -> str:
    """Why a long file stays text."""
    return f"over {most // 1024 ** 2} MB"                                    # what is read of one


class Formatted:
    """The files with two views of any named session's checkout, as pieces. `usecases.tree.Tree` builds it, on its own
    reader."""

    def __init__(self, fs: FsReader, highlighter: Highlighter, changes: Changes):
        """Nothing is read until a call."""
        self._fs, self._highlighter, self._changes = fs, highlighter, changes

    async def read(self, row: Row, path: str) -> FormattedState:
        """The file at `path` (relative to the row's checkout) as pieces; its links are read from the folder it lies in
        once every link of the path is followed. With no pieces: a file that is not text is named (`note`), and one that
        cannot be formatted says why (`why`). Its view is told by the name asked for, as the pane's switch is."""
        view = TABLE.get(two_views(path) or "")                              # its row
        if view is None:                                                     # no switch leads here
            return _none(path, why=ONE_VIEW)                                 # nothing read
        most = view.most or FILE_MAX_BYTES                                   # as much as its view takes
        try:
            read = await read_file(self._fs, self._changes, row, path, most)  # confined, bounded
        except OSError as error:                                             # gone, unreadable, a loop of links
            raise unreadable(path, error) from None                          # never the system's raw words
        if read.note is not None:                                            # not text, a folder
            return _none(path, note=read.note)                               # said
        if read.cut:                                                         # more is there than was read
            return _none(path, cut=True, why=_over(most))                    # its text
        try:
            made = await asyncio.to_thread(self._made, view, _seen(read.relative, path), read.text)  # off the loop
        except NotFormatted as error:                                        # broken, or too much once drawn
            return _none(path, why=str(error))                               # its text, and why
        answer = FormattedState(path=path, draw=view.draw, blocks=made.blocks, lines=made.lines, cut=False,
                                more=made.more, note=None)                   # as the page takes it
        return answer if made.data is None else FormattedState(**answer, data=dict(made.data))  # its own drawer's

    def _made(self, view: TwoViews, path: str, text: str) -> Made:
        """In a worker thread: the pieces of `text`, their code coloured."""
        made = view.make(Source(text, path))                                 # raises `NotFormatted` alone
        self._colour(made.blocks)                                            # in place
        return made                                                          # as the page takes it

    def _colour(self, blocks: list[Block]) -> None:
        """Each block of code split into the lines and the five classes a file's text has, wherever it stands: `lines`
        in the place of `text`. Its language is a file name (`model.markdown.targets.name_of`)."""
        for block in blocks:                                                 # from the top
            if block["kind"] == "code":                                      # a fence, an indented block, a front matter
                lines = self._highlighter.tokens(block["name"], block.pop("text"))  # by its language, or plain
                block["lines"] = [[[cls, piece] for cls, piece in line] for line in lines]  # as `file` answers
            for item in block.get("items", ()):                              # a list's
                self._colour(item["blocks"])                                 # each item's own
            self._colour(block.get("blocks", []))                            # a quote's


def _seen(relative: str, path: str) -> str:
    """Where the file lies, for its own links, under the name it was asked by, for what its ending says."""
    return posixpath.join(posixpath.dirname(relative), posixpath.basename(path))  # a link `a.tsv` to `data/one`


def _none(path: str, note: str | None = None, why: str | None = None, cut: bool = False) -> FormattedState:
    """No pieces for `path`: what it is, or why its text is shown."""
    answer = FormattedState(path=path, draw="", blocks=[], lines=0, cut=cut, more=False, note=note)  # nothing to draw
    return answer if why is None else FormattedState(**answer, why=why)      # said by the pane

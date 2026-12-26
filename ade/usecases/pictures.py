"""A picture of a session's checkout as the pane shows it: a PNG, a JPEG, a GIF or a WebP file, told by its first bytes,
never by its name (`model.picture`). Read-only, confined as every file of the pane is, and refused in words when the file
or the picture is too large: its size is read from its own header before any of it reaches the page.
"""
from __future__ import annotations

import asyncio                                                               # the worker thread
import base64                                                                # bytes as text, for the answer

from ade.adapters.fs_reader import BinaryFile, FsReader                      # the disk; a pipe, a device
from ade.model.paths import unreadable                                       # a refusal's words
from ade.model.picture import HEAD_BYTES, PICTURE_MAX_BYTES, PICTURE_MAX_PIXELS, in_words, kind_of, picture_of
from ade.model.session import Row                                            # a session
from ade.model.state import PictureState                                     # the answer
from ade.usecases.changes import Changes                                     # the root, confinement
from ade.usecases.checkout_file import place                                 # where the file stands


class Pictures:
    """Pictures of any named session's checkout. `usecases.tree.Tree` builds it, on its own reader."""

    def __init__(self, fs: FsReader, changes: Changes):
        """Nothing is read until a call."""
        self._fs, self._changes = fs, changes                                # the disk; the checkout

    async def read(self, row: Row, path: str) -> PictureState:
        """The picture at `path` (relative to the row's checkout), whole. A picture that is not shown has a note that
        says why; any other file, a folder or a pipe has none: what `file` says of it stands."""
        try:
            _relative, full = await place(self._changes, row, path)          # inside the checkout, links followed
            head, _cut = await self._fs.read_bytes(full, HEAD_BYTES)         # its first bytes alone
            if kind_of(head) is None:                                        # a program, an archive, a text
                return _answer(path)                                         # no picture
            data, cut = await self._fs.read_bytes(full, PICTURE_MAX_BYTES)   # whole, up to the bound
        except (BinaryFile, IsADirectoryError):                              # a pipe, a folder
            return _answer(path)                                             # no picture
        except OSError as error:                                             # gone, unreadable, a loop of links
            raise unreadable(path, error) from None                          # never the system's raw words
        if cut:                                                              # more was there
            return _answer(path, note=f"a picture over {PICTURE_MAX_BYTES // 2 ** 20} MB, not shown")  # said
        return await asyncio.to_thread(_made, path, data)                    # off the loop


def _made(path: str, data: bytes) -> PictureState:
    """In a worker thread: the answer for a file read whole, its size read from its own bytes."""
    picture = picture_of(data)                                               # as its header says
    if picture is None:                                                      # broken, cut, or changed since its first look
        return _answer(path, note="a picture whose size cannot be read, not shown" if kind_of(data) else None)
    if picture.pixels > PICTURE_MAX_PIXELS:                                  # small on disk, huge once drawn
        return _answer(path, note=f"a picture over {PICTURE_MAX_PIXELS // 10 ** 6} million pixels, not shown")  # said
    return PictureState(path=path, kind=picture.kind, width=picture.width, height=picture.height,  # as the page takes it
                        words=in_words(picture.width, picture.height, len(data)), data=base64.b64encode(data).decode("ascii"),
                        note=None)


def _answer(path: str, note: str | None = None) -> PictureState:
    """No picture for `path`; with a note, why."""
    return PictureState(path=path, kind=None, width=0, height=0, words="", data="", note=note and f"{path}: {note}")

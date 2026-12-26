"""The file a pick brings back, shown in its mode. A follower of the selected row (`usecases.followers.Follower`),
after the Diff tab's in the same group (`launcher.build`), so that the file pane's one rule (`usecases.filepane.
pane_for`) reads the picked session's Diff tab as just read. A file no longer on disk in the checkout Files shows for
that session (`Changes.on_disk`: the `FsReader.resolve` port, under the session's pick) is closed
(`model.view.close_file`), with no words.

It acts only when the view has a file open whose panel is not pushed (a pick that brought it back, or a start); a
re-root that finds the file's panel there (a conversation followed to its new key) changes nothing, and so does a
re-root of nothing. It names no panel in `panels.pending`. Between the pick's push and this panel the page draws the
pane's head with an empty body; a file that is gone opens and closes at once.
"""
from __future__ import annotations

from ade.model.session import Row                                            # the row followed
from ade.model.view import close_file                                        # a file that is gone
from ade.usecases.changes import Changes                                     # the file on disk, under the pick
from ade.usecases.filepane import pane_for                                   # the file pane's one rule
from ade.usecases.view import ViewHub                                        # the view; the pushed panels


class FileBack:
    """One per backend: the open file's panel after a re-root of the selected row."""

    def __init__(self, hub: ViewHub, changes: Changes):
        """Nothing held: every answer is read from the view and the tree as they are."""
        self._hub, self._changes = hub, changes                              # the view; the checkout's files

    async def follow(self, row: Row | None) -> None:
        """`row`'s open file: its panel by the one rule when it is on disk, else closed. Nothing when no file is
        open, when its panel is pushed already, or when the selection or the file moved during the read."""
        path = self._hub.view.file                                           # the file the view shows
        panel = self._hub.state()["panels"]["file"]                          # its facts, if pushed
        if row is None or path is None or (panel is not None and panel["path"] == path):  # nothing to bring
            return                                                           # as it is
        there = await self._changes.on_disk(row, path)                       # under the session's pick
        if self._hub.view.selected != row.key or self._hub.view.file != path:  # moved meanwhile
            return                                                           # the next re-root takes it
        if there:                                                            # still on disk
            self._hub.put("panels.file", pane_for(self._hub, path))          # its mode, pushed
        else:                                                                # gone from that folder
            self._hub.apply(close_file)                                      # closed, no words

    def let_go(self) -> None:
        """Nothing to forget: `Sessions.let_go` puts the file's panel None itself."""

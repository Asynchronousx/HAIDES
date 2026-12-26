"""How a source learns which session of its CLI a terminal shows, in the way the CLI's file names (`[id]`): told by the
program there, or else found by the title the terminal has for it (`usecases/held_finder`), in the list the CLI prints
or in a file it keeps beside what it tells. What the program says always wins: nothing is looked for then.

The file is only read, its end alone, and only while an id is wanted: for a session that has just been started or was
opened without one, and once a terminal that was opened by an id shows another title.
"""
from __future__ import annotations

from typing import Callable, Collection                                      # who is told; the ids of other rows

from ade.adapters.clock import Clock                                         # the time between two looks
from ade.model.cli_description import LIST, Description                      # what its file says
from ade.model.held.ids import NotListed, listed, named, reported, told      # what is said, and written down
from ade.model.terminal.safe_text import one_line                            # a name as a title is made safe
from ade.usecases.held_account import HeldAccount                            # its list, its file
from ade.usecases.held_finder import HeldFinder                              # the look for a title
from ade.usecases.held_view import HeldView                                  # a session's terminal


class HeldIds:
    """The ids of the sessions of one CLI on one account."""

    def __init__(self, described: Description, account: HeldAccount, clock: Clock,
                 found: Callable[[str, str | None], None]):
        """Nothing is asked. `found` is told a row's key and its id, None when nobody can say, for a CLI whose sessions
        are looked for."""
        self._described, self._account = described, account                  # its file; what is asked of its program
        lists = described.ids.source == LIST                                 # all of them, when it is asked
        self._look = self._printed if lists else self._written if described.ids.file is not None else None
        self._finder = HeldFinder(self._look, lists, clock, found) if self._look is not None else None  # the others say
                                                                             # it themselves

    async def before(self, key: str, new: bool, own: str | None) -> None:
        """A terminal is about to open for this row, by the id `own` or by none; `new`: a session starts there."""
        if self._finder is not None:                                         # what is there before it
            await self._finder.before(key, new and own is None, own)

    async def called(self, name: str, others: Collection[str]) -> str | None:
        """The id of a session that has no terminal, by the person's own first words (`name`): the app may have ended
        before its id was known. None unless one session alone is written down under them, `others` left out."""
        titles = await self._look() if name and self._look is not None else None
        try:
            return listed({id: title for id, title in (titles or {}).items() if id not in others}, one_line(name), None,
                          (), False)
        except NotListed:
            return None

    def said(self, view: HeldView) -> tuple[str, str | None] | None:
        """The id that the program in this terminal gives its session, and the folder where it says that too, as the
        program writes it; None while it says none. A person may have gone on to another session there."""
        found = told(self._described.ids, view.named)
        return self._reported(view) or (None if found is None else (found, None))

    def hear(self, key: str, view: HeldView, own: str | None) -> bool:
        """What a terminal says is another; `own` is the id its row goes by. Whether that is still the session it shows,
        for all anybody knows. What is found is told later."""
        if self._finder is None:                                             # its program says when it is another
            return True
        if self._reported(view) is not None:                                 # nobody knows it better
            self._finder.rest(key)
            return True
        return self._finder.hear(key, view.name, own, view.left, view.begun)

    def forget(self, key: str) -> None:
        """The terminal is gone."""
        if self._finder is not None:
            self._finder.forget(key)

    def close(self) -> None:
        """The app ends: nothing is looked for any more."""
        if self._finder is not None:
            self._finder.close()

    # ---- inside ---------------------------------------------------------------------------------------------------
    def _reported(self, view: HeldView) -> tuple[str, str | None] | None:
        """The id in what the program says it can be brought back with, and its folder."""
        for resume in reversed(view.resumes.kept):                           # the latest first
            found = reported(self._described, resume.argv)
            if found is not None:                                            # a line the app would run itself
                return found, resume.cwd
        return None

    async def _printed(self) -> dict[str, str] | None:
        """The sessions in the list the CLI prints; None when it fails."""
        printed = await self._account.printed(self._described.ids.listed)
        return None if printed is None else self._described.ids.titles(printed)

    async def _written(self) -> dict[str, str] | None:
        """The latest sessions in the file the CLI keeps; None when it cannot be read."""
        lines = await self._account.last_lines(self._described.ids.file.path)
        return None if lines is None else named(self._described.ids, lines)

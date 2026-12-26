"""A text put in the selected session's input: a file's reference by a press in the file pane (`reference`), the paths of
files dropped on its terminal (`dropped`), the first words for a session that leads (`words`). The checks, and the text the page then types.

Nothing here writes to a pty. The page types the text through its own terminal, as a paste of the person's, so the
two ways bytes reach a session stay the only two (the page's input, the `keys` command). What this module answers is
whether it may: `model.input_text.input_refusal` over the pane as pushed and the row as the list shows it at that
moment, read for this press, never the last poll's (an approval may have come since). The answer is given with no
wait after that read, so that what was checked is as fresh as it can be.

A dropped file may lie anywhere: the desktop gave its path, and nothing of it is read. A reference's file is confined
as every read is (`Changes.confine`, links followed) and must be there. Its path is written as
the session's own folder sees it; under another worktree picked in Files, absolute. When the text may be typed the
session comes back in sight first (its tab, `main`, beside the file): a text nobody sees is a trap.

Built from what `usecases.commands.table.Deps` carries, so the launcher is untouched.
"""
from __future__ import annotations

import posixpath                                                             # a path of the checkout, lexically
from typing import Callable, Sequence, TypedDict                                  # a drop's paths; the answer's shape

from ade.model.driving import PtyKind                                        # what the pane runs
from ade.model.input_text import InputFacts, NotTyped, dropped, in_sight_of, input_refusal, reference  # the rule, the texts
from ade.model.paths import OutsideRoot, unreadable                          # a path that leaves it; the app's words
from ade.model.session import Row                                            # a session
from ade.model.view import Tab, View, set_tab, show_subagent                 # the session back in sight
from ade.usecases.changes import Changes                                     # confinement to the checkout
from ade.usecases.file_acts import checkout_path                             # a path in one spelling, inside
from ade.usecases.listing import fresh_row                                   # one row read again, now
from ade.usecases.sessions import Sessions                                   # the rows; pushed again
from ade.usecases.sources import Sources                                     # the CLI a session runs on
from ade.usecases.view import ViewHub                                        # the selection; the pane as pushed


class InputAnswer(TypedDict):
    """The answer of `reference`: what the page types into the session's input, never sent."""
    text: str


class DropAnswer(TypedDict):
    """The answer of `dropped`: one text for each file, which the page types each as a paste of its own, never sent."""
    texts: list[str]


def in_sight(view: View) -> View:
    """The session shown: its tab, `main`, and the centre beside the open file when the file stands alone (each of the
    two transitions brings the centre back)."""
    return show_subagent(set_tab(view, Tab.SESSION), None)                   # the terminal, not a transcript


class InputText:
    """Gives a text when it may be typed into the selected session."""

    def __init__(self, hub: ViewHub, sources: Sources, sessions: Sessions, changes: Changes):
        """Nothing is read until a text is asked for."""
        self._hub, self._sources = hub, sources                              # the pane; who lists a session
        self._sessions, self._changes = sessions, changes                    # the rows as shown; the checkout

    async def reference(self, path: str, first: int, last: int | None = None, old: bool = False) -> InputAnswer:
        """`path:first` or `path:first-last` for the selected session's input, once every check passed; the session
        is then in sight. `old`: lines of the file before its change, which may be gone since. Refused with why (`ValueError`, `OSError`): a file out of the checkout or not there, a name
        or a line that cannot be written, a session that waits for an answer, a pane that does not show it; no session
        selected: `LookupError`."""
        row = self._row()                                                    # the selected session
        text = reference(await self._seen_from(row, path, old), first, last, old)  # confined
        await self._let_in(row)                                              # the whole rule
        return InputAnswer(text=text)                                        # the page types it

    async def dropped(self, paths: Sequence[str]) -> DropAnswer:
        """The paths of files dropped on the terminal, for the selected session's input, under the same rule. Refused
        with why (`ValueError`): a name that cannot be written, a session that waits for an answer, a pane that does not
        show it; no session selected: `LookupError`."""
        row, texts = self._row(), dropped(paths)                             # nothing of theirs is read
        await self._let_in(row)                                              # all of them, or none
        return DropAnswer(texts=texts)                                       # the page types them, one after the other

    async def words(self, key: str, of: Callable[[Row], str]) -> InputAnswer:
        """What `of` gives for the selected session, which is to be `key`, for its input, under the same rule."""
        row = self._row()
        if row.key != key:                                                   # another one came in front meanwhile
            raise ValueError(NotTyped.MOVED.value)
        text = of(row)
        await self._let_in(row)
        return InputAnswer(text=text)

    async def _let_in(self, row: Row) -> None:
        """The whole rule for the input of `row`, refused with why (`ValueError`); the session is then in sight."""
        source = self._sources.of(row.key)                                   # the CLI it runs on
        listed, readable = await fresh_row(source, row)                      # its list now, for this press
        told = source.source.can.waiting                                     # whether that list tells each wait
        refusal = input_refusal(self._facts(row, listed, readable, told))    # the whole rule, nothing awaited after
        if refusal is not None:                                              # not now
            raise ValueError(refusal.value)                                  # said; nothing moved
        self._hub.apply(in_sight)                                            # saved, pushed
        self._sessions.put_rows()                                            # the Diff numbers seen, or not, at once

    def _row(self) -> Row:
        """The selected row as the person sees it; a `LookupError` when none is."""
        key = self._hub.view.selected                                        # the shared selection
        row = next((r for r in self._sessions.shown_rows() if r.key == key), None)  # listed, or drawn asleep
        if row is None:                                                      # nothing selected
            raise LookupError("no session is selected")                      # said
        return row                                                           # the session

    def _facts(self, row: Row, listed: Row | None, readable: bool, told: bool) -> InputFacts:
        """The rule's facts: the pane as pushed now, the row as just listed, what its list can say."""
        pane = self._hub.state()["terminal"]                                 # what every page draws
        kind = PtyKind(pane["kind"]) if pane["kind"] is not None else None   # what runs in it
        return InputFacts(row=row, selected=self._hub.view.selected, pty=kind, attached=pane["session"],
                          alive=pane["alive"], covered=pane["card"] is not None, told=told, readable=readable,
                          listed=listed)                                     # nothing else is weighed

    async def _seen_from(self, row: Row, path: str, gone: bool = False) -> str:
        """`path` (relative to the checkout, as the pane shows it) as the session's folder sees it, once it is known
        to lie inside the checkout, links followed, and to be there, unless it may be `gone`."""
        clean = checkout_path(path, "reference", self._hub.host)             # one spelling, before any read
        try:
            await self._changes.confine(row, clean)                          # every link followed
        except OutsideRoot as error:                                         # a link that leads out
            raise ValueError(f"{path} lies outside the checkout") from error  # its target is not named
        except OSError as error:                                             # a loop of links, refused
            raise unreadable(path, error) from None                          # in the app's words
        if not gone and not await self._changes.on_disk(row, clean):                      # deleted meanwhile
            raise unreadable(path, FileNotFoundError())                      # nothing to point at
        if self._changes.shown_folder(row) != row.cwd:                       # another worktree is shown in Files
            return posixpath.join(await self._changes.root(row), clean)      # absolute: another folder's file
        return in_sight_of(clean, await self._changes.confine(row, row.cwd))  # from the folder's place in it

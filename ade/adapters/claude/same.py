"""How one account of Claude Code goes on with the very conversation of another (`SameConversation`): its text gets a
name in this account's folder (`second_name`), and `claude` takes it up by its id.

Measured with 2.1.358 on 24 December 2026: by its id a session is «backgrounded» under that id, with the options of the
line, when this account has no row of it; when it has one that rests, a line with no option wakes that row with the
options it was kept with, and a line with any option starts a copy under a new id. So what a row was kept with is read
before (`stood`), and nothing here is given an option that would make a copy.
"""
from __future__ import annotations

import asyncio                                                               # the disk off the loop
from dataclasses import dataclass, replace                                   # what a text's two names are
from pathlib import Path                                                     # the text
from typing import Callable                                                  # whether the account may be used

from ade.adapters.claude import second_name                                  # the one that writes a name
from ade.adapters.claude.cli import ClaudeCli                                # the lines
from ade.adapters.claude.conversations import ClaudeConversations            # the text, and what it says
from ade.model.claude.options import more, unlike, worded                    # every other option of its start
from ade.model.claude.saved import saved                                     # the options a row was kept with
from ade.model.claude.standing import BYPASS, careful                        # its mode
from ade.model.command_line import CommandLine                               # a line
from ade.model.row import Row                                                # a session
from ade.model.same_conversation import Goes, Stood                          # which text; what it is taken up with
from ade.model.settings import launch_settings                               # the palette's
from ade.model.source import Resume                                          # where, and in which colours


@dataclass(frozen=True)
class _Names:
    """The text of one conversation under both accounts, as the last `take` left it."""
    file: Path                                                               # where it came from
    here: Path                                                               # its name in this account
    aside: frozenset[str]                                                    # what stood aside of it before
    failed: OSError | None = None                                            # why its tasks stayed behind


class ClaudeSame:
    """`SameConversation` for one account."""

    def __init__(self, cli: ClaudeCli, conversations: ClaudeConversations, usable: Callable[[], None],
                 aside: Callable[[], Path]):
        """`usable` refuses while it is not known that the account's folder is its own; `aside` is the app's own folder
        for tasks that were ended in another account. Nothing is read."""
        self._set_aside = aside
        self._cli, self._talk, self._usable = cli, conversations, usable
        self._names: dict[str, _Names] = {}                                  # by the conversation, for `whole`

    async def file(self, conversation: str) -> str | None:
        """Its text here, under whichever folder."""
        return await self._talk.file_of(conversation)

    async def shares(self, file: str) -> bool:
        """Whether it stands here too: `second_name.shared`. No text of that name is a plain no, also while it is not known
        whose folder it is; one that is there is the account's only once its CLI said so."""
        if not await asyncio.to_thread(second_name.names_of, self._home(), Path(file).stem):
            return False
        self._usable()
        return await asyncio.to_thread(second_name.shared, Path(file), self._home())

    async def holds(self, file: str) -> bool:
        """`second_name.held`."""
        self._usable()
        return await asyncio.to_thread(second_name.held, Path(file), self._home())

    async def fits(self, file: str) -> None:
        """Nothing is written: `ValueError` when this account has another version of the conversation in `file`."""
        self._usable()
        await asyncio.to_thread(second_name.looked, Path(file), self._home())

    async def take(self, file: str, folder: str) -> None:
        """The text in `file` has its name here, for a session in `folder`, and its list of tasks is here as it stands
        there. Tasks that cannot be copied stop no move: `helped` says why."""
        self._usable()                                                       # never in another account's folder
        path, home = Path(file), self._home()

        def names() -> _Names:
            """Both of them, and what lies aside already."""
            newer = second_name.looked(path, home) is Goes.THERE             # it went on here: so did its tasks
            here, failed = second_name.named(path, home, folder), None
            try:
                newer or (second_name.ended(path, here, self._set_aside()), second_name.listed(path, here))
            except OSError as error:                                         # a full disk, a folder that refuses
                failed = error
            return _Names(path, here, self._aside(path), failed)
        self._names[path.stem] = await asyncio.to_thread(names)

    async def whole(self, conversation: str) -> bool:
        """Whether the text is still one under the names that the last `take` left, and nothing of it was put aside
        since. True for one that this run of the app has not taken."""
        names = self._names.get(conversation)
        if names is None:
            return True

        def looked() -> bool:
            """Where its CLI has it now: a `/cd` moves its name to another folder's."""
            now = next(iter(second_name.names_of(self._home(), conversation)), names.here)
            return second_name.whole(names.file, now) and self._aside(names.file) <= names.aside
        return await asyncio.to_thread(looked)

    async def stood(self, row: Row, file: str | None = None) -> Stood:
        """What this account takes `row` up with. `file`: its text too, for the conversation as it was left: its last word
        on the effort counts, and of the two words on the mode the more careful one."""
        self._usable()
        jobs = self._talk.jobs                                               # None: nothing can be known
        kept = None if jobs is None or row.id is None else await asyncio.to_thread(jobs.kept, row.id)
        flags, scratch, tree = kept if kept is not None else (None, True, True)  # not known: never taken away
        known = None if kept is None else more(flags)                        # everything else it was started with
        stood = replace(Stood(folder=row.cwd, keeps=scratch or tree, more=known), **saved(flags))
        if file is None:
            return stood
        mode, effort = await self._talk.stood(file)
        mode, other = careful(stood.mode, mode)                              # after a hard kill the two differ
        return replace(stood, mode=mode, other=other, effort=effort or stood.effort)

    def first_line(self, resume: Resume, stood: Stood) -> CommandLine:
        """`claude --bg --resume <id> …` with what the conversation stands in, for an account that has no row of it."""
        self._usable()
        settings = launch_settings(resume.palette, resume.worktree)          # as its start's
        return self._cli.go_on_argv(resume.conversation, resume.folder, settings, resume.label, stood.mode, stood.model,
                                    stood.effort, stood.more or ())

    def copy_line(self, resume: Resume, file: str, stood: Stood) -> CommandLine:
        """`claude --bg --resume <file> --fork-session …`, with all of it too; the mode that skips every question is never
        named for a copy."""
        self._usable()
        settings = launch_settings(resume.palette, resume.worktree)          # as its start's
        mode = None if stood.mode == BYPASS else stood.mode                  # its person's own act, there
        return self._cli.carry_argv(file, resume.folder, settings, resume.label, mode, stood.effort, stood.model,
                                    stood.more or ())

    def unlike(self, now: Stood, kept: Stood) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """`model.claude.options.unlike`, each option in words."""
        wider, fewer = unlike(now.more or (), kept.more or ())               # both known: asked before
        return tuple(map(worded, wider)), tuple(map(worded, fewer))

    def wake_line(self, row: Row) -> CommandLine:
        """The row that rests here, with the options it was kept with: `claude --bg --resume <id>` alone. A row that
        began with another conversation (`/clear`) is not found by this one's id: a second row would begin, with the
        account's own options. That one is restarted as itself, which goes on in this conversation."""
        self._usable()
        if row.session_id.startswith(row.id):                                # the row that this conversation's id names
            return self._cli.go_on_argv(row.session_id, row.cwd)
        return self._cli.restart_argv(row.id, row.cwd)

    async def helped(self, conversation: str) -> int:
        """What its helpers wrote, and the copies of files it changed, have their names here too, after `take`; how many
        files. `OSError` also for the tasks that `take` could not bring."""
        names = self._names.get(conversation)
        if names is None:
            return 0
        count = await asyncio.to_thread(second_name.helped, names.file, names.here)
        if names.failed is not None:
            raise names.failed
        return count

    async def drop_aside(self, conversation: str) -> int:
        """What was set aside of it in the app's own folder is deleted; how many files."""
        return await asyncio.to_thread(second_name.drop_aside, self._set_aside(), conversation)

    def _home(self) -> Path:
        """The account's config folder, as it is set now."""
        return Path(self._talk.folder())

    def _aside(self, file: Path) -> frozenset[str]:
        """What lies aside of the conversation, in this account and in the one that `file` is of."""
        homes = {self._home(), file.parent.parent.parent}
        return frozenset(name for home in homes for name in second_name.orphans(home, file.stem))

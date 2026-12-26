"""What a move to another account asks before anything is done (`usecases/carry`): the account can be used, the lists were
read, the conversation is on the disk, and whoever is at work was told that it is cut short. Each refusal is one line.
"""
from __future__ import annotations

from ade.adapters.source_port import SessionSource                           # an account
from ade.model.carry import Under, at_work                                   # one move
from ade.model.record import Origin                                          # what a session came with
from ade.model.same_conversation import AS_COPY                              # what is said of a copy
from ade.model.session import Row, to_stop                                   # a session
from ade.model.session_name import shown_name                                # as the list calls it
from ade.model.source import LOGIN, conversation_of, own_row                 # a row across the accounts
from ade.usecases.carry_same import OnlyCopy, Same                                     # one that goes on as itself
from ade.usecases.carry_steps import READS, NotMoved, Steps, words_of        # the small reads

AT_WORK = "{name} is at work: it is stopped here first, and what is under way is cut short. Ask again to do it"
UNSENT = "{name} has words in its terminal that were not sent, and they would not come along: send them or copy them " \
    "first, or change its account once more to leave them"
ELSEWHERE = "{name} is open in another terminal: bring it here first, then change its account"
NO_CONVERSATION = "{name} has nothing to take along yet: start one with {label} instead"
NOT_THERE = "{label} is no other account of {cli}: choose one of the accounts under the name at the top right"
CANNOT = "{label} cannot go on with a conversation of another account: start a new session with it instead"
SIGNED_OUT = "nobody is signed in to {label}: sign in there first, then change the account"
UNUSABLE = "{label} cannot be used now: {why}. Choose another account, or try again later"
OPENING = "another session is being opened just now: try again in a moment"
WAKES = "«{name}» is being opened just now: try again once it runs"
UNREADABLE = "the conversation of {name} could not be read ({why}): try again, or start a new session"
UNREAD = "the list of {label} could not be read, so nothing was changed: try again in a moment"

COPY_S = 30.0                                                                # a line to read, and a menu to open again


class AtWork(NotMoved):
    """It is at work, and nobody has said yet that it may be cut short."""


class Checks:
    """The questions, each asked now."""

    def __init__(self, steps: Steps, same: Same):
        """Nothing is asked yet."""
        self._s, self._a, self._same = steps, steps.a, same                  # the small reads; the parts; as itself
        self._words = "", 0.0                                                # whose words were asked about, and when
        self._offered = "", "", 0.0                                          # a move that only a copy could make, and when

    async def checked(self, row: Row, to: str, stop: bool) -> Under:
        """Whether `row` can move to the account `to`, and what the move knows; `NotMoved` in words otherwise."""
        here, there, name = self._a.sources.of(row.key), self._a.sources.of(to), shown_name(row)
        whose = there.source
        if whose.id == here.source.id or whose.cli != here.source.cli:       # the same one, or another CLI
            raise NotMoved(NOT_THERE.format(label=whose.label, cli=here.source.cli_label or here.source.label))
        if not (whose.can.carry and here.source.can.carry):
            raise NotMoved(CANNOT.format(label=whose.label))
        if row.kind != "background" and not row.recorded:
            raise NotMoved(ELSEWHERE.format(name=name))
        if self._a.wake is not None and self._a.wake.busy() is not None:     # it may be this one
            raise NotMoved(OPENING)
        await self.usable(there)
        row = await self._now(row, to, whose.label)
        if at_work(row) and not stop:
            raise AtWork(AT_WORK.format(name=name))
        await self._sent(row, name)
        file, first = await self._file(here, row)
        records = [self._a.sessions.record_of(key) for key in (row.key, to)]
        if file is None or None in records or records[0].entry(row.session_id) is None:  # nothing would come along
            raise NotMoved(NO_CONVERSATION.format(name=name, label=whose.label))
        same = self._same.can(row.key, to) and self.origin(row) is None      # a copy with no prompt yet goes on as one
        copy = same and self._copies(row.key, to)                            # its person's second press, said what for
        if copy:
            await self._same.alone(row)
        elif same:                                                           # nothing is stopped for one that cannot
            await self._fits(row, to, file)
        whole = {"same": same and not copy, "note": AS_COPY.format(label=whose.label) if copy else ""}
        return Under(row.key, conversation_of(row), whose.id, row.cwd, file, to_stop(row) and not row.recorded,
                     int(self._a.clock.now() * 1000), name_of(row), self._s.known(to), first,
                     place=await self.place(row), **whole)

    async def _sent(self, row: Row, name: str) -> None:
        """`NotMoved` where words of the person's wait in its terminal: they end with its program. A second press within
        `COPY_S` is their word that these may go."""
        if self._a.unsent is None or not await self._a.unsent.waits(row):
            return
        (asked, at), self._words = self._words, (row.key, self._a.clock.monotonic())
        if asked != row.key or self._a.clock.monotonic() - at >= COPY_S:
            raise NotMoved(UNSENT.format(name=name), "")
        self._a.unsent.over(row.key)

    async def _fits(self, row: Row, to: str, file: str) -> None:
        """`Same.fits`; where only a copy would do, a second press within `COPY_S` is its person's word for one."""
        try:
            await self._same.fits(row, to, file)
        except OnlyCopy:
            self._offered = row.key, to, self._a.clock.monotonic()           # which was asked, and when
            raise

    def _copies(self, key: str, to: str) -> bool:
        """Whether that was said of this very move a moment ago; once."""
        (offered, there, at), self._offered = self._offered, ("", "", 0.0)   # said once
        return (offered, there) == (key, to) and self._a.clock.monotonic() - at < COPY_S

    async def _now(self, row: Row, to: str, label: str) -> Row:
        """The row as both lists say it now. One that a pane is attached to, or was a moment ago, runs, whatever its
        list says yet: it is waited for, and does not move while that is not known."""
        await self._a.sessions.poll_of((row.key, to))
        for _ in range(READS):
            now = self._s.listed(row.key)
            pane = self._s.shows(row.key)                                    # its own window's, or the main one
            mine = pane is not self._a.terminal or self._a.hub.view.selected == row.key  # which shows one session
            attached = mine and pane.attach_pid is not None
            if now is None or to_stop(now) or not (attached or self._a.lifecycle.stops.waking(now)):
                break
            await self._s.again(row.key)
        else:                                                                # nobody knows what comes of it
            raise NotMoved(WAKES.format(name=shown_name(row)), "")
        now = self._s.row(row.key)
        if now is None or any(map(self._a.sessions.problem, (row.key, to))):  # gone, or not known
            raise NotMoved(UNREAD.format(label=label))
        return now

    async def usable(self, there: SessionSource) -> None:
        """The account is signed in, or its person uses it with nobody signed in; and its program is there."""
        verdict = (await there.check()).verdict                              # asked now: it may have changed
        if verdict is None or (verdict.lacks == LOGIN and self._a.unsigned(there.source.id)):
            return
        words = SIGNED_OUT if verdict.lacks == LOGIN else UNUSABLE
        raise NotMoved(words.format(label=there.source.label, why=verdict.line))

    async def place(self, row: Row) -> str:
        """Its folder with every link followed; refused in words when it is gone or cannot be entered."""
        try:
            return await self._a.lifecycle.entered(row.cwd)
        except ValueError as error:
            raise NotMoved(f"{shown_name(row)}: {error}. It works in that folder: put it back, then try again") from error

    async def _file(self, here: SessionSource, row: Row) -> tuple[str | None, str]:
        """Where the conversation stands, and whose it is: its CLI's own file of it, or, while it had no prompt since it
        came, the one it came with."""
        if row.session_id is None:                                           # known by its process only
            return None, ""
        try:
            own = await here.carries(own_row(row))
        except (OSError, ValueError) as error:                               # its history cannot be read
            raise NotMoved(UNREADABLE.format(name=shown_name(row), why=words_of(error))) from error
        origin = self.origin(row)
        return (own, conversation_of(row)) if own or origin is None else (origin.file, origin.conversation)

    def origin(self, row: Row) -> Origin | None:
        """What it came with; None: it is no such session."""
        record = self._s.record(row.key)
        entry = None if record is None or not row.session_id else record.entry(own_row(row).session_id)
        return None if entry is None else entry.origin

    async def written(self, new: Row) -> bool:
        """Whether its CLI has a file of its own for the one that came."""
        try:
            return await self._a.sources.of(new.key).carries(own_row(new)) is not None
        except (OSError, ValueError):                                        # not known: the file it came with is kept
            return False


def name_of(row: Row) -> str | None:
    """The name that the one that comes is started with, as an argument of a line: one line, and nothing that a CLI
    would read as an option. Never one that a program gave itself (`Row.said_name`): it is in no file."""
    name = row.label or (None if row.said_name else shown_name(row)) or ""
    return " ".join("".join(c if c.isprintable() else " " for c in name).split()).lstrip("- ") or None

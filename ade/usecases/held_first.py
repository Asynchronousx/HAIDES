"""The line that starts a session of a described CLI, the first time and each time again until it has begun
(`model/held/first`): the same words both times, so that a person gets what they asked for."""
from __future__ import annotations

import secrets                                                               # an id nobody can guess

from ade.model.cli_description import OURS, Description, filled              # what its file says
from ade.model.held.entry import Entry, anew, named                          # a session
from ade.model.held.first import First                                       # what a start is given
from ade.model.source import Start                                           # what is asked for
from ade.usecases.held_models import HeldModels                              # a model, in the CLI's own words


def asked(start: Start) -> First:
    """What a start is given beside its folder."""
    return First(start.prompt or "", start.model, start.effort, start.worktree)


def started(described: Description, models: HeldModels, start: Start, session: str,
            now: float) -> tuple[Entry, tuple[str, ...]]:
    """A new session, `session` the app's own id for it, and the arguments that start it. What it is given is kept until
    it has begun; not where an id made here opens it just as well, with no prompt that could be lost."""
    first, ids = asked(start), described.ids
    own = ids.made(secrets.token_hex(ids.digits)[:ids.digits]) if ids.source == OURS else None
    entry = Entry(session, start.folder, int(now * 1000), own, named(start.prompt), at=now,
                  first=first if first.prompt or own is None else None,
                  **models.kept(start.model, start.effort))                  # what its CLI would forget
    return entry, words(described, models, first, own)


def started_again(described: Description, models: HeldModels, entry: Entry,
                  now: float) -> tuple[Entry, tuple[str, ...], bool, First]:
    """The same for one that has not begun (`entry.unbegun`): the session, the arguments, that it is a new one to its
    CLI, and what it is given. Nothing is sent but what its person gave it."""
    return anew(entry, now), words(described, models, entry.first, entry.id), True, entry.first


def words(described: Description, models: HeldModels, first: First, own: str | None) -> tuple[str, ...]:
    """The arguments that start it, with the id `own` where the app makes one. `ValueError`, in words, for what its CLI
    cannot be given."""
    given = models.words(first.model, first.effort)                          # before all the rest
    if first.worktree and not described.worktree:                            # its file does not say how
        raise ValueError(f"{described.label} starts no session in a worktree of its own")
    line = described.prompt if first.prompt else described.start
    if line is None:                                                         # its file has no such line
        raise ValueError(f"{described.label} takes no first prompt: start it without one")
    return (*(described.worktree if first.worktree else ()), *given, *filled(line, first.prompt, own or ""))

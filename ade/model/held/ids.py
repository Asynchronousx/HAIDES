"""Which session of its CLI a terminal shows: what each way of telling it says, a claim that is checked. Pure.

An id is never guessed. One taken for another would open somebody else's conversation in the place of the one a person
left there; one not known only means that the app does not close that terminal by itself.
"""
from __future__ import annotations

import json                                                                  # the lines of a CLI's own file
from typing import Collection, Iterable, Mapping                             # what is told, and listed

from ade.model.cli_description import LIST, NONE, Description, Ids           # the forms an id and a line have
from ade.model.held.entry import Entry                                       # a session, as the app keeps it
from ade.model.held.rule import goes_on                                      # what is at work
from ade.model.terminal.program_status import BLOCKED                        # it waits for the person
from ade.model.terminal.safe_text import one_line                            # a title as it was made safe

PLACE = "{id}"                                                               # in a line of a description
CUT = ("...", "…")                                                           # how a title that was cut short ends
CUT_FROM = 24                                                                # characters: a shorter one is whole, and a
                                                                             # person has typed its dots


class NotListed(LookupError):
    """No session of the list has this title: not yet, or not any more."""


def reported(described: Description, argv: tuple[str, ...]) -> str | None:
    """The id in what a program says it can be brought back with (OSC 7577); None unless that is, argument by argument,
    the line the app itself resumes a session with. No other line of a program is ever run. The folders it may name
    first (`Ids.folders`) are passed over: they are those of its account, which the app gives it by a variable."""
    line = described.resume or ()                                            # what follows the program
    argv = argv[1:]                                                          # its own first: whatever path it has
    while len(argv) > len(line) and argv[0] in described.ids.folders:        # an option, and its folder
        argv = argv[2:]
    if not line or len(argv) != len(line):
        return None
    found = None
    for ours, theirs in zip(line, argv):                                 # side by side
        before, place, after = ours.partition(PLACE)
        if not place and ours != theirs:                                     # another line
            return None
        if place:                                                            # the one that holds the id
            if len(theirs) < len(before) + len(after) or not (theirs.startswith(before) and theirs.endswith(after)):
                return None
            found = theirs[len(before):len(theirs) - len(after)]
    return found if found is not None and described.ids.fits(found) else None  # of the CLI's own form


def told(ids: Ids, named: Iterable[str]) -> str | None:
    """The id of the one session at work in a terminal, for a CLI that names it with its state (OSC 7501): `named` are
    the ids it told there at once. None with none, or with several."""
    if ids.told is None:                                                     # an `id` there is no session's
        return None
    found = {id for id in named if ids.fits(id)}                             # a part of it has an id of another form
    return found.pop() if len(found) == 1 else None                          # of two, nobody says which is shown


def named(ids: Ids, text: str) -> dict[str, str]:
    """The sessions in the end of the CLI's own file (`Ids.file`): each id and the name it has last. A line that is cut,
    or says something else, holds none."""
    found: dict[str, str] = {}
    for line in text.split("\n"):                                            # no other sign ends a line of JSON
        try:
            one = json.loads(line)
        except (ValueError, RecursionError):                                 # half a line, or none of these
            continue
        id, name = (one.get(ids.file.id), one.get(ids.file.name)) if isinstance(one, dict) else (None, None)
        if isinstance(id, str) and isinstance(name, str) and ids.fits(id):   # nothing else may stand in a line
            found[id] = name                                                 # the later one counts
    return found


def listed(titles: Mapping[str, str], title: str, own: str | None, before: Collection[str], new: bool) -> str | None:
    """The id of the session a terminal shows, by the title it tells: `titles` are those of the CLI's list, `own` the id
    it had, `before` those that were there already. `new`: it was started there, so it is none of those from before.
    None: several have that title. `NotListed`: none has it. That one of them is another row's says nothing: a person
    can have gone on to that very session. Where no title is the same and the terminal's was cut short, those count that
    begin with it; one of them alone, for what follows may differ."""
    names = {id: one_line(name) for id, name in titles.items()}              # made safe as the terminal's own was
    same, start = [id for id, name in names.items() if name == title], _beginning(title)
    cut = not same and start is not None                                     # whole, it would be there
    if cut:
        same = [id for id, name in names.items() if name.startswith(start)]
    if own in same:                                                          # still the same session
        return own
    fresh = [id for id in same if id not in before]                          # come since
    found = fresh if new or len(fresh) == 1 and not cut else same            # an old one of that title is another
    if not found:                                                            # none
        raise NotListed(title)
    return found[0] if len(found) == 1 else None                             # one, or nobody can say


def _beginning(title: str) -> str | None:
    """What is left of a title that was cut short; None for one that is whole."""
    end = next((dots for dots in CUT if title.endswith(dots)), None)
    return title.removesuffix(end) if end and len(title) >= CUT_FROM else None


def has_row(entry: Entry, told: str, sure: bool) -> bool:
    """Whether an overview shows a session that can have a row of its own: one known by its id. One at work may tell
    that at the end of its turn, minutes later (Codex 0.179.0), and may be in the list already, so there is none
    before. One that waits for the person is called for at once all the same: should it be in the list, the two are one
    again as soon as its id is told. `told`: how its CLI tells an id; `sure`: it was looked for."""
    if entry.id is not None or not goes_on(entry.state, entry.kind):         # known; or there is nothing to tell
        return entry.id is not None
    if told == LIST:                                                         # all its sessions, asked in seconds
        return sure
    return entry.state == BLOCKED or told == NONE                            # or no id will ever come

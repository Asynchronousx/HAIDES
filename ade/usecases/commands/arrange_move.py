"""`move`, of the «Arrange» family: a session put above or under another one in this app's list, or every session back
in the order of their starts. Open to any caller, as `pin` is; it changes what the person sees, so an outside caller is
refused inside the quiet period."""
from __future__ import annotations

from typing import Mapping                                                   # the arguments

from ade.model.command import Arg, Kind, Spec                                # an entry
from ade.model.groups import NONE                                            # in no group
from ade.model.order import AFTER, BEFORE                                    # a neighbour's two sides
from ade.usecases.commands.table import Caller, Deps, Handler, named_row     # who calls; the row a name names
from ade.usecases.own import refuse_outside                                  # a session outside the app
from ade.usecases.placing import Placing                                     # the use case

HOW = ("move: name the session and one neighbour (`before` or `after`), or `newest` alone: nothing was moved")  # said
MOVE = Spec("move", Kind.OPEN, (
    Arg("session", "session", False, help="the session to move; left out with `newest`"),
    Arg(BEFORE, "session", False, help="it stands right above this one"),
    Arg(AFTER, "session", False, help="it stands right under this one"),
    Arg("pinned", "bool", False, help="true: among the pinned ones; false: among the others; left out: as its "
        "neighbour is (a neighbour of the other kind puts it at the end nearest to that one)"),
    Arg("into", "str", False, help="the group it ends in, by its id or its name, or `none`; left out: as its neighbour "
        "is; with no neighbour: the group's first"),
    Arg("newest", "bool", False, help="true, alone: every session back in the order of their starts, newest first; "
        "the pinned ones stay as they are")),
    "put a session above or under another one in this app's list, or the whole list back in its own order",
    changes_view=True)                                                       # a drag, the arrows, their keys


def move(deps: Deps) -> Handler:
    """`move session before|after [pinned]`, or `move newest` (`usecases.placing.Placing`)."""
    placing = Placing(deps.sessions, deps.hub, deps.clock)                   # the use case

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Both named in what is drawn (an asleep row included); a session outside the app refused in words."""
        sides = [side for side in (BEFORE, AFTER) if args.get(side) is not None]  # one neighbour, and only one
        named = args.get("session") is not None                              # which session
        if args.get("newest") and not named and not sides:                   # alone: the whole list
            return await placing.newest_first()                              # how many were moved by hand
        into = None if args.get("into") is None else str(args["into"])       # the group it ends in, or `none`
        if args.get("newest") or not named or len(sides) > 1 or not sides and into in (None, NONE):  # too little, much
            raise ValueError(HOW)                                            # said; nothing guessed
        names = [str(args["session"]), *(str(args[side]) for side in sides)]  # the row, its neighbour
        for name in names:                                                   # own rows only
            refuse_outside(deps.sessions, name)                              # said in the app's words
        row, neighbour, *_ = [*(named_row(deps.sessions.shown_rows(), name) for name in names), None]  # as drawn
        wanted = args.get("pinned")                                          # true, false, or left out
        side = sides[0] if sides else ""                                     # with a group and no neighbour: its first
        return await placing.move(row, neighbour, side, None if wanted is None else bool(wanted), into)  # moved
    return handler                                                           # registered

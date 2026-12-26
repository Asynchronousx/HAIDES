"""`group`, `ungroup`, `group-set` and `group-move`, of the «Arrange» family: sessions put together in this app's list
under a name. Open to any caller, as `move` is; each changes what the person sees, so an outside caller is refused inside
the quiet period."""
from __future__ import annotations

from typing import Mapping                                                   # the arguments

from ade.model.command import Arg, Kind, Spec                                # an entry
from ade.model.order import AFTER, BEFORE                                    # a neighbour's two sides
from ade.model.session import Row                                            # a session
from ade.usecases.commands.table import Caller, Deps, Handler, named_row     # who calls; the row a name names
from ade.usecases.grouping import Grouping                                   # the use case
from ade.usecases.own import refuse_outside                                  # a session outside the app
from ade.usecases.placing import Placing                                     # what keeps an act

HOW_OUT = "ungroup: name a session, or a group, not both: nothing was done"  # said
HOW_MOVE = "group-move: name the group and one neighbour (`before` or `after`): nothing was moved"  # said
GROUP_ID = Arg("group", "str", help="the group, by its id or its name")      # which group
GROUP_SPECS = (
    Spec("group", Kind.OPEN, (
        Arg("session", "session", help="the session to put in a group"),
        Arg("with", "session", False, help="the one it is grouped with: into that one's group, or a new group of the two "
            "at that one's place; left out: a new group of the session alone"),
        Arg("name", "str", False, help="the new group's name; left out: the folder both run in, or «Group 1»")),
        "put two sessions in one group of this app's list", changes_view=True),  # a drop, the menu
    Spec("ungroup", Kind.OPEN, (
        Arg("session", "session", False, help="this session leaves its group and stands right after it"),
        Arg("group", "str", False, help="the group ends, by its id or its name; its sessions stay at its place")),
        "take a session out of its group, or end a group", changes_view=True),  # the menu
    Spec("group-set", Kind.OPEN, (
        GROUP_ID, Arg("name", "str", False, help="its new name, at most 60 characters; an empty one changes nothing"),
        Arg("folded", "bool", False, help="true: its line alone is drawn; false: its sessions too"),
        Arg("pinned", "bool", False, help="true: on top, with the pinned sessions; false: back at its place")),
        "name, fold or pin a group", changes_view=True),                     # its line, its menu
    Spec("group-move", Kind.OPEN, (
        GROUP_ID, Arg(BEFORE, "session", False, help="it stands right above this session, or above that one's group"),
        Arg(AFTER, "session", False, help="it stands right under this session, or under that one's group"),
        Arg("pinned", "bool", False, help="as `move`'s: true, among the pinned ones; false, among the others; left out, "
            "as its neighbour is")),
        "put a whole group above or under a session in this app's list", changes_view=True))  # its line carried


def handlers(deps: Deps) -> dict[str, Handler]:
    """The four, by name, over one `usecases.grouping.Grouping`: entered with the family's (`commands/arrange`)."""
    grouping = Grouping(deps.sessions, Placing(deps.sessions, deps.hub, deps.clock), deps.clock)  # the use case
    makers = {"group": _group, "ungroup": _ungroup, "group-set": _set, "group-move": _move}  # by name
    return {name: make(deps, grouping) for name, make in makers.items()}     # each with its handler


def _named(deps: Deps, name: object) -> Row:
    """The row a name names among those drawn (an asleep one included); a session outside the app refused in words."""
    refuse_outside(deps.sessions, str(name))                                 # said in the app's words
    return named_row(deps.sessions.shown_rows(), str(name))                  # listed or drawn


def _flag(args: Mapping[str, object], name: str) -> bool | None:
    """True, false, or None when it was left out."""
    return None if args.get(name) is None else bool(args[name])              # as given


def _group(deps: Deps, grouping: Grouping) -> Handler:
    """`group session [with] [name]`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Both named in what is drawn."""
        target = None if args.get("with") is None else _named(deps, args["with"])  # the one it was dropped on
        name = None if args.get("name") is None else str(args["name"])       # or the rule's own
        return await grouping.group(_named(deps, args["session"]), target, name)  # where it stands, and its group
    return handler                                                           # registered


def _ungroup(deps: Deps, grouping: Grouping) -> Handler:
    """`ungroup session|group`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """One of the two, never both."""
        session, group = args.get("session"), args.get("group")              # which
        if (session is None) is (group is None):                             # neither, or both
            raise ValueError(HOW_OUT)                                        # said; nothing guessed
        return await (grouping.end(str(group)) if session is None else grouping.leave(_named(deps, session)))  # done
    return handler                                                           # registered


def _set(deps: Deps, grouping: Grouping) -> Handler:
    """`group-set group [name] [folded] [pinned]`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """What is left out stays."""
        name = None if args.get("name") is None else str(args["name"])       # as typed
        return await grouping.set(str(args["group"]), name, _flag(args, "folded"), _flag(args, "pinned"))  # as it is now
    return handler                                                           # registered


def _move(deps: Deps, grouping: Grouping) -> Handler:
    """`group-move group before|after [pinned]`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """One neighbour, and only one."""
        sides = [side for side in (BEFORE, AFTER) if args.get(side) is not None]  # which side
        if len(sides) != 1:                                                  # none, or both
            raise ValueError(HOW_MOVE)                                       # said; nothing guessed
        neighbour = _named(deps, args[sides[0]])                             # a session, drawn
        return await grouping.carry(str(args["group"]), neighbour, sides[0], _flag(args, "pinned"))  # moved whole
    return handler                                                           # registered

"""What the commands do for a session shown in a window of its own (`usecases/apart`): its two, `out` and `back`, and
what a click on its terminal, a drop on it or a redraw asks when its own window's page names it. Not a family: the
handlers that `arrange`, `filepane`, `see` and `person` enter in the table.

A command that names such a session (`IN_ITS_WINDOW`) reads the screen of that window, never the selected session's: a
path is of its checkout, and the rule of what may be typed is asked of its own terminal.
"""
from __future__ import annotations

from typing import Awaitable, Callable, Mapping                              # a handler; the selection's path

from ade.model.command import Arg                                            # an argument
from ade.model.session import Row                                            # a session
from ade.usecases.apart import NO_WINDOW, NOT_OUT, Apart                     # who is out; the refusals
from ade.usecases.apart_hub import OwnView                                   # the view its window stands in
from ade.usecases.commands.table import Caller, Deps, Handler, named_row     # the collaborators; a row by its name
from ade.usecases.filepane import open_in_pane                               # a file, in the main window
from ade.usecases.input_text import InputText                                # a drop's text
from ade.usecases.links import LinkAnswer, Links                             # what a click opens
from ade.usecases.own import refuse_outside                                  # a session outside the app
from ade.usecases.terminal import Terminal                                   # a pane

IN_ITS_WINDOW = Arg("session", "session", required=False, help="a session shown in a window of its own, whose screen "
                    "it is about; left out: the selected session")
ELSEWHERE_NOW = "not opened: another session was selected meanwhile"         # the person moved on
Select = Callable[[Deps, Row, bool, bool], Awaitable[object]]                # `arrange`'s one path of a selection


def _apart(deps: Deps) -> Apart:
    """Who is out; refused in words where there are no such windows."""
    if deps.apart is None:                                                   # built without them
        raise RuntimeError(NO_WINDOW)                                        # said
    return deps.apart                                                        # the one there is


def _view(deps: Deps, args: Mapping[str, object]) -> OwnView | None:
    """The view of the window that the arguments name, or None: they name none, the selected session is meant."""
    if args.get("session") is None:                                          # the main window's
        return None                                                          # as ever
    view = _apart(deps).view(str(args["session"]))                           # by its row's key
    if view is None:                                                         # it came back meanwhile
        raise ValueError(f"{args['session']}: {NOT_OUT}")                    # never the selected one in its place
    return view                                                              # its own


def pane_of(deps: Deps, key: str) -> Terminal:
    """The one pane that may hold the session `key`: its own window's while it is out, else the main one."""
    own = None if deps.apart is None else deps.apart.pane(key)               # out now?
    return deps.terminal if own is None else own                             # never both


def out(deps: Deps) -> Handler:
    """`out session [open] [ask] [width] [height]`: `Apart.out`, for the person at the window; with `ask` nothing opens,
    and the answer says why it could not (`refused`, None: it could)."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """In a window of its own, or refused in words."""
        apart, name = _apart(deps), str(args["session"])                     # who is out; the row named
        refuse_outside(deps.sessions, name)                                  # own rows only
        row = named_row(deps.sessions.shown_rows(), name)                    # as the person sees it
        if args.get("ask") is True:                                          # held over the outside, not let go
            return {"out": row.key, "refused": await apart.refused(row)}     # what to say beside the pointer
        sides = args.get("width"), args.get("height")                        # a new window's
        await apart.out(row, again=args.get("open") is True, size=None if None in sides else sides)
        return {"out": row.key}                                              # which one
    return handler                                                           # registered


def back(deps: Deps) -> Handler:
    """`back session`: `Apart.back`, for the person at the window."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """In the main window again, which comes to the front with its selection as it was; or refused in words."""
        await _apart(deps).back(str(args["session"]))                        # by its row's key
        return {"back": args["session"]}                                     # which one
    return handler                                                           # registered


def links_of(deps: Deps, args: Mapping[str, object]) -> Links:
    """What a click opens, read as the screen it was on is read: that window's session's, or the selected one's."""
    view = _view(deps, args)                                                 # refused when it came back meanwhile
    return Links(deps.hub if view is None else view, deps.sessions, deps.changes, deps.browser, deps.file_manager)


def open_link(deps: Deps, select: Select) -> Handler:
    """`open-link text [session]`: `Links.open_clicked`. A file clicked in a session's own window opens in the main
    window, with that session selected there, which comes to the front; nothing moves when it would be refused."""
    async def handler(args: Mapping[str, object], caller: Caller) -> LinkAnswer:
        """What was opened, or refused in words."""
        text, view, links = str(args["text"]), _view(deps, args), links_of(deps, args)  # whose screen it was
        seen = None if view is None else await links.would_open(text)        # a file, an address, or refused
        if seen is None or seen["kind"] != "file":                           # an address, a refusal
            return await links.open_clicked(text)                            # as ever
        key = view.key                                                       # the session of that window
        await select(deps, named_row(deps.sessions.shown_rows(), str(key)), False, False)  # as an arrow selects
        if deps.hub.view.selected != key:                                    # the person moved on
            raise ValueError(ELSEWHERE_NOW)                                  # never another session's file
        open_in_pane(deps.hub, seen["target"])                               # the path as it was confined
        _apart(deps).raise_main()                                            # where it opened
        return LinkAnswer(opened="file", target=seen["target"], problem=None)  # what the pane shows
    return handler                                                           # registered


def reveal_link(deps: Deps) -> Handler:
    """`reveal-link text [window] [session]`: `Links.reveal_clicked`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """How it was shown, or refused in words."""
        return await links_of(deps, args).reveal_clicked(str(args["text"]), bool(args.get("window")))  # one call
    return handler                                                           # registered


def dropped(deps: Deps, inputs: InputText) -> Handler:
    """`dropped paths [session]`: `InputText.dropped`, its rule asked of the session the files were dropped on."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """`{text}`, or refused in words."""
        view, paths = _view(deps, args), [str(p) for p in args["paths"]]     # whose window; in the order of the drop
        its = inputs if view is None else InputText(view, deps.sources, deps.sessions, deps.changes)  # that pane's
        return await its.dropped(paths)                                      # typed there by the page that asks
    return handler                                                           # registered


def redraw(deps: Deps) -> Handler:
    """`redraw [session]`: the pane's live attach is told its size again (`Terminal.retell`)."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Resized, never typed into; refused in words with no live attach."""
        view = _view(deps, args)                                             # whose window
        key = deps.hub.view.selected if view is None else view.key           # the row told again
        pane = deps.terminal if view is None else pane_of(deps, str(key))    # the one that shows it
        if not pane.retell():                                                # nothing attached, or it ended
            raise ValueError("redraw: no session is attached in the pane")   # refused, said why
        return {"redrawn": key}                                              # the row told again
    return handler                                                           # registered

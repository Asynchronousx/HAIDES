"""The commands of the file pane beside opening and closing it: a file with two views formatted, which of the two each
kind is shown in, a picture, and what a press on a line's number does; with it, the other text put in the session's
input, the paths of dropped files. Opening, closing and showing it alone are `arrange`'s; a file's lines are `see`'s
(`file`, `file-diff`).
"""
from __future__ import annotations

from typing import Mapping                                                   # who builds what

from ade.model.command import Arg, Kind, Spec                                # an entry
from ade.model.file_views import TABLE, VIEWS                                # the files with two views, and the two
from ade.model.session import Row                                            # the row a command names
from ade.usecases.commands.see import PATH, SESSION                          # what every read of a file takes
from ade.usecases.commands.windows import IN_ITS_WINDOW, dropped             # a session's own window
from ade.usecases.commands.table import Caller, Deps, Handler, Table, named_row  # the table and its collaborators
from ade.usecases.input_text import InputText                                # a reference for the session's input
from ade.usecases.own import refuse_outside                                  # a session outside the app

FAMILY = "filepane"                                                          # this file's name in a stub's message
SPECS: tuple[Spec, ...] = (
    Spec("reference", Kind.PERSON, (Arg("path", "path", help="a file of the session's checkout, as the pane shows it"),
         Arg("first", "int", help="the line"), Arg("last", "int", required=False, help="the range's other end"),
         Arg("old", "bool", required=False, help="true: lines of the file before its change, as the Diff tab numbers "
             "them")),
         "a file's reference (path:line) for the selected session's input, which the page types and never sends; "
         "refused while the session waits for an answer", changes_view=True),
    Spec("dropped", Kind.PERSON, (Arg("paths", "names", help="the files' paths, as the desktop gives them"),
         IN_ITS_WINDOW),
         "the paths of files dropped on the session, for its input, which the page types and never sends; refused as "
         "reference is", changes_view=True),
    Spec("file-formatted", Kind.OPEN, (SESSION, PATH), "a file with two views in pieces (Markdown, a notebook, SVG, CSV, "
         "JSON, HTML), read-only"),
    Spec("file-view", Kind.OPEN, (Arg("kind", "choice", choices=tuple(TABLE), help="the kind of file"),
         Arg("value", "choice", False, choices=VIEWS, help="left out: the other one")),
         "show every file of a kind formatted in the file pane, or as text"),
    Spec("file-picture", Kind.OPEN, (SESSION, PATH), "a picture (PNG, JPEG, GIF, WebP) with its size in words and its "
         "bytes in base64, read-only"),
    Spec("markdown", Kind.OPEN, (Arg("value", "choice", False, choices=VIEWS, help="left out: the other one"),),
         "show Markdown files formatted in the file pane, or as text"),
)
STAGE: Mapping[str, str] = {spec.name: "4E" for spec in SPECS}               # one build label for the family


def register(table: Table, deps: Deps) -> None:
    """Enter this family's commands, each bound to a use case built from `deps`."""
    inputs = InputText(deps.hub, deps.sources, deps.sessions, deps.changes)  # nothing read until a press or a drop
    handlers = {"reference": _reference(inputs), "dropped": dropped(deps, inputs), "file-formatted": _formatted(deps),
                "file-view": _view(deps), "file-picture": _picture(deps), "markdown": _markdown(deps)}  # one each
    for spec in SPECS:                                                       # every command of the family
        table.register(spec, handlers[spec.name])                            # bound to its collaborators


def _reference(inputs: InputText) -> Handler:
    """`reference path first [last]`: `usecases.input_text.InputText.reference`, for the person at the window: refused
    at the control endpoint by the table, before this handler runs."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """`{text}`, or refused in words."""
        last = args.get("last")                                              # left out: one line
        return await inputs.reference(str(args["path"]), int(args["first"]), None if last is None else int(last),
                                      bool(args.get("old")))                 # a removed line's number
    return handler                                                           # registered


def _row(deps: Deps, args: Mapping[str, object]) -> Row:
    """The session the arguments name, from the last poll: own rows only, as for every read of a file."""
    refuse_outside(deps.sessions, str(args["session"]))                      # one outside the app is refused
    return named_row(deps.sessions.shown_rows(), str(args["session"]))       # a drawn row's folder too


def _formatted(deps: Deps) -> Handler:
    """`file-formatted session path`: `usecases.formatted.Formatted.read` of the files' use case."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """`model.state.FormattedState`; the caller makes no difference to a read."""
        return await deps.tree.formatted.read(_row(deps, args), str(args["path"]))  # parsed, coloured
    return handler                                                           # registered


def _picture(deps: Deps) -> Handler:
    """`file-picture session path`: `usecases.pictures.Pictures.read` of the files' use case."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """`model.state.PictureState`; the caller makes no difference to a read."""
        return await deps.tree.pictures.read(_row(deps, args), str(args["path"]))  # confined, bounded
    return handler                                                           # registered


def _view(deps: Deps) -> Handler:
    """`file-view kind [value]`: the kind's setting, any caller's, as `corners` is."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Kept and pushed; every window draws its open file again."""
        value = None if args.get("value") is None else str(args["value"])    # left out: the other way
        return deps.settings.set_file_view(str(args["kind"]), value)         # nothing to answer
    return handler                                                           # registered


def _markdown(deps: Deps) -> Handler:
    """`markdown [value]`: `file-view` for Markdown, the older name."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Kept and pushed; every window draws its open file again."""
        value = args.get("value")                                            # left out: the other way
        return deps.settings.set_markdown(None if value is None else str(value))  # nothing to answer
    return handler                                                           # registered

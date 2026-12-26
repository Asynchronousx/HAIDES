"""The commands of a person only («Person only»): the settings that bound a caller, and the
new-session panel's two (the folders under a typed path; the system's folder dialog); the shell's
drawer, its «+» and its «✕»; a session's own window. The table refuses them at the control endpoint before any handler
runs.
"""
from __future__ import annotations

from typing import Mapping                                                   # who builds what

from ade.model.command import Arg, Kind, Spec                                # an entry
from ade.model.settings import CONTROL, PERSON_ONLY                          # the settings only a person changes
from ade.model.source import source_of                                        # an account's id, of its key
from ade.model.view_state import view_state                                  # `bring`'s answer
from ade.usecases.commands import windows                                    # a session's own window
from ade.usecases.commands.lead import what_is_left                          # what the end of a leading leaves
from ade.usecases.commands.table import Caller, Deps, Handler, Table, named_row, offered  # the table; its two checks
from ade.usecases.own import refuse_acts, refuse_outside                     # a session outside the app
from ade.usecases.search import Search                                       # the filter's results, again

FAMILY = "person"                                                            # this file's name in a stub's message
NO_DIALOG = "no folder dialog here: type a path"                             # `pick-folder` where none was found
NO_SHELL = "shell: this backend runs no shell"                               # built without the shells
NO_CARRY = "carry: this backend moves no session to another account: nothing was done"
NO_BRING = "bring: this backend cannot end a session of another terminal: nothing was done"  # no hang-up adapter
SPECS: tuple[Spec, ...] = (
    Spec("setting", Kind.PERSON, (Arg("name", "choice", choices=tuple(sorted(PERSON_ONLY))),
         Arg("value", "str", help="left empty for no cap")), "change a setting only a person changes"),
    Spec("folders", Kind.PERSON, (Arg("typed", "str", help="the field's text: a folder's name or a path"),),
         "the new-session panel's folder field: where Enter leads, what Tab writes, names only"),  # as a shell does
    Spec("pick-folder", Kind.PERSON, (Arg("start", "str", required=False,
         help="where it opens: the field's text, an absolute path or one under ~ (left out: the home)"),),
         "the system's folder dialog, for the new-session panel: the folder chosen, or none"),  # the folder button
    Spec("bring", Kind.PERSON, (Arg("session", "session", help="a session open in another terminal, by its row"),),
         "end a session of another terminal there and continue it here in the background (its card's control, "
         "pressed twice)"),                                                  # a bring
    Spec("carry", Kind.PERSON, (Arg("session", "session", help="a session of a CLI with two accounts or more"),
         Arg("source", "str", help="the account it goes on with, by its name or its id as `accounts` lists them"),
         Arg("stop", "bool", False, help="what is under way in it may be cut short; left out: it is then refused")),
         "go on with a session's whole conversation on another account of its CLI: it is stopped here and started there "
         "(the account's name at the top right)"),                             # a move
    Spec("shell", Kind.PERSON, (Arg("shown", "bool", required=False, help="left out: the other way"),),
         "show or hide the shell under the selected session; shown, it starts that session's own shell when it has "
         "none", changes_view=True),                                         # the shell's drawer
    Spec("open-shell", Kind.PERSON, (), "open a second shell beside the selected session's shell (the drawer's +); at "
         "most two a session", changes_view=True),
    Spec("end-shell", Kind.PERSON, (Arg("slot", "int", help="its place in the drawer: 0 or 1"),),
         "end one shell of the selected session as the app's own end does, a hang-up then the signals (the drawer's "
         "✕, pressed twice)", changes_view=True, twice="end the shell"),
    Spec("out", Kind.PERSON, (Arg("session", "session", help="a session; one that sleeps is started there"),
         Arg("open", "bool", required=False, help="attach it there again, when its attach ended"),
         Arg("ask", "bool", required=False, help="open nothing: only say why it could not"),
         Arg("width", "int", required=False, help="a new window's, in pixels"),
         Arg("height", "int", required=False, help="the same")),
         "show a session in a window of its own; one that is there already has its window brought to the front",
         changes_view=True),
    Spec("back", Kind.PERSON, (Arg("session", "session", help="a session in a window of its own, by its row's key"),),
         "show a session in the main window again; its own window closes", changes_view=True),
)
STAGE: Mapping[str, str] = {spec.name: "4F" for spec in SPECS}               # one build label for the family


def register(table: Table, deps: Deps) -> None:
    """Enter this family's commands; `setting` is `deps.settings.set_person_only`."""
    handlers = {"setting": _setting(deps), "folders": _folders(deps),
                "pick-folder": _pick(deps), "bring": _bring(deps), "carry": _carry(deps),
                "shell": _shell(deps), "open-shell": _open_shell(deps), "end-shell": _end_shell(deps),
                "out": windows.out(deps), "back": windows.back(deps)}        # one each
    for spec in SPECS:                                                       # every command of the family
        table.register(spec, handlers[spec.name])                            # bound to its collaborators


def _setting(deps: Deps) -> Handler:
    """`setting name value`: the text as given to `SettingsService.set_person_only`, which reads it by the setting's
    type and refuses a value outside its limits; the answer is the value now kept."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Changed, kept and pushed by the settings, or refused with their words."""
        name = str(args["name"])                                             # one of PERSON_ONLY (a choice)
        ending = None                                                        # of the session that leads
        if name == "control" and args["value"] in CONTROL and deps.lead is not None:
            ending = await deps.lead.forbid(str(args["value"]))              # first of all: it ends though the disk refuses
        deps.settings.set_person_only(name, args["value"])                   # the settings': checked, kept, pushed
        if name in ("sessions", "by_cli"):                                                 # it orders the list
            deps.sessions.order_again()                                      # under headings, or the person's own order
            Search(deps.hub, deps.sessions, deps.clock).refresh()            # the filter's rows the same
        left = {} if ending is None else await what_is_left(deps.lead, ending)  # what goes on without it
        return {"name": name, "value": getattr(deps.settings.get(), name), **left}  # as kept
    return handler                                                           # registered


def _folders(deps: Deps) -> Handler:
    """`folders typed`: the new-session panel's «another folder» field's answer for what was typed
    (`Sessions.folders_matching`): names only, for the person at the window; refused at the control endpoint by
    the table, before this handler runs."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The answer's shape is `model.complete.FolderMatchState`; nothing is refused for its form."""
        return await deps.sessions.folders_matching(str(args["typed"]))      # one call
    return handler                                                           # registered


def _pick(deps: Deps) -> Handler:
    """`pick-folder [start]`: the system's folder dialog for the new-session panel's «Another folder»
    (`usecases.folders.FolderPicker`), for the person at the window: refused at the control endpoint by the table,
    before this handler runs, so that no other session can open a window on the person's screen."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """`{path, shown}`, or `{path: None}` when cancelled; refused where no dialog was found at start, and in the
        dialog's own words (another one open, it could not open, the bound)."""
        if deps.dialog is None or not deps.settings.folder_dialog:           # none on this machine
            raise RuntimeError(NO_DIALOG)                                    # said; the page draws no control then
        start = args.get("start")                                            # the field's text, if any
        return await deps.dialog.pick(None if start is None else str(start))  # one at a time, bounded
    return handler                                                           # registered


def _bring(deps: Deps) -> Handler:
    """`bring session`: the session of another terminal on the row named is ended there by a hang-up and
    continued here (`usecases.wake.Wake.bring`), for the person at the window: refused at the control endpoint by the
    table, before this handler runs. It waits for the whole bring: the view when it worked; a refusal or a failure is
    raised in the app's words (`ValueError`, `RuntimeError`), which the table answers `{ok: false, error}`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The row from the last poll, then the bring to its end."""
        if deps.wake is None:                                                # no hang-up on this backend
            raise RuntimeError(NO_BRING)                                     # said, nothing sent
        refuse_outside(deps.sessions, str(args["session"]))                  # own rows only
        row = named_row(deps.sessions.rows(), str(args["session"]))          # as last listed
        await deps.wake.bring(offered(row, "bring", deps.sources))           # steps 1 to 4, where its CLI allows it
        return view_state(deps.hub.view)                                     # as it worked
    return handler                                                           # registered


def _carry(deps: Deps) -> Handler:
    """`carry session source [stop]`: the session goes on with another account (`usecases.carry.Carrying.carry`), for the
    person at the window alone. It waits for the whole move: the row that stands there then; whatever was refused or
    taken back is raised in words."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Moved, or here as it was."""
        if deps.carrying is None:                                            # a composition without it
            raise RuntimeError(NO_CARRY)
        refuse_acts(deps.sessions, str(args["session"]))                     # own rows only, and none that moves
        row = named_row(deps.sessions.shown_rows(), str(args["session"]))    # one asleep too
        to = deps.sources.named(str(args["source"]))                         # the account, or no such name
        new = await deps.carrying.carry(row, to, args.get("stop") is True)   # to its end
        if deps.last_starts is not None:                                     # New session there begins with it too
            await deps.last_starts.went_on(source_of(to), row.cwd)
        return {"key": new.key}                                              # the row in its place
    return handler


def _shell(deps: Deps) -> Handler:
    """`shell [shown]`: the drawer under the session shown, hidden, or the other way, through
    `usecases.shell.Shells.show`, which starts the selected session's shell when it has none: for the person at the
    window only (refused at the control endpoint by the table, before this handler runs). The answer is the view; a
    refusal is raised in words (nothing selected, no page, the folder gone, the bound, a program that cannot start)."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Shown or hidden by the shells; the view as it is then."""
        if deps.shells is None:                                              # built without them
            raise RuntimeError(NO_SHELL)                                     # said
        await deps.shells.show(args.get("shown"))                            # started, or refused in words
        return view_state(deps.hub.view)                                     # the drawer as shown now
    return handler                                                           # registered


def _open_shell(deps: Deps) -> Handler:
    """`open-shell`: the drawer's «+», through `usecases.shell.Shells.open_beside`: a shell for the selected session in
    its free place, for the person at the window only (refused at the control endpoint by the table). The answer is
    the view; a refusal is raised in words (nothing selected, two running, no page, the bound, the folder gone)."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Opened beside the one that runs; the view as it is then."""
        if deps.shells is None:                                              # built without them
            raise RuntimeError(NO_SHELL)                                     # said
        await deps.shells.open_beside()                                      # started, or refused in words
        return view_state(deps.hub.view)                                     # the drawer as shown now
    return handler                                                           # registered


def _end_shell(deps: Deps) -> Handler:
    """`end-shell slot`: the drawer's «✕», pressed twice, through `usecases.shell.Shells.end_slot`: the selected
    session's shell in that place ends as the backend's end ends a shell, for the person at the window only (refused
    at the control endpoint by the table). The answer is the view; nothing selected, or no shell there, is refused in
    words."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Ended, the other taking the width or the drawer closing; the view as it is then."""
        if deps.shells is None:                                              # built without them
            raise RuntimeError(NO_SHELL)                                     # said
        await deps.shells.end_slot(deps.hub.view.selected, int(args["slot"]))  # ended, or refused in words
        return view_state(deps.hub.view)                                     # the drawer as shown now
    return handler                                                           # registered

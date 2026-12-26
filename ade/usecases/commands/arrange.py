"""The commands that arrange the window («Arrange»): open to any caller, but `open-default`, a person's alone (a
session never starts the desktop's opener on a file). Those that change the shared view are refused to an outside
caller inside the quiet period.
"""
from __future__ import annotations

import asyncio                                                               # a blocking browser check, in a thread
import inspect                                                               # an awaitable setting's result
from typing import Callable, Mapping                                         # who builds what; transitions

from ade.model.led import led_keys                                           # those «Leading» draws
from ade.model.command import Arg, Kind, Spec                                # an entry
from ade.model.session import Row, next_waiting, nobody_waits                # a session; where `w` goes, or why not
from ade.model.settings import CORNERS, DEFAULTS, EDGE_PEEK, STYLES, ZOOM_MAX, ZOOM_MIN  # square
                                                                             # or round; on or off; the signs; the zoom's range
from ade.model.source import source_of                                       # an account's id, from its key
from ade.model.view_state import view_state                                  # the answers' shapes
from ade.model.view_filter import set_hidden_sources                         # every account, for `w`
from ade.model.view import (Section, Tab, View, Wing, close_file, collapse_section, fold, fold_file,  # the view
                            pick_worktree, picked, select, set_centre, set_shell_height, set_tab, set_widths, set_wing, show_subagent,
                            toggle_branch, unfold_file)                      # one file of the Diff tab; W
from ade.usecases.commands.arrange_groups import GROUP_SPECS, handlers       # sessions put together under a name
from ade.usecases.commands.arrange_move import MOVE, move                    # `move`: the list in order by hand
from ade.usecases.commands import windows                                    # a session's own window
from ade.usecases.commands.windows import IN_ITS_WINDOW                      # whose screen was clicked
from ade.usecases.commands.table import Caller, Deps, Handler, Table, Via, named_row  # the table; who calls
from ade.usecases.filepane import open_in_pane                               # the file pane's one rule
from ade.usecases.file_acts import FileActs, checkout_path                   # a Files row's two acts on its path
from ade.usecases.outside import Kept                                       # a file that stays in the pane
from ade.usecases.hiding import Hiding                                       # `rename`
from ade.usecases.imported_palettes import IMPORT_SOURCES                    # where a palette comes from
from ade.usecases.pinning import Pinning                                     # `pin`
from ade.usecases.search import Search, drawn_rows                           # `filter`; what `w` goes over
from ade.usecases.own import refuse_outside                                  # a session outside the app

FAMILY = "arrange"                                                           # this file's name in a stub's message
OUTSIDE_WAKE = ("select: it does not run, and to open it would wake it, which the person does, or the session that leads: "
                "name it without `open` and `now` to show it")               # the next step
NO_WAKE = "select: this backend cannot wake a session that is asleep: nothing was done"  # no `Wake`
SESSION = Arg("session", "session", help="a session's id, a unique prefix of it, or its exact name")
IN_FRONT = Arg("window", "bool", False, help="the app's own window asks, and shows the path itself where a file manager "
               "comes forward only for the program in front: it is then in the answer")
BY_WINDOW = Arg("window", "bool", False, help="the app's own window asks, and opens the path itself where a program comes "
                "forward only for the one in front: it is then in the answer")
SPECS: tuple[Spec, ...] = (
    Spec("select", Kind.OPEN, (SESSION, Arg("open", "bool", False, help="attach at once, even a session that is "
         "not running (attaching restarts it)"), Arg("now", "bool", False, help="a click on a row: attach at once "
         "from a fresh read of the list, waking a session that is not running; a row gone from the list or an "
         "interactive one opens nothing")), "select a session", changes_view=True),
    Spec("tab", Kind.OPEN, (Arg("tab", "choice", False, ("session", "diff", "shell"), "left out: the next tab"),),
         "show the Session, the Diff or the Shell tab", changes_view=True),
    Spec("open-file", Kind.OPEN, (Arg("path", "path", help="relative to the selected session's checkout"), BY_WINDOW),
         "open a file of the selected session in the file pane; from the window, a film, a sound, a document or another "
         "file that the pane cannot show opens with the computer's own program, never one that runs",
         changes_view=True),
    Spec("open-link", Kind.OPEN, (Arg("text", "str", help="the clicked string, as it stands on the screen"),
         IN_ITS_WINDOW), "open a path or an http address clicked on the terminal's screen", changes_view=True),
    Spec("reveal-link", Kind.OPEN, (Arg("text", "str", help="the clicked string, as it stands on the screen"), IN_FRONT,
         IN_ITS_WINDOW), "show a path clicked on the terminal's screen selected in its folder, in the file manager",
         changes_view=True),
    Spec("reveal-file", Kind.OPEN, (Arg("path", "path", help="relative to the selected session's checkout, as a "
         "Files row carries it"), IN_FRONT), "show a file or a folder of the selected session's checkout selected in its "
         "folder, in the file manager (a link as itself)", changes_view=True),
    Spec("open-default", Kind.PERSON, (Arg("path", "path", help="relative to the selected session's checkout, as a "
         "Files row carries it"), Arg("listed", "bool", False, help="only a file of the app's own list of kinds that show "
         "and never run, as a press on it asks"), BY_WINDOW), "open a plain file of the selected session's checkout with "
         "the desktop's default program (never a folder or a program)"),
    Spec("close-file", Kind.OPEN, (), "close the file pane", changes_view=True),
    Spec("wing", Kind.OPEN, (Arg("wing", "choice", choices=("bar", "menu")), Arg("shown", "bool")),
         "show or hide the left bar or the quick commands (these only with the session alone)",
         changes_view=True),                                                 # the top line's wing left
    Spec("fold", Kind.OPEN, (), "hide every wing and the file, or bring back what was hidden", changes_view=True),
    Spec("unfold", Kind.OPEN, (), "bring back what the last fold hid; nothing when something is shown",
         changes_view=True),
    Spec("collapse", Kind.OPEN, (Arg("section", "choice", choices=("sessions", "files")),
         Arg("collapsed", "bool")), "collapse or expand a section of the left bar", changes_view=True),
    Spec("show-subagent", Kind.OPEN, (Arg("agent", "str", False, help="left out: main"),),
         "show a subagent's transcript, or the live terminal", changes_view=True),
    Spec("toggle-branch", Kind.OPEN, (), "hide or show the branch beside Files", changes_view=True),
    Spec("widths", Kind.OPEN, (Arg("bar", "int", False), Arg("file", "int", False), Arg("shell", "int", False)),
         "set the widths of the left bar and of the file pane, and the height of the shell's drawer, in pixels",
         changes_view=True),                                                 # `shell`: the drawer's height
    Spec("centre", Kind.OPEN, (Arg("shown", "bool", False, help="left out: the other way"),),
         "show the open file alone, or bring the session back beside it", changes_view=True),
    Spec("palette", Kind.OPEN, (Arg("name", "str"),), "apply a palette"),
    Spec("font", Kind.OPEN, (Arg("family", "str"),), "set the font"),
    Spec("size", Kind.OPEN, (Arg("px", "int"),), "set the font size"),
    Spec("corners", Kind.OPEN, (Arg("value", "choice", choices=CORNERS),), "square or rounded corners"),
    Spec("style", Kind.OPEN, (Arg("value", "choice", choices=STYLES),),
         "how the signs of the window are drawn: retro, in small squares, or minimal, as thin lines"),
    Spec("edge-peek", Kind.OPEN, (Arg("value", "choice", choices=EDGE_PEEK),),
         "show a hidden region while the pointer rests at its edge of the window, or never"),  # the edge peek
    Spec("zoom", Kind.OPEN, (Arg("percent", "int", help=f"{ZOOM_MIN} to {ZOOM_MAX}"),),
         "scale everything in the window: text, spacing, icons, rows and panes"),
    Spec("zoom-in", Kind.OPEN, (), "make everything in the window one step larger"),
    Spec("zoom-out", Kind.OPEN, (), "make everything in the window one step smaller"),
    Spec("zoom-reset", Kind.OPEN, (), "everything in the window back to 100 %"),
    Spec("import-palette", Kind.OPEN, (Arg("source", "choice", choices=IMPORT_SOURCES),
         Arg("value", "str", help="a file's path, or a terminal profile's id")), "import a palette into themes/"),
    Spec("open-window", Kind.OPEN, (), "open one more window on this backend", changes_view=True),
    Spec("redraw", Kind.OPEN, (IN_ITS_WINDOW,), "tell the attached session the pane's size again, so that it is "
         "drawn for this window (it only resizes)"),                         # a second client drew it last
    Spec("next-waiting", Kind.OPEN, (), "select the next session that needs you, the longest wait first, as an arrow "
         "selects (it wakes and opens nothing)", changes_view=True),         # the key `w`
    Spec("diff-unfold", Kind.OPEN, (Arg("path", "path", help="relative to the selected session's checkout, as the "
         "Diff tab lists it"), Arg("unfolded", "bool")), "unfold or fold one file in the selected session's Diff tab",
         changes_view=True),                                                 # a head's click, ↵ or Space
    Spec("worktree", Kind.OPEN, (Arg("path", "path", False, help="a folder the worktree list of the selected session's "
         "repository names, as it prints it, or a checkout the session worked in, as the list shows it; left out: the "
         "session's own"),), "show another worktree of the selected session's repository, or another checkout it "
         "worked in, in Files and the Diff tab", changes_view=True),
    Spec("rename", Kind.OPEN, (SESSION, Arg("label", "str", False, help="the app's own name for it; left out or empty: "
         "its CLI's name back")), "rename a session in this app's list (its label: nothing is typed into the "
         "session)", changes_view=True),                                     # the edit mode's field
    Spec("pin", Kind.OPEN, (SESSION, Arg("pinned", "bool", False, help="true pins it, false unpins it; left out: the "
         "other way")), "pin a session at the top of this app's list, above every session not pinned, the last "
         "pinned first; or unpin it: it goes back to its place", changes_view=True),  # the key `p`, the menu, the control
    MOVE,                                                                    # a drag, the arrows and their keys
    *GROUP_SPECS,                                                            # sessions grouped by hand
    Spec("filter", Kind.OPEN, (Arg("text", "str", False, help="the words typed; left out: the line closed"),),
         "filter the list and the history by words: every word, any case", changes_view=True),  # the key `/`
    Spec("filter-folder", Kind.OPEN, (Arg("folder", "path", False, help="a folder a session of the list runs in, as "
         "its `cwd`; left out: every folder again"),), "show one folder's sessions alone in the filter's line (the "
         "line opened if closed), or every folder again", changes_view=True),  # the offer's lines
    Spec("filter-clis", Kind.OPEN, (Arg("on", "bool", help="false: closed; what it leaves out stays so"),),
         "open or close the row of the CLIs' signs, where accounts are left out of the list", changes_view=True),  # `a`
    Spec("filter-source", Kind.OPEN, (Arg("source", "str", False, help="which account, by its name or its id as "
         "`accounts` lists them; left out: every account again"), Arg("shown", "bool", False, help="false leaves the "
         "account's sessions out of the list, true lists them; left out: this account's alone")), "leave an account's "
         "sessions out of the list, list them again, or list them alone (the row of the CLIs' signs opened)",
         changes_view=True),                                                 # a sign of the row, a row's menu
    Spec("filter-working", Kind.OPEN, (Arg("on", "bool", help="false: every session again"),), "show the sessions that "
         "work, are ready or need you alone in the filter's line (the line opened if closed), or every session again",
         changes_view=True),                                                 # the offer's line «Working»
    Spec("filter-leading", Kind.OPEN, (Arg("on", "bool", help="false: every session again"),), "show the session that "
         "leads the others and those with an order out alone in the filter's line (the line opened if closed), or every "
         "session again", changes_view=True),                                # the offer's line «Leading»
)
STAGE: Mapping[str, str] = {                                                 # each command's build label, one each
    **{spec.name: "3" for spec in SPECS},                                    # this family's label …
    "open-link": "4D", "reveal-link": "4D",                                  # … except links
    "palette": "4E", "font": "4E", "size": "4E", "corners": "4E", "import-palette": "4E",  # … and the settings
}


Change = Callable[[View, Mapping[str, object]], View]                        # one transition, from the arguments
VIEW: Mapping[str, Change] = {                                               # the commands that only change the view
    "wing": lambda v, a: set_wing(v, Wing(a["wing"]), bool(a["shown"])),     # one wing
    "fold": lambda v, a: fold(v),                                            # hide all, or bring back
    "unfold": lambda v, a: v if (v.wings or v.file is not None) else fold(v),  # only brings back (the reserved chord)
    "collapse": lambda v, a: collapse_section(v, Section(a["section"]), bool(a["collapsed"])),  # one section
    "show-subagent": lambda v, a: show_subagent(v, a.get("agent")),          # left out: `main`
    "toggle-branch": lambda v, a: toggle_branch(v),                          # the branch beside Files
    "widths": lambda v, a: set_shell_height(set_widths(v, a.get("bar"), a.get("file")), a.get("shell")),  # floors
    "centre": lambda v, a: set_centre(v, bool(a["shown"]) if "shown" in a else None),  # left out: the other way
    "diff-unfold": lambda v, a: (unfold_file if a["unfolded"] else fold_file)(v, str(a["path"])),  # one file
}
SETTINGS: Mapping[str, Callable[[Deps, Mapping[str, object]], object]] = {   # one call of `usecases.settings`
    "palette": lambda d, a: d.settings.set_palette(str(a["name"])),
    "font": lambda d, a: d.settings.set_font(str(a["family"])),
    "size": lambda d, a: d.settings.set_size(int(a["px"])),
    "corners": lambda d, a: d.settings.set_corners(str(a["value"])),
    "style": lambda d, a: d.settings.set_style(str(a["value"])),             # the signs in cells, or as lines
    "edge-peek": lambda d, a: d.settings.set_edge_peek(str(a["value"])),     # the edge peek
    "zoom": lambda d, a: d.settings.set_zoom(int(a["percent"])),             # a percent of the range
    "zoom-in": lambda d, a: d.settings.zoom_by(1),                           # one step up
    "zoom-out": lambda d, a: d.settings.zoom_by(-1),                         # one step down
    "zoom-reset": lambda d, a: d.settings.set_zoom(DEFAULTS.zoom),           # 100 %
    "import-palette": lambda d, a: d.settings.import_palette(str(a["source"]), str(a["value"])),
    "open-window": lambda d, a: asyncio.to_thread(d.open_window),            # the launcher's, off the loop
}


def register(table: Table, deps: Deps) -> None:
    """Enter this family's commands. A handler applies one transition of `model.view` through `deps.hub.apply`,
    or calls `deps.settings`; `select` also calls `deps.terminal.attach(row, explicit)` (the attach rule).
    `open-link` is one call of `usecases.links.Links.open_clicked`, `reveal-link` one of `reveal_clicked`;
    `reveal-file` one of `usecases.file_acts.FileActs.reveal`, `open-default` one of `open_default`; all built from
    what `deps` carries. `filter`, `filter-folder`, `filter-working`, `filter-leading`, `filter-clis` and
    `filter-source` share one `usecases.search.Search`."""
    search = _search(deps)                                                   # the filter's, its six commands'
    acts = FileActs(deps.hub, deps.sessions, deps.changes, deps.file_manager, deps.default_app)  # a Files row's
    grouped = handlers(deps)                                                 # the groups', by name
    for spec in SPECS:                                                       # every command of the family
        if spec.name == "open-link":                                         # the file pane, or a window
            table.register(spec, windows.open_link(deps, _selected))         # one call of it
        elif spec.name == "reveal-link":                                     # its folder, in the file manager
            table.register(spec, windows.reveal_link(deps))                  # one call of it
        elif spec.name == "reveal-file":                                     # a Files row, in its folder
            table.register(spec, lambda args, caller: acts.reveal(str(args["path"]), bool(args.get("window"))))
        elif spec.name == "open-default":                                    # a Files row's file, by the desktop
            table.register(spec, _open_default(deps, acts))                  # one call of it, or of the list's
        elif spec.name in grouped:                                           # a group made, ended, changed or moved
            table.register(spec, grouped[spec.name])                         # one call of a use case
        elif spec.name in VIEW:                                              # a transition of the view
            table.register(spec, _view(deps, VIEW[spec.name]))               # applied, saved, pushed
        elif spec.name in SETTINGS:                                          # a setting, or a window
            table.register(spec, _setting(deps, SETTINGS[spec.name]))        # one call of a use case
        elif spec.name == "filter-source":                                   # one account's rows alone
            table.register(spec, _filter_source(search, deps))               # who is called so, the sources know
        elif spec.name in ("filter", "filter-folder", "filter-working", "filter-leading", "filter-clis"):  # what narrows it
            table.register(spec, {"filter": _filter, "filter-folder": _filter_folder,  # one use case
                                  "filter-working": _filter_working, "filter-leading": _filter_leading,
                                  "filter-clis": _filter_clis}[spec.name](search))
        else:                                                                # select, open-file, close-file, redraw
            table.register(spec, {"select": _select, "open-file": _open_file, "close-file": _close_file,
                                  "redraw": windows.redraw, "next-waiting": _next_waiting,
                                  "worktree": _worktree, "rename": _rename,  # the worktree switch; a label
                                  "pin": _pin, "move": move,                 # on top, or back; put by hand
                                  "tab": _tab}[spec.name](deps))             # a tab


def _view(deps: Deps, change: Change) -> Handler:
    """A handler that applies one transition and answers the view as pushed."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """`hub.apply`: saved for the next start and pushed to every page."""
        return view_state(deps.hub.apply(lambda view: change(view, args)))   # the new view, as JSON
    return handler                                                           # registered


def _tab(deps: Deps) -> Handler:
    """`tab [tab]`: the view shows the tab named (left out: the next one, the `tab` key's); then, only when a page
    names `shell` (a click on «Shell», ↵ or a press on its words), the Shell tab's shell of the selected session is
    started when none runs (`TabShells.open`, which says a refusal in the session's words and never raises). The key,
    an outside caller and a kept layout only show the tab."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The view as pushed, whether a shell started or not."""
        view = deps.hub.apply(lambda v: set_tab(v, Tab(args["tab"]) if "tab" in args else None))  # saved, pushed
        deps.sessions.put_rows()                                             # the Diff numbers seen, or not, at once
        if args.get("tab") == Tab.SHELL.value and caller.via is Via.PAGE and deps.tab_shells is not None:  # asked
            await deps.tab_shells.open()                                     # started, or said why not
        return view_state(view)                                              # the view, as JSON
    return handler                                                           # registered


def _setting(deps: Deps, call: Callable[[Deps, Mapping[str, object]], object]) -> Handler:
    """A handler that makes one call of `usecases.settings` (or opens a window) and answers its result."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The one call, its result answered (awaited when it is a coroutine)."""
        result = call(deps, args)                                            # the one call
        return await result if inspect.isawaitable(result) else result       # `import_palette` is a coroutine
    return handler                                                           # registered


def _select(deps: Deps) -> Handler:
    """`select session [open] [now]`: the view selects the row, then the attach rule decides. A row other than
    the selected one first empties the panels (`sessions.let_go`) and has them re-rooted in a task this handler
    does not wait for, started before the attach."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Passing over a row (no `open`, no `now`) attaches only a running session, after a rest; `now` (a
        click) attaches at once the row a fresh read lists, waking one that is not
        running; `open` attaches at once, a session that is not running included (attaching restarts it: the caller
        or the person asked). A page's `select` of the key of a bring that could not be continued here, while it is
        kept, tries again in a task of its own and is answered at once. A row of the app's record
        is woken by a person's `open` or `now` only: refused to an outside caller before anything
        changes."""
        key = str(args["session"])                                           # the row named
        if caller.via is Via.PAGE and deps.wake is not None and deps.wake.retry(key):  # ↵ or a click on its card
            return view_state(deps.hub.view)                                 # the resume goes on by itself
        refuse_outside(deps.sessions, key)                                   # own rows only
        row = named_row(deps.sessions.shown_rows(), key)                     # the last poll's, a drawn one included
        explicit, click = bool(args.get("open", False)), bool(args.get("now", False))  # ↵, a click
        if (explicit or click) and _wakes(deps, row, caller):                # a wake is a person's
            raise RuntimeError(OUTSIDE_WAKE)                                 # nothing changes
        return view_state(await _selected(deps, row, explicit, click))       # selected; the view, as pushed
    return handler                                                           # registered


def _wakes(deps: Deps, row: Row, caller: Caller) -> bool:
    """Whether to open `row` would wake it for a caller that may not: a session that does not lead, for any that does
    not run; a terminal of the person's, for one that stands in the app's record alone. The lead was asked before."""
    if caller.via is Via.PAGE or deps.lead is not None and deps.lead.is_lead(caller):
        return False
    return row.recorded or caller.is_session and row.pid is None


async def _selected(deps: Deps, row: Row, explicit: bool, click: bool) -> View:
    """Select `row`, then the attach rule (`select`'s and `next-waiting`'s one path): another row than the selected
    one first empties the panels (`sessions.let_go`) and has them re-rooted in a task nobody waits for; a `click`
    that is not `explicit` is a click's open (`Terminal.attach_now`), else the attach rule. A row of the
    app's record opened (`explicit` or `click`) first runs the attach rule (the old pty closes, the
    `asleep` card shows), then starts the wake (`Wake.wake`), answered at once; with no wake, refused; where its CLI
    takes no conversation up again, the attach rule alone (the card says what still works)."""
    moved = row.key != deps.hub.view.selected                                # another row than the selected one
    if moved:                                                                # its panels must not show the old row's
        deps.sessions.let_go()                                               # emptied at once, nothing read
    view = deps.hub.apply(lambda v: select(v, row.key))                      # the shared selection, no await before
    deps.sessions.put_rows()                                                 # the Diff numbers seen, or not, at once
    if moved:                                                                # re-rooted in the background
        deps.sessions.follow_soon()                                          # never awaited: ↵ waits for this answer
    if row.recorded and (explicit or click) and deps.lifecycle.offers(row, "resume"):  # a lost session opened
        await deps.terminal.attach(row, explicit=False)                      # the old pty closes; `asleep` shows
        if deps.wake is None:                                                # no hang-up adapter: no wake here
            raise RuntimeError(NO_WAKE)                                      # said; the selection stays
        deps.wake.wake(row)                                                  # in a task of its own; refused in words
    elif click and not explicit:                                             # a click on a row
        await deps.terminal.attach_now(row)                                  # at once from a fresh read, woken
    else:                                                                    # an arrow, ↵, a caller, `w`
        await deps.terminal.attach(row, explicit=explicit)                   # the attach rule
    return view                                                              # as applied


def _next_waiting(deps: Deps) -> Handler:
    """`next-waiting` (the key `w`): the row `model.session.next_waiting` names, selected exactly as an
    arrow selects it (no `open`, no `now`: it wakes and opens nothing); with none, refused with the reason in the
    backend's words, `model.session.nobody_waits` (a `ValueError`, which the table answers as
    `{ok: false, error}`), and nothing changes."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """By the wait, longest first, from the last poll's rows: those drawn, and those of the accounts left out of
        the list, which goes on saying that they need the person; then those that the filter's line leaves out, and that
        line is closed, for the list goes on counting them as well."""
        rows = drawn_rows(deps.sessions, set_hidden_sources(deps.hub.view, ()),  # none hidden, by the filter's
                          led_keys(deps.hub.state().get("lead")))            # line
        key = next_waiting(rows, deps.hub.view.selected)                     # the next one, or None
        if key is None:                                                      # nobody else, of those
            rows = deps.sessions.shown_rows()                                # every one there is
            key = next_waiting(rows, deps.hub.view.selected)
            if key is None:                                                  # nobody else waits
                raise ValueError(nobody_waits(rows, deps.hub.view.selected))  # said why; nothing changes
            Search(deps.hub, deps.sessions, deps.clock).apply(None)          # the list whole, with that one in it
        return view_state(await _selected(deps, named_row(rows, key), explicit=False, click=False))  # an arrow's
    return handler                                                           # registered


def _open_file(deps: Deps) -> Handler:
    """`open-file path`: a path of the selected session's checkout, shown in the file pane."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Relative and inside the checkout lexically; its diff when the Diff tab lists it, else its text. Every
        read of it is confined again when the file pane fetches it (`file-diff`, `file`)."""
        path = checkout_path(str(args["path"]), "open-file", deps.hub.host)  # one spelling, inside the checkout
        kept = Kept()                                                        # a session's call: always the pane
        if caller.via is Via.PAGE:                                           # a press of the person's
            made = await deps.tree.outside.pressed(deps.default_app, _shown_row(deps), path, bool(args.get("window")))
            if not isinstance(made, Kept):                                   # opened outside: the pane stays as it is
                return made                                                  # said on the message line
            kept = made                                                      # the pane says why, if there is a why
        return view_state(open_in_pane(deps.hub, path, kept.why))            # shown, its mode by the one rule
    return handler                                                           # registered


def _shown_row(deps: Deps) -> Row | None:
    """The selected session as the last poll listed it, or None: whose files are listed."""
    return next((row for row in deps.sessions.rows() if row.key == deps.hub.view.selected), None)  # read now


def _open_default(deps: Deps, acts: FileActs) -> Handler:
    """`open-default path`: the Files menu's entry, one call of `FileActs.open_default`; with `listed`, the pane's «Open
    outside», one of `usecases.outside.Outside.ask`."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """A person's alone, by the table."""
        if not args.get("listed"):                                           # the menu's
            return await acts.open_default(str(args["path"]))                # as ever
        path = checkout_path(str(args["path"]), "open-default", deps.hub.host)  # one spelling, inside the checkout
        row = _shown_row(deps)                                               # whose file it is
        if row is None:                                                      # nothing selected
            raise LookupError(f"not opened: {path} names a file, and no session is selected")
        return await deps.tree.outside.ask(deps.default_app, row, path, bool(args.get("window")))  # by the list
    return handler                                                           # registered


def _close_file(deps: Deps) -> Handler:
    """`close-file`: the file pane closes."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The view and the panel, both."""
        view = deps.hub.apply(close_file)                                    # nothing open
        deps.hub.put("panels.file", None)                                    # no panel
        return view_state(view)                                              # the view, as pushed
    return handler                                                           # registered


def _worktree(deps: Deps) -> Handler:
    """`worktree [path]`: Files and the Diff tab of the selected session show another worktree of
    its repository, or another checkout it worked in (left out: its own). The path is accepted only if the list read
    at that moment names it (`Worktrees.pick`); anything else, or nothing selected, is refused in words and nothing
    changes. A change
    re-roots as the selection of another row does (`sessions.let_go`, the view, `follow_soon`)."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The folder Files shows now, `{shown}`; nothing is typed or sent to the session."""
        key = deps.hub.view.selected                                         # the session whose Files switch
        row = next((r for r in deps.sessions.shown_rows() if r.key == key), None)  # as the last poll listed it
        if deps.worktrees is None:                                           # a backend built without the switch
            raise RuntimeError("worktree: this backend reads no worktree list: nothing changed")
        try:
            if row is None:                                                  # nothing selected
                pick_worktree(deps.hub.view, None, None)                     # refused in the view's own words
            folder = await deps.worktrees.pick(row, args.get("path"))        # the list read now names it, or not
        except ValueError as error:                                          # refused: nothing changes
            raise ValueError(f"worktree: {error}") from None                 # the command named
        if deps.hub.view.selected != row.key:                                # another row selected meanwhile
            raise ValueError("worktree: the selection moved meanwhile: nothing changed")
        if folder != picked(deps.hub.view, row.key):                         # another worktree shown
            deps.sessions.let_go()                                           # emptied at once, nothing read
            deps.hub.apply(lambda view: pick_worktree(view, row.key, folder))  # kept for this session
            deps.sessions.follow_soon()                                      # re-rooted in the background
        return {"shown": deps.changes.shown_folder(row)}                     # the folder Files shows now
    return handler                                                           # registered


def _rename(deps: Deps) -> Handler:
    """`rename session [label]`: the app's own label, kept in its record (`usecases.hiding.Hiding.rename`)."""
    hiding = Hiding(deps.sessions, deps.lifecycle, deps.terminal, deps.hub, deps.wake)  # the use case

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Named in what is drawn (an asleep row included); a label out of bounds refused in words."""
        refuse_outside(deps.sessions, str(args["session"]))                  # own rows only
        row = named_row(deps.sessions.shown_rows(), str(args["session"]))    # listed or drawn
        return await hiding.rename(row, args.get("label"))                   # what the list now says
    return handler                                                           # registered


def _pin(deps: Deps) -> Handler:
    """`pin session [pinned]`: the pin kept in the app's record (`usecases.pinning.Pinning.pin`)."""
    pinning = Pinning(deps.sessions, deps.hub, deps.clock)                   # the use case

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Named in what is drawn (an asleep row included); a session outside the app refused in words."""
        refuse_outside(deps.sessions, str(args["session"]))                  # own rows only
        row = named_row(deps.sessions.shown_rows(), str(args["session"]))    # listed or drawn
        wanted = args.get("pinned")                                          # true, false, or left out
        return await pinning.pin(row, None if wanted is None else bool(wanted))  # the key, and whether pinned now
    return handler                                                           # registered


def _search(deps: Deps) -> Search:
    """The filter's use case, which follows every read of any list from here on (`Sessions.on_read`), every move of the
    selection (`Sessions.on_moved`: the folder let go) and every account that leaves (`Sources.on_removed`)."""
    search = Search(deps.hub, deps.sessions, deps.clock)                     # the use case
    deps.sessions.on_read(search.on_poll)                                    # the results follow the rows
    deps.sessions.on_moved(search.moved)                                     # the folder follows the selection
    deps.hub.subscribe(search.follow)                                        # and who leads the others
    deps.sources.on_removed(search.left)                                     # after the list let its rows go
    return search                                                            # one for the six commands


def _filter(search: Search) -> Handler:
    """`filter [text]` (the key `/`): the view's text set and the results put (`usecases.search.Search`)."""

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The view as pushed; a text over its bound refused in words."""
        return view_state(search.apply(args.get("text")))                    # saved and pushed, as every view change
    return handler                                                           # registered


def _filter_folder(search: Search) -> Handler:
    """`filter-folder [folder]` (the offer's lines): one folder's rows alone, or every folder again."""

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The view as pushed; a folder no listed session runs in refused in words."""
        folder = args.get("folder")                                          # a row's `cwd`, or left out
        return view_state(search.choose_folder(None if folder is None else str(folder)))  # saved and pushed
    return handler                                                           # registered


def _filter_source(search: Search, deps: Deps) -> Handler:
    """`filter-source [source] [shown]` (a sign of the row, a row's menu): an account left out, listed, or alone."""

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The view as pushed; no such account, or one with no session in the list, refused in words."""
        name, shown = args.get("source"), args.get("shown")                  # its name or its id; or left out
        return view_state(search.choose_source(None if name is None else source_of(deps.sources.named(str(name))),
                                               None if shown is None else bool(shown)))  # saved and pushed
    return handler                                                           # registered


def _filter_clis(search: Search) -> Handler:
    """`filter-clis on` (the robot of the Sessions head): the row of the CLIs' signs open, or closed."""

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The view as pushed; closed, every account is listed again."""
        return view_state(search.show_clis(bool(args["on"])))                # saved and pushed
    return handler                                                           # registered


def _filter_working(search: Search) -> Handler:
    """`filter-working on` (the offer's line «Working»): the active sessions alone, or every session again."""

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The view as pushed; with no session active, refused in words."""
        return view_state(search.choose_working(bool(args["on"])))           # saved and pushed
    return handler                                                           # registered


def _filter_leading(search: Search) -> Handler:
    """`filter-leading on` (the offer's line «Leading»): the one that leads and those at work for it, or every session."""

    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The view as pushed; while nobody leads, refused in words."""
        return view_state(search.choose_leading(bool(args["on"])))           # saved and pushed
    return handler                                                           # registered

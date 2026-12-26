"""The window's one view state and its transitions. Pure: every transition returns a new `View`.

What is in here is shared by every open page and changed only through commands. What stays local to a page (which
panel is open, the cursor, focus, scrolling, a drag in progress, the narrow-window rules) is not here. The Diff tab's
unfolded files are here, per session, but never in the layout: a reading state, folded at every start.
What the filter shows is here too, never in the layout: closed at every start (its transitions: `model.view_filter`).
The agent view's place in the list (`model.agents_place`) is here and in the layout, and no transition but `set_agents`
touches it. Each session's centre (its tab, its open file, its drawer) is kept while another is selected
(`model.centres`), and in the layout.
"""
from __future__ import annotations

from dataclasses import dataclass, replace                                   # the view and its transitions
from enum import Enum                                                        # tabs, wings, sections
from typing import Mapping                                                   # the stored layout

from ade.model.agents_place import AgentsPlace, from_saved, to_saved        # the agent view's place, as stored
from ade.model.by_cli import folds_from, order_from                          # the headings folded, and in order, as stored
from ade.model.path_form import LINUX                                        # the system left out: today's
from ade.model import centres as kept_map                                   # each session's centre, kept
from ade.model.centres import Centres, Kept                                  # the map; one centre

MIN_WIDTH = 160                                                              # px: the floor of a kept width
MIN_HEIGHT = 60                                                              # px: the floor of the shell's kept height
UNFOLDED_SESSIONS, UNFOLDED_PATHS = 20, 100                                  # the Diff tab's unfolded files kept:
                                                                             # the sessions used last, the paths of each
_NO_FILE = "no file is open: the session is hidden only beside an open file"  # `set_centre`'s refusal
_NO_SESSION = "no session is selected: the Diff tab unfolds the selected session's files"  # `diff-unfold`'s refusal
_NO_PICK = "no session is selected: a worktree is picked for the selected session"  # `worktree`'s refusal


class Tab(str, Enum):
    """The centre pane's three tabs."""
    SESSION = "session"                                                      # the terminal and the subagent strip
    DIFF = "diff"                                                            # the session's changes
    SHELL = "shell"                                                          # a shell of the session, the pane's height


class Wing(str, Enum):
    """The two wings around the pane, each shown or hidden on its own. The top line's wing left with its
    region (one line over the session); a kept layout that names it is read without it (`_members`)."""
    BAR = "bar"                                                              # the left bar
    MENU = "menu"                                                            # the key menu


class Section(str, Enum):
    """The left bar's two sections: what every CLI's session has. The published pages' section left (they are on the
    line over their session); a kept layout that names it is read without it (`_members`)."""
    SESSIONS = "sessions"                                                    # the list
    FILES = "files"                                                          # the tree


@dataclass(frozen=True)
class Shown:
    """What the fold control hid, to bring back exactly."""
    wings: frozenset[Wing]                                                   # the wings that were shown
    file: str | None                                                         # the file that was open
    centre: bool = True                                                      # the session beside it, or the file alone
    start: bool = False                                                      # hidden by a start, not by the fold


@dataclass(frozen=True)
class Widths:
    """The two widths the drag handles keep, in CSS pixels. Each is None until the person drags it: the page's
    rule then applies (the bar's min(360, max(240, 32% of the window)), `--bar-width`; the file pane's min(460,
    max(300, 40% of the window))), which only the page can compute; a
    number is a width the person chose."""
    bar: int | None = None                                                   # bar | centre; None: never dragged
    file: int | None = None                                                  # centre | file; None: never dragged
    shell: int | None = None                                                 # the shell's height; None: the rule


@dataclass(frozen=True)
class View:
    """The shared view. The default is the home state: the session alone, no wing, no file. `centre`
    False is the file alone: the centre pane hidden beside an open file, never without one. `unfolded`
    holds, per session key, the files unfolded in its Diff tab, the oldest unfolded first, the session used longest
    ago first: each session keeps its own while another is selected."""
    selected: str | None = None                                              # a row's key
    tab: Tab = Tab.SESSION                                                   # the centre's tab
    file: str | None = None                                                  # the open file, relative to the checkout
    wings: frozenset[Wing] = frozenset()                                     # the wings shown
    remembered: Shown | None = None                                          # what the last fold hid
    collapsed: frozenset[Section] = frozenset()                              # the collapsed sections
    subagent: str | None = None                                              # the subagent shown; None is `main`
    branch_shown: bool = True                                                # the branch beside the Files label
    widths: Widths = Widths()                                                # the kept widths
    centre: bool = True                                                      # the centre pane shown
    unfolded: tuple[tuple[str, tuple[str, ...]], ...] = ()                   # key → its unfolded files
    picks: tuple[tuple[str, str], ...] = ()                                  # key → the worktree Files shows
    filter: str | None = None                                                # the filter's text; None: closed
    shell: bool = False                                                      # the shell's drawer shown
    last: str | None = None                                                  # the key last selected, kept with none
    agents: AgentsPlace | None = None                                        # the agent view's row; None: none
    centres: Centres = ()                                                    # key → its centre left, the oldest first
    only_folder: str | None = None                                           # the filter's folder (`~/…`); None: all
    only_working: bool = False                                               # the filter's «Working»; False: all
    only_leading: bool = False                                               # the filter's «Leading»; False: all
    hidden_sources: tuple[str, ...] = ()                                     # the accounts left out of the list, by
                                                                             # their ids ("" the first one's), sorted
    cli_row: bool = False                                                    # the row of the CLIs' signs, open or not
    kept: str | None = None                                                  # the row it goes on drawing at rest
    folded_clis: tuple[str, ...] = ()                                        # the folded headings (`model/by_cli`), sorted
    cli_order: tuple[str, ...] = ()                                          # the headings a hand moved, as they stand


def select(view: View, key: str | None) -> View:
    """Select a row (or none). The subagent shown returns to `main` and the centre pane is shown. A new key keeps
    the centre left (its tab, its open file, its drawer: `model.centres`) and shows the picked session's own: a
    session never picked, or nothing selected, shows the Session tab, no file, the drawer closed. A row selected is
    also the last one (`last`, what the start card offers to resume); selecting none keeps the last one as it was.

    Selecting the same row again only returns to `main` (it also attaches again). A new key drops the file a fold
    remembered from the window's memory (it belongs to the left session's folder, which keeps it) and puts the picked
    session's file there while the fold is in force (`_recall`). The first pick after a start «the session alone»
    brings back the wings the start hid, or not (`_first_pick`)."""
    last = view.last if key is None else key                                 # the last row selected, kept with none
    if key == view.selected:                                                 # the same row, or none again
        return replace(view, subagent=None, centre=True, last=last)          # back to the live terminal, shown
    shown = view.file is not None                                            # a file in sight before the pick
    view = _first_pick(_leave(view), key)                                    # the centre left kept; the start's wings
    view = replace(view, selected=key, subagent=None, centre=True, last=last)  # a new session, the last one
    return _recall(view, key, shown)                                         # its own centre


def _leave(view: View) -> View:
    """The selected session's centre kept in the map (its file: the open one, else the one a fold hid) and the
    window's centre emptied (the Session tab, no file, the drawer closed); the fold's memory drops its file, the
    wings and the start's mark stay. Nothing selected: nothing kept."""
    memory = view.remembered                                                 # what the last fold hid
    hidden = memory.file if memory is not None else None                     # a file the fold put away
    centres = view.centres                                                   # the others' centres
    if view.selected is not None:                                            # a session is left
        file = view.file if view.file is not None else hidden                # open, or folded away
        centres = kept_map.keep(centres, view.selected, Kept(view.tab.value, file, view.shell))  # kept, or not
    if hidden is not None:                                                   # a file of the left session's folder
        memory = replace(memory, file=None, centre=True)                     # the wings stay, the file goes
    return replace(view, tab=Tab.SESSION, file=None, shell=False, remembered=memory, centres=centres)


def _first_pick(view: View, key: str | None) -> View:
    """«Resume where I left»: the first pick after a start «the session alone» (nothing selected, a memory the start
    marked). Of the last row, the wings the start hid come back beside the ones shown since, and the memory is spent;
    of another row, the wings stay hidden and the memory becomes the person's own (the fold brings them back)."""
    memory = view.remembered                                                 # what the start or the fold hid
    if view.selected is not None or key is None or memory is None or not memory.start:  # not that pick
        return view                                                          # as it is
    if key == view.last:                                                     # «Resume where I left»
        return replace(view, wings=view.wings | memory.wings, remembered=None)  # the union; the memory spent
    return replace(view, remembered=replace(memory, start=False))            # hidden still, an ordinary memory


def _recall(view: View, key: str | None, shown: bool) -> View:
    """The picked session's centre taken out of the map into the window (nothing selected: the default stays). Its
    file goes into the fold's memory while the fold is in force (no wing shown, no file shown before the pick, a
    memory held): the window stays folded, and the next unfold shows it."""
    if key is None:                                                          # nothing selected
        return view                                                          # the default centre
    kept, centres = kept_map.recall(view.centres, key)                       # its centre, out of the map
    view = replace(view, tab=_tab(kept.tab), shell=kept.drawer, centres=centres)  # its tab, its drawer
    if not view.wings and not shown and view.remembered is not None:         # the fold in force
        return replace(view, remembered=replace(view.remembered, file=kept.file, centre=True))  # put away
    return replace(view, file=kept.file)                                     # shown


def _tab(value: object) -> Tab:
    """A tab kept as its text: a known one, else the Session tab."""
    known = isinstance(value, str) and value in {t.value for t in Tab}       # a text this version knows
    return Tab(value) if known else Tab.SESSION                              # else the Session tab


def set_agents(view: View, place: AgentsPlace | None) -> View:
    """The agent view's place in the list (None: its row goes); nothing else changes."""
    return replace(view, agents=place)                                       # the selection untouched


def follow_row(view: View, key: str) -> View:
    """The selection follows its conversation to the row `key` (`model.session.followed_key`): the same
    conversation under its new key, so the tab, the open file, the fold's memory, the subagent shown, the centre and
    everything else stay (`select` closes the file for a new key: not used here). The files unfolded in its Diff tab
    move to the new key in their place, and so does its worktree picked in Files; an entry
    already kept under the new key is replaced. A centre kept under the new key is dropped: the selected session's
    centre is the view's own. The last row selected is the new key too."""
    centres = kept_map.drop(view.centres, key)                               # never the selected session's entry
    if view.selected is None or view.selected == key:                        # nothing to move
        return replace(view, selected=key, last=key, centres=centres)        # only the key, the last one with it
    unfolded = tuple((key if old == view.selected else old, paths) for old, paths in view.unfolded if old != key)
    picks = tuple((key if old == view.selected else old, folder) for old, folder in view.picks if old != key)  # W
    return replace(view, selected=key, unfolded=unfolded, picks=picks, last=key, centres=centres)  # files, pick


def follow_kept(view: View, old: str, new: str) -> View:
    """The conversation of the row `old`, which is not the selected one, goes on in the row `new`: what is kept of it for
    the next look (its centre, its unfolded files, its picked worktree) goes along."""
    def named(kept: tuple) -> tuple:
        """Each under its row's key now."""
        return tuple((new if key == old else key, what) for key, what in kept if key != new)
    return replace(view, centres=named(view.centres), unfolded=named(view.unfolded), picks=named(view.picks),
                   last=new if view.last == old else view.last)


def set_tab(view: View, tab: Tab | None = None) -> View:
    """Show a tab; with None, the next one in turn (the `tab` key). The centre is shown: a tab asked for is seen."""
    if tab is None:                                                          # the `tab` key
        tab = list(Tab)[(list(Tab).index(view.tab) + 1) % len(Tab)]          # the next, the last back to the first
    return replace(view, tab=Tab(tab), centre=True)                          # a value of the enum, shown


def open_file(view: View, path: str) -> View:
    """Open a file in the file pane; opened while folded it is simply shown. The centre stays as it is:
    files are browsed one after another, alone or beside the session."""
    return replace(view, file=path)                                          # shown; the fold's memory is untouched


def close_file(view: View) -> View:
    """Close the file pane; the centre comes back (it is never hidden without a file)."""
    return replace(view, file=None, centre=True)                             # nothing open, the session shown


def set_centre(view: View, shown: bool | None = None) -> View:
    """Show or hide the centre pane beside the open file (the file alone); with None, the other way.
    Hiding it with no file open raises `ValueError` in words a command answers: the window is never empty."""
    centre = (not view.centre) if shown is None else bool(shown)             # shown after this, as asked
    if not centre and view.file is None:                                     # nothing would be left in its place
        raise ValueError(_NO_FILE)                                            # refused, said
    return replace(view, centre=centre)                                      # shown or hidden


def set_wing(view: View, wing: Wing, shown: bool) -> View:
    """Show or hide one wing by itself; a wing opened while folded is simply shown."""
    wings = view.wings | {Wing(wing)} if shown else view.wings - {Wing(wing)}  # added or taken away
    return replace(view, wings=frozenset(wings))                             # the fold's memory is untouched


def unfold_file(view: View, path: str) -> View:
    """Unfold one file in the selected session's Diff tab (`diff-unfold`): the path is added last. It is
    kept as given (relative, as the tab lists it) and not checked against the listed files: nothing is read for it,
    and a file the tab does not list unfolds nothing. Bounded: `UNFOLDED_PATHS` a session (the one unfolded longest
    ago is folded again) and `UNFOLDED_SESSIONS` sessions (the one used longest ago is forgotten). With nothing
    selected, `ValueError` in words a command answers."""
    return _unfolded(view, path, True)                                       # added


def fold_file(view: View, path: str) -> View:
    """Fold one file again in the selected session's Diff tab; a file that is not unfolded stays folded. With nothing
    selected, `ValueError` as `unfold_file`."""
    return _unfolded(view, path, False)                                      # taken out


def unfolded_paths(view: View) -> list[str]:
    """The selected session's unfolded files, sorted: what its Diff tab draws open; none with nothing selected."""
    return sorted(dict(view.unfolded).get(view.selected, ()))               # pushed as `ViewState.unfolded`


def _unfolded(view: View, path: str, unfolded: bool) -> View:
    """The selected session's files with `path` added last or taken out; that session becomes the one used last; both
    bounds applied. A session left with no file is not kept."""
    if view.selected is None:                                                # no session's tab
        raise ValueError(_NO_SESSION)                                         # refused, said
    kept = dict(view.unfolded)                                               # key → paths, the session used last last
    paths = tuple(p for p in kept.pop(view.selected, ()) if p != path)       # without it, in their order
    if unfolded:                                                             # unfolded: the newest last
        paths = (*paths, path)[-UNFOLDED_PATHS:]                             # past the bound the oldest is folded
    if paths:                                                                # something left to keep
        kept[view.selected] = paths                                          # the session used last
    return replace(view, unfolded=tuple(kept.items())[-UNFOLDED_SESSIONS:])  # past the bound the oldest is forgotten


def picked(view: View, key: str) -> str | None:
    """The worktree Files shows for the session `key`, as git lists its folder; None: its own."""
    return dict(view.picks).get(key)                                         # read by `usecases._checkout.Locator`


def pick_worktree(view: View, key: str | None, folder: str | None) -> View:
    """Files shows the worktree `folder` for the session `key` (None: its own, the entry goes). For the selected
    session the open file closes and the fold's memory drops its file, as `select` does: a file belongs to the
    worktree it was opened in; for another session its kept centre drops its file, for the same reason. The same pick
    again changes nothing. Bounded as the unfolded files are (the session used longest ago forgotten). `key` None:
    `ValueError` in words a command answers."""
    if key is None:                                                          # no session's Files
        raise ValueError(_NO_PICK)                                            # refused, said
    if picked(view, key) == folder:                                          # already shown
        return view                                                          # nothing moves
    kept = {k: f for k, f in view.picks if k != key}                         # the others, in their order
    if folder is not None:                                                   # another worktree: kept last
        kept[key] = folder                                                   # the session used last
    view = replace(view, picks=tuple(kept.items())[-UNFOLDED_SESSIONS:])     # past the bound the oldest is forgotten
    if key != view.selected:                                                 # another session's pick (a fallback)
        return replace(view, centres=kept_map.drop_file(view.centres, key))  # the selected file stays; its own goes
    remembered = view.remembered                                             # what the last fold hid
    if remembered is not None and remembered.file is not None:               # a file of the old worktree
        remembered = Shown(remembered.wings, None)                           # the wings stay, the file goes
    return replace(view, file=None, centre=True, remembered=remembered)      # nothing of the old worktree open


def drop_pick(view: View, key: str) -> View:
    """The session `key` shows its own worktree again (its pick's folder is gone): `pick_worktree` with none."""
    return pick_worktree(view, key, None)                                    # the own, the same transition


def _shows_something(view: View) -> bool:
    """True when a wing or the file is shown: the fold control then hides, else it brings back."""
    return bool(view.wings) or view.file is not None                         # wings, or the file


def fold(view: View) -> View:
    """The fold control: when a wing or a file is shown, hide them all and remember that set (the
    file alone included: the centre is shown while folded); when nothing is shown, bring back what was remembered
    (both wings when nothing was).

    Bringing back spends the memory: the next fold remembers what is shown then."""
    if _shows_something(view):                                               # something to hide
        return replace(view, wings=frozenset(), file=None, centre=True,      # hidden; the session shown
                       remembered=Shown(view.wings, view.file, view.centre))  # kept
    if view.remembered is None:                                              # nothing remembered
        return replace(view, wings=frozenset(Wing))                          # both wings
    back = view.remembered                                                   # what the last fold hid
    return replace(view, wings=back.wings, file=back.file, centre=back.centre or back.file is None,  # exactly that
                   remembered=None)                                         # the memory spent


def alone(view: View) -> View:
    """The start «the session alone», over the layout once nothing is selected (`select(view, None)` first: the
    session left keeps its centre): the Session tab, no file, no wing shown, the drawer closed; the widths, the
    collapsed sections, the branch's toggle, the centres kept, the last row and the agent view's place stay. The
    wings that were shown go into the fold's memory, marked as hidden by the start (`select`'s first pick of the last
    row brings them back); with none shown, the memory stays as it reads, its mark included."""
    memory = Shown(view.wings, None, True, True) if view.wings else view.remembered  # the start's, or as it was
    return replace(view, tab=Tab.SESSION, file=None, wings=frozenset(), shell=False, centre=True, subagent=None,
                   remembered=memory)                                       # the frame kept, nothing shown


def unmarked(view: View) -> View:
    """A start that hides nothing (`as_left`, `start_screen`): a memory read with the start's mark is the person's
    own from now on (a mark is the run's that hid the wings; no first pick of this run brings them back)."""
    if view.remembered is None or not view.remembered.start:                 # no mark
        return view                                                          # as it is
    return replace(view, remembered=replace(view.remembered, start=False))   # an ordinary memory


def collapse_section(view: View, section: Section, collapsed: bool) -> View:
    """Collapse or expand one section of the left bar."""
    sections = view.collapsed | {Section(section)} if collapsed else view.collapsed - {Section(section)}
    return replace(view, collapsed=frozenset(sections))                      # one section changed


def show_subagent(view: View, agent: str | None) -> View:
    """Show a subagent's transcript in place of the terminal, or `main` with None. An empty name is
    `main` too. The centre is shown: the transcript asked for is seen."""
    return replace(view, subagent=agent or None, centre=True)                # "" reads as `main`


def toggle_branch(view: View) -> View:
    """Hide or show the branch beside the Files label."""
    return replace(view, branch_shown=not view.branch_shown)                 # the other way


def set_widths(view: View, bar: int | None = None, file: int | None = None) -> View:
    """Keep new widths, each at least `MIN_WIDTH`; None leaves one as it is (a bar never dragged stays None). A
    smaller width is raised to it."""
    widths = replace(view.widths, bar=view.widths.bar if bar is None else max(MIN_WIDTH, bar),  # the bar's
                     file=view.widths.file if file is None else max(MIN_WIDTH, file))  # the file pane's; the height kept
    return replace(view, widths=widths)                                      # both kept


def set_shell(view: View, shown: bool | None) -> View:
    """The shell's drawer shown or hidden; None: the other way. Nothing else changes."""
    return replace(view, shell=not view.shell if shown is None else bool(shown))  # kept in the layout


def set_shell_height(view: View, height: int | None) -> View:
    """Keep the drawer's dragged height, at least `MIN_HEIGHT`; None leaves it (the page's rule while never dragged:
    35 % of the pane, at least six lines, at most 70 %, which only the page can compute)."""
    if height is None:                                                       # not dragged
        return view                                                          # as it is
    return replace(view, widths=replace(view.widths, shell=max(MIN_HEIGHT, height)))  # the widths kept


def to_layout(view: View) -> dict[str, object]:
    """The part of the view that is kept across starts (widths, collapsed sections, the wings, what was
    open), as plain JSON for `adapters.settings_store.save_layout`.

    Kept: the selection, the tab, the open file, the wings, the fold's memory, the collapsed sections, the
    branch's toggle, the widths, the centre, the last row selected, the agent view's place and each other session's
    centre (`centres`, written only when one is kept; a memory's `start` only when set) and the CLIs' headings, folded and in order. Not kept: the subagent
    shown (a start returns to `main`), the Diff tab's unfolded files (a reading state: every file is folded again
    at a start) and the worktrees picked, so a file opened under a pick is not kept either (it would be read in the
    session's own folder after a start)."""
    picked = frozenset(key for key, _ in view.picks)                         # the sessions showing another worktree
    own = view.selected in picked                                            # the selected one among them
    layout = {"selected": view.selected, "tab": view.tab.value, "file": None if own else view.file,  # what was open
              "wings": sorted(w.value for w in view.wings), "remembered": _memory(view.remembered, own),  # the fold
              "collapsed": sorted(s.value for s in view.collapsed), "branch_shown": view.branch_shown,
              "widths": {"bar": view.widths.bar, "file": view.widths.file, "shell": view.widths.shell},  # plain JSON
              "centre": view.centre, "shell": view.shell, "last": view.last,  # the drawer; the last row selected
              "agents": None if view.agents is None else to_saved(view.agents)}  # the agent view's row
    saved = kept_map.to_saved(view.centres, picked)                          # the other sessions' centres
    if saved:                                                                # any kept: a layout with none is as before
        layout["centres"] = saved                                            # the oldest first
    if view.folded_clis:                                                     # the same: none is as before
        layout["folded_clis"] = list(view.folded_clis)                       # the folded headings
    if view.cli_order:                                                       # the same
        layout["cli_order"] = list(view.cli_order)                           # as they stand
    return layout                                                            # plain JSON


def _memory(memory: Shown | None, own: bool) -> dict[str, object] | None:
    """The fold's memory as plain JSON (its file left out when `own`: a file of a picked worktree); `start` written
    only when set."""
    if memory is None:                                                       # nothing remembered
        return None                                                          # written as null
    saved = {"wings": sorted(w.value for w in memory.wings), "file": None if own else memory.file,  # what it hid
             "centre": memory.centre}                                        # the file alone, or beside the session
    if memory.start:                                                         # hidden by a start
        saved["start"] = True                                                # its mark
    return saved                                                             # plain JSON


def _text(value: object) -> str | None:
    """A non-empty string, else None."""
    return value if isinstance(value, str) and value else None              # anything else: absent


def _members(value: object, enum: type) -> frozenset | None:
    """The known members of `enum` named in a list; None when `value` is not a list. An unknown name is
    dropped, the rest kept."""
    if not isinstance(value, list):                                          # another shape
        return None                                                          # the caller's default
    known = {m.value: m for m in enum}                                       # value → member
    return frozenset(known[v] for v in value if isinstance(v, str) and v in known)  # what this version knows


def _width(value: object, default: int | None) -> int | None:
    """A kept width: an integer, raised to `MIN_WIDTH`; anything else (missing, null, another type) the default."""
    if not isinstance(value, int) or isinstance(value, bool):                # another shape
        return default                                                       # the default width
    return max(MIN_WIDTH, value)                                             # never below the floor


def _height(value: object) -> int | None:
    """A kept height of the shell's drawer: an integer, raised to `MIN_HEIGHT`; anything else None (the rule)."""
    if not isinstance(value, int) or isinstance(value, bool):                # another shape
        return None                                                          # never dragged
    return max(MIN_HEIGHT, value)                                            # never below the floor


def _remembered(value: object) -> Shown | None:
    """The fold's memory: `{wings, file, centre}` and the start's mark (`start`: true, else none), else None; a
    memory of nothing is None (a fold only remembers what it hid, and with nothing remembered the next fold brings
    back both wings)."""
    if not isinstance(value, Mapping):                                       # absent or another shape
        return None                                                          # nothing remembered
    wings, file = _members(value.get("wings"), Wing) or frozenset(), _text(value.get("file"))  # what it hid
    if not wings and not file:                                               # nothing hidden
        return None                                                          # nothing remembered
    return Shown(wings, file, _centre(value.get("centre"), file), value.get("start") is True)  # with its mark


def _centre(value: object, file: str | None) -> bool:
    """A kept centre: False only when it says so and a file is open beside it (never an empty window)."""
    return not (value is False and file is not None)                         # anything else reads as shown


def from_layout(data: Mapping[str, object], host: str = LINUX) -> View:
    """The view a start opens with, from what `load_layout` returned; anything missing or of another shape takes
    its default, so an old or damaged file gives the home state rather than an error. Inside a list, an
    unknown name is dropped and the known ones kept. A file with no last row selected (written before it was kept)
    takes its selection as the last one; a place of the agent view of another shape, or none, is none. The centres
    kept (`model.centres.from_saved`) never hold the selected row's: its centre is the one the file names. `host`: whose
    paths the file holds."""
    if not isinstance(data, Mapping):                                        # no file, or not an object
        return View()                                                        # the home state
    widths = data.get("widths") if isinstance(data.get("widths"), Mapping) else {}  # `{bar, file}`
    branch = data.get("branch_shown")                                        # a boolean
    file = _text(data.get("file"))                                           # the file left open
    selected = _text(data.get("selected"))                                   # the row left selected
    centres = kept_map.from_saved(data.get("centres"))                       # the other sessions' centres
    return View(selected=selected, last=_text(data.get("last")) or selected,  # the row left selected; the last one
                tab=_tab(data.get("tab")),                                   # the tab left shown
                centres=kept_map.drop(centres, selected) if selected else centres,  # never the selected one's
                file=file, centre=_centre(data.get("centre"), file),         # the file left open, alone or not
                wings=_members(data.get("wings"), Wing) or frozenset(),       # the wings left shown
                remembered=_remembered(data.get("remembered")),              # what the last fold hid
                collapsed=_members(data.get("collapsed"), Section) or frozenset(),  # the sections left collapsed
                branch_shown=branch if isinstance(branch, bool) else True,   # the branch's toggle
                widths=Widths(_width(widths.get("bar"), None), _width(widths.get("file"), None),  # None: the rule
                              _height(widths.get("shell"))),                 # the shell's height
                shell=data.get("shell") is True,                             # the drawer left shown
                folded_clis=folds_from(data.get("folded_clis")),              # the headings left folded
                cli_order=order_from(data.get("cli_order")),                 # and in this order
                agents=from_saved(data.get("agents"), host))                 # the agent view's row, or none

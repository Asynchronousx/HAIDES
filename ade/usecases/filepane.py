"""The file pane's one rule («Opening a changed file shows its diff; opening any other shows it read-only»):
which mode a file opens in. One home for the three ways a file reaches the pane: `open-file` (`commands/arrange`),
a Shift+click on a path (`usecases/links`) and a file left open at the last start (`launcher.start`), so that
the rule has one copy. The edge peek's right edge reads the same facts
for the file the last fold put away (`folded_file`, the command `folded-file`).
"""
from __future__ import annotations

from ade.model.file_views import two_views                                   # the head's switch, by the name
from ade.model.filekind import file_kind                                     # and its glyph
from ade.model.outside import kind_outside                                   # whether a press opens it outside
from ade.model.state import FilePaneState, Problem                                    # what the pane is told
from ade.model.view import View, open_file                                   # the shared view's transition
from ade.usecases.view import ViewHub                                        # the view, the pushed Diff tab


def pane_for(hub: ViewHub, path: str, why: str = "") -> FilePaneState:
    """`panels.file` for `path` (relative to the selected session's checkout): `diff` when the pushed Diff tab lists
    it, in either group, else `text`; its kind (`model.filekind`), which the pane's head draws; and `two_views` for a
    file of `model.file_views`, shown formatted, whatever its mode, while the setting of that name says so; `outside`
    for one that a press opens outside the app (`model.outside`), which the pane then offers. `why`: a press could not, so it
    is not offered again."""
    diff = hub.state()["panels"]["diff"] or {"first": [], "second": []}      # the Diff tab as pushed
    changed = any(f["path"] == path for f in [*diff["first"], *diff["second"]])  # a changed file
    facts = FilePaneState(path=path, mode="diff" if changed else "text",  # its mode
                          note=Problem(kind="outside", message=why, raw=None) if why else None,  # said over it
                          file_kind=file_kind(path))                         # and its kind
    kind = two_views(path)                                                   # Markdown, or another kind of the table
    if kind is not None:                                                     # it has a second view
        facts["two_views"] = kind                                            # left out for every other file
    if kind_outside(path) is not None and not why:                           # a film that no press has tried yet
        facts["outside"] = True                                              # left out likewise
    return facts                                                             # as the page takes them


def folded_file(hub: ViewHub) -> FilePaneState | None:
    """The facts `pane_for` gives for the file the last fold put away (`View.remembered.file`; a selection of another
    row drops it, so it is the selected session's), for the edge peek's right edge. None while a file is
    open (it is shown) and when the fold put no file away. A read: nothing is applied, kept or pushed."""
    view = hub.view                                                          # the shared view as it is
    if view.file is not None or view.remembered is None or view.remembered.file is None:  # shown, or none put away
        return None                                                          # nothing to peek
    return pane_for(hub, view.remembered.file)                               # its mode by the one rule


def open_in_pane(hub: ViewHub, path: str, why: str = "") -> View:
    """Show `path` in the file pane: the shared view's file (shown even while folded) and its panel, pushed; with `why`
    when a press could not open it outside."""
    view = hub.apply(lambda v: open_file(v, path))                           # the view: saved, pushed
    hub.put("panels.file", pane_for(hub, path, why))                         # its mode
    return view                                                              # for the caller's answer

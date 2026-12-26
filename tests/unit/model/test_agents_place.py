"""The agent view's place (`model.agents_place`), its field in the view (`View.agents`, `set_agents`), the layout and
the pushed view: what is kept, what is read back, what every other transition leaves alone. Pure: no file, no clock.
"""
import pytest                                                                # the cases of one rule

from ade.model import paths, state                                           # the folder's words, before and after
from ade.model.agents_place import AgentsPlace, from_saved, to_saved         # under test
from ade.model.settings import EFFORTS, MODELS                               # the command's own choices
from ade.model.view import (View, fold, follow_row, from_layout, select, set_agents, set_tab,
                            to_layout)                                       # the view's transitions
from ade.model.view_filter import set_filter                                 # the filter's words
from ade.model.view_state import view_state                                  # the view as pushed

GARDEN = "/home/user/garden"                                                 # a made-up folder
PLACE = AgentsPlace(GARDEN, "opus", "high")                                  # a place with both flags


def test_a_place_takes_an_absolute_folder_and_the_commands_own_choices():
    # Catches: a place the `agent-view` command would refuse (its row's press would then fail every time).
    assert [AgentsPlace(GARDEN, m, None).model for m in MODELS] == list(MODELS)  # each of the four
    assert [AgentsPlace(GARDEN, None, e).effort for e in EFFORTS] == list(EFFORTS)  # each of the five
    assert AgentsPlace(GARDEN) == AgentsPlace(GARDEN, None, None)            # no flag
    for folder, model, effort in (("garden", None, None), ("", None, None), (GARDEN, "auto", None),
                                  (GARDEN, None, "auto"), (GARDEN, "made-up", None), (None, None, None)):
        with pytest.raises(ValueError):                                      # refused in words
            AgentsPlace(folder, model, effort)


def test_a_saved_place_reads_back_as_itself():
    # Catches: a place that does not survive the layout file (a field renamed, a flag dropped).
    assert to_saved(PLACE) == {"folder": GARDEN, "model": "opus", "effort": "high"}  # the stored shape
    assert from_saved(to_saved(PLACE)) == PLACE and from_saved(to_saved(AgentsPlace(GARDEN))) == AgentsPlace(GARDEN)


@pytest.mark.parametrize("data", [None, "garden", [GARDEN], {}, {"folder": GARDEN},
                                  {"folder": GARDEN, "model": None, "effort": None, "extra": 1},
                                  {"folder": "garden", "model": None, "effort": None},
                                  {"folder": GARDEN, "model": "made-up", "effort": None},
                                  {"folder": GARDEN, "model": None, "effort": 3},
                                  {"folder": 7, "model": None, "effort": None}])
def test_anything_but_exactly_the_stored_shape_is_no_place(data):
    # Catches: a layout written by hand or by another build read as a place (or refused with an error).
    assert from_saved(data) is None                                          # no place, never an error


def test_the_place_is_kept_in_the_layout_and_read_back():
    # Catches: a place pushed but not kept for the next start, or a layout of an older build refused.
    view = set_agents(View(selected="k"), PLACE)                             # the view opened
    assert to_layout(view)["agents"] == to_saved(PLACE) and to_layout(View())["agents"] is None
    assert from_layout(to_layout(view)).agents == PLACE                      # read back
    assert from_layout({"selected": "k"}).agents is None                     # an older file: no place
    assert from_layout({"selected": "k", "agents": "made-up"}) == View(selected="k", last="k")  # the rest read


def test_no_transition_but_its_own_touches_the_place():
    # Catches: the place dropped by a selection, a follow, a tab, a fold or the filter.
    view = set_agents(View(), PLACE)                                         # the view opened
    for change in (lambda v: select(v, "k"), lambda v: select(v, None), lambda v: follow_row(v, "j"),
                   lambda v: set_tab(v), fold, lambda v: set_filter(v, "x")):
        view = change(view)                                                  # one after the other
        assert view.agents == PLACE                                          # untouched
    assert set_agents(view, None).agents is None and set_agents(view, None).selected == view.selected  # its own


def test_the_place_is_pushed_with_its_folders_words():
    # Catches: a row whose second line is not the folder as a session row writes it (`folder_name`, called).
    assert view_state(View())["agents"] is None                              # no row
    assert view_state(set_agents(View(), PLACE))["agents"] == {"folder": GARDEN, "where": "garden", "model": "opus",
                                                               "effort": "high"}
    assert view_state(set_agents(View(), AgentsPlace("/")))["agents"]["where"] == "/"  # the root as written


def test_the_folders_words_have_one_rule():
    # Catches: a second copy of the row's folder rule (the view's row and a session row could then differ).
    assert state.folder_name is paths.folder_name                            # moved, imported where it was
    assert [paths.folder_name(p) for p in ("/a/b", "/a/b/", "/")] == ["b", "b", "/"]


def test_a_worktree_that_a_cli_keeps_inside_the_repository_says_which_one_it_is_of():
    # Catches: a row that says «note» and leaves open which of a person's repositories the session works in.
    where = {"/home/user/books/.claude/worktrees/note": "books/…/note",      # Claude Code's own place for them
             "/home/user/books/.claude/worktrees/note/": "books/…/note",
             "/home/user/books/.claude/worktrees/note/api": "api",           # a folder of it: as every other folder
             "/home/user/worktrees/note": "note", "/home/user/books/worktrees/note": "note",  # a person's own
             "/.claude/worktrees/note": "note", "/home/user/.codex/worktrees/1a2b/books": "books"}  # another CLI's
    assert {path: paths.folder_name(path) for path in where} == where

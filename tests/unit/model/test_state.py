"""The pushed state's shape (`model/state`): the empty tree equals the committed fixture, key for key."""
import json                                                                  # the fixture, and what the socket sends
from pathlib import Path                                                     # the fixture's place

from ade.model import state                                                  # under test
from ade.model.view import Section, Shown, Tab, View, Widths, Wing           # a view to convert

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "state-empty.json"  # written by hand, not by the code


def test_empty_state_equals_fixture():
    """`empty_state()` is exactly `tests/fixtures/state-empty.json`."""
    assert state.empty_state() == json.loads(FIXTURE.read_text(encoding="utf-8"))  # every key and value


def test_empty_state_survives_json():
    """The tree is plain JSON: what a page parses is what the backend built."""
    tree = state.empty_state()                                               # the tree
    assert json.loads(json.dumps(tree)) == tree                              # nothing but JSON values in it


def test_top_level_keys_are_the_contract():
    """The sixteen keys every page module may read."""
    assert sorted(state.empty_state()) == ["driving", "events", "extensions", "keys", "need_you", "panels", "rows",
                                           "rows_problem", "search", "settings", "shell", "terminal", "version",
                                           "view", "waited", "window_keys"]             # sorted, written out


def test_view_state_writes_enums_by_value_and_sets_sorted():
    """A view becomes JSON with nothing left to decide: values, sorted lists, the fold's memory."""
    view = View(selected="00000001", tab=Tab.DIFF, file="src/a.py", wings=frozenset({Wing.MENU, Wing.BAR}),
                remembered=Shown(frozenset({Wing.MENU, Wing.BAR}), "b.py"), collapsed=frozenset({Section.FILES}),
                subagent="a1", branch_shown=False, widths=Widths(300, 400))  # every field away from its default
    assert state.view_state(view) == {
        "selected": "00000001", "tab": "diff", "file": "src/a.py", "wings": ["bar", "menu"],
        "remembered": {"wings": ["bar", "menu"], "file": "b.py", "centre": True}, "collapsed": ["files"], "subagent": "a1",
        "branch_shown": False, "widths": {"bar": 300, "file": 400, "shell": None}, "centre": True, "unfolded": [],
        "filter": None, "shell": False, "last": None, "agents": None,        # the filter's line closed (C); no drawer
        "only_folder": None, "only_working": False, "only_leading": False,                          # no folder chosen, not «Working»
        "hidden_sources": [], "cli_row": False}                              # no account left out
                                                                             # (SH); no row selected before (built as is)

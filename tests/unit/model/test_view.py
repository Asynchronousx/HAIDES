"""`model/view`: the shared view's other transitions and the layout kept across starts."""
import pytest                                                                # tables of cases

from ade.model import view                                                   # under test
from ade.model.view import Section, Shown, Tab, View, Widths, Wing           # the view's parts


def test_select_closes_the_file_and_returns_to_main_on_a_new_row():
    """A new row: the file closes and `main` is shown; the same row again: only `main`."""
    start = View(selected="a", file="src/a.py", subagent="ag1", tab=Tab.DIFF)  # a file and a subagent shown
    moved = view.select(start, "b")                                          # another row
    assert (moved.selected, moved.file, moved.subagent, moved.tab) == ("b", None, None, Tab.SESSION)  # b's own
    same = view.select(start, "a")                                           # the same row again
    assert (same.selected, same.file, same.subagent) == ("a", "src/a.py", None)  # the file stays
    assert view.select(start, None).selected is None                         # nothing selected


def test_tab_switches_or_is_set():
    """With no tab named, the other one; else the one named."""
    assert view.set_tab(View()).tab is Tab.DIFF and view.set_tab(View(tab=Tab.DIFF)).tab is Tab.SHELL
    assert view.set_tab(View(), Tab.SESSION).tab is Tab.SESSION              # named: kept as asked
    assert view.set_tab(View(), "diff").tab is Tab.DIFF                      # a command's string value


def test_files_wings_sections_branch_subagent():
    """Each transition changes its one field."""
    assert view.close_file(view.open_file(View(), "a.py")) == View()         # opened, closed
    assert view.set_wing(View(), Wing.BAR, True).wings == {Wing.BAR}         # shown
    assert view.set_wing(View(wings=frozenset(Wing)), "menu", False).wings == {Wing.BAR}  # hidden by value
    assert view.set_wing(View(), Wing.BAR, False) == View()                  # hiding a hidden wing changes nothing
    assert view.collapse_section(View(), Section.FILES, True).collapsed == {Section.FILES}  # collapsed
    assert view.collapse_section(View(collapsed=frozenset({Section.FILES})), "files", False).collapsed == set()
    assert view.toggle_branch(View()).branch_shown is False and view.toggle_branch(View(branch_shown=False)).branch_shown
    assert view.show_subagent(View(), "ag1").subagent == "ag1"               # a subagent
    assert view.show_subagent(View(subagent="ag1"), None).subagent is None   # `main`
    assert view.show_subagent(View(subagent="ag1"), "").subagent is None     # an empty name is `main`


def test_widths_kept_at_least_the_floor():
    """None leaves a width as it is; a smaller one is raised to `MIN_WIDTH` (160)."""
    assert view.set_widths(View(), 300).widths == Widths(300, None)          # the bar only: the file never dragged
    assert view.set_widths(View(), file=700).widths == Widths(None, 700)     # the file pane only: the bar never dragged
    assert view.set_widths(View(), 10, -5).widths == Widths(160, 160)        # both raised to the floor
    assert view.set_widths(View(), 160).widths == Widths(160, None)          # the floor itself


def test_bar_width_is_none_until_the_person_drags_it():
    """Never dragged, the bar's width is None and the page's rule applies (min(360, max(240, 32% of the window)));
    a number is a width the person chose, still raised to `MIN_WIDTH`; the model holds no default bar width."""
    assert Widths().bar is None and View().widths == Widths(None, None)      # the home state: never dragged
    assert not hasattr(view, "BAR_WIDTH")                                    # only the page knows the rule
    assert view.to_layout(View())["widths"] == {"bar": None, "file": None, "shell": None}  # kept as null, the shell's too
    assert view.from_layout(view.to_layout(View())).widths.bar is None      # and read back as None
    for kept in ({}, {"file": 400}, {"bar": None}, {"bar": "wide"}, {"bar": True}, {"bar": 3.5}, {"bar": [300]}):
        assert view.from_layout({"widths": kept}).widths.bar is None, kept   # missing or invalid: never dragged
    assert view.from_layout({"widths": {"bar": 100}}).widths.bar == view.MIN_WIDTH  # a number keeps the floor


def test_file_width_is_none_until_the_person_drags_it():
    """The file pane's width as the bar's: None until dragged, so that the page's rule,
    min(460, max(300, 40% of the window)), applies; a missing or invalid kept width is None; a number keeps
    the floor. Would catch: a fixed default width drawn where the page draws its rule."""
    assert Widths().file is None and not hasattr(view, "FILE_WIDTH")         # only the page knows the rule
    for kept in ({}, {"bar": 400}, {"file": None}, {"file": "wide"}, {"file": True}, {"file": [300]}):
        assert view.from_layout({"widths": kept}).widths.file is None, kept  # missing or invalid: never dragged
    assert view.from_layout({"widths": {"file": 100}}).widths.file == view.MIN_WIDTH  # a number keeps the floor
    assert view.set_widths(View(), file=600).widths == Widths(None, 600)    # dragged: the person's width


def test_layout_round_trip_keeps_what_was_left():
    """Everything the layout keeps comes back from its JSON; the subagent shown does not (a start shows `main`)."""
    left = View(selected="0000000a", tab=Tab.DIFF, file="src/a.py", wings=frozenset({Wing.MENU}),
                remembered=Shown(frozenset({Wing.BAR, Wing.MENU}), "b.py"), collapsed=frozenset({Section.SESSIONS}),
                subagent="ag1", branch_shown=False, widths=Widths(300, 400))  # every field away from its default
    data = view.to_layout(left)                                              # plain JSON
    assert data == {"selected": "0000000a", "tab": "diff", "file": "src/a.py", "wings": ["menu"],
                    "remembered": {"wings": ["bar", "menu"], "file": "b.py", "centre": True}, "collapsed": ["sessions"],
                    "branch_shown": False, "widths": {"bar": 300, "file": 400, "shell": None}, "centre": True,
                    "shell": False, "last": None, "agents": None}            # written out, the shell's included
    assert view.from_layout(data) == View(selected="0000000a", tab=Tab.DIFF, file="src/a.py",
                                          wings=frozenset({Wing.MENU}), remembered=left.remembered,
                                          collapsed=frozenset({Section.SESSIONS}), branch_shown=False,
                                          widths=Widths(300, 400), last="0000000a")  # all but the subagent; the
                                                                             # selection is the last one (an older file)
    assert view.from_layout(view.to_layout(View())) == View()                # the home state survives too


@pytest.mark.parametrize("data", [None, [], "x", 3, {}, {"tab": "terminal", "wings": "bar", "widths": [1, 2],
                                                           "branch_shown": "no", "selected": 7, "file": "",
                                                           "remembered": ["bar"], "collapsed": {"files": True}}])
def test_damaged_layout_gives_the_home_state(data):
    """No file, another shape, or every field of the wrong type: the home state, never an error."""
    # Catches: a start that fails on an old or damaged layout file instead of opening on the session alone.
    assert view.from_layout(data) == View()                                  # the default view


def test_damaged_fields_fall_back_one_by_one():
    """A field of another shape takes its default; the others are kept; unknown names in a list are dropped."""
    data = {"selected": "a", "wings": ["bar", "sidebar", 3], "widths": {"bar": 50, "file": "wide"},
            "remembered": {"wings": [], "file": None}, "collapsed": ["files", "logs"]}  # a mixed file
    assert view.from_layout(data) == View(selected="a", wings=frozenset({Wing.BAR}), widths=Widths(160, None),
                                          remembered=None, collapsed=frozenset({Section.FILES}), last="a")


def test_a_layout_kept_while_the_bar_had_a_section_for_the_pages_opens_without_it():
    """A section that is no longer there is left out of what was kept; everything beside it stands."""
    kept = view.to_layout(View(selected="a", collapsed=frozenset({Section.FILES})))  # as written today
    kept = {**kept, "collapsed": ["artifacts", "files"]}                     # as an earlier version wrote it
    # Catches: a start that fails, or one that loses the other folded section, on a layout that names `artifacts`.
    assert view.from_layout(kept).collapsed == frozenset({Section.FILES})
    assert view.from_layout(kept).selected == "a" and [one.value for one in Section] == ["sessions", "files"]

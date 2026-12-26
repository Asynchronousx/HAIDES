"""Each session keeps its own centre (its tab, its open file, its drawer) while another is selected: `select` keeps
the one left and recalls the picked one, `follow_row` and `pick_worktree` keep the map right, the layout carries it,
and the two starts' transitions (`alone`, `unmarked`) with «Resume where I left» (the first pick of the last row).
Every expected value is written out here.
"""
from dataclasses import replace                                             # a view with one field set

from ade.model import view                                                   # under test
from ade.model.centres import Kept                                           # one kept centre
from ade.model.view import Section, Shown, Tab, View, Widths, Wing           # the view's parts

A, B, C = "0000000a", "0000000b", "0000000c"                                 # three made-up rows
BAR, BOTH = frozenset({Wing.BAR}), frozenset({Wing.BAR, Wing.MENU})          # wings


def centre(v: View) -> tuple:
    """What the window's centre shows: the tab, the file, the drawer, the centre pane."""
    return v.tab, v.file, v.shell, v.centre                                  # the four


def left_on_a() -> View:
    """A selected on its Diff tab, a file open, the drawer shown, the bar shown."""
    return View(selected=A, tab=Tab.DIFF, file="src/a.py", shell=True, wings=BAR, last=A)  # all three away from default


def test_a_pick_keeps_the_centre_left_and_shows_the_picked_one():
    # Catches: the person's bug — the Shell tab or the drawer of A shown empty on B, or A's file gone when back on A.
    on_b = view.select(left_on_a(), B)                                       # B, never picked
    assert centre(on_b) == (Tab.SESSION, None, False, True)                  # B's default
    assert on_b.centres == ((A, Kept("diff", "src/a.py", True)),)            # A's, kept
    back = view.select(on_b, A)                                              # A again
    assert centre(back) == (Tab.DIFF, "src/a.py", True, True)                # all three back
    assert back.centres == () and back.wings == BAR and back.last == A       # out of the map; the frame stays
    assert view.select(back, A) == replace(back, subagent=None)              # the same row again: nothing of it


def test_the_shell_tab_and_the_file_alone():
    # Catches: a session's Shell tab lost by a pick, or the file alone kept (a pick always shows the session).
    alone = View(selected=A, tab=Tab.SHELL, file="a.py", centre=False)       # the Shell tab, the file alone
    back = view.select(view.select(alone, B), A)                             # B, then A
    assert centre(back) == (Tab.SHELL, "a.py", False, True)                  # the tab, the file; the centre shown


def test_nothing_selected_shows_the_default_and_keeps_the_left_one():
    # Catches: the drawer or the Shell tab drawn over the start card, or A's centre lost by a let go.
    none = view.select(left_on_a(), None)                                    # nothing selected
    assert (none.selected, none.last) == (None, A) and centre(none) == (Tab.SESSION, None, False, True)
    assert centre(view.select(none, A)) == (Tab.DIFF, "src/a.py", True, True)  # A's, back
    assert view.select(none, None) == none                                   # none again: nothing moves


def test_a_centre_left_as_default_removes_the_old_entry():
    # Catches (C3): A → B → A → the file closed → B → A reopening the file closed meanwhile.
    v = view.select(view.select(View(selected=A, file="a.py"), B), A)        # A's file back
    v = view.close_file(v)                                                   # closed on A
    v = view.select(view.select(v, B), A)                                    # B, then A
    assert (v.file, v.centres) == (None, ())                                 # no file; nothing kept


def test_a_pick_while_folded_keeps_the_file_the_fold_hid():
    # Catches (C4): A's file lost when picked away from while folded, or shown on B.
    v = view.fold(View(selected=A, file="a.py", wings=BAR))                  # A's file folded away with the bar
    on_b = view.select(v, B)                                                 # B
    assert (on_b.file, on_b.remembered) == (None, Shown(BAR, None))          # B never shows it
    back = view.select(on_b, A)                                              # A again, still folded
    assert (back.file, back.wings, back.remembered) == (None, frozenset(), Shown(BAR, "a.py"))  # put away
    assert (view.fold(back).file, view.fold(back).wings) == ("a.py", BAR)    # the unfold shows A's file
    shown = view.select(view.select(View(selected=A, file="a.py"), B), A)   # not folded
    assert shown.file == "a.py"                                              # shown at once


def test_follow_row_drops_a_centre_kept_under_the_new_key():
    # Catches: two centres for one conversation, the stale one reopened at a later pick.
    v = replace(left_on_a(), centres=((B, Kept("shell")), (C, Kept("diff"))))  # B and C kept
    moved = view.follow_row(v, B)                                            # A's conversation is now under B
    assert centre(moved) == (Tab.DIFF, "src/a.py", True, True)               # the selected centre stays
    assert (moved.selected, moved.centres) == (B, ((C, Kept("diff")),))      # B's old entry gone


def test_another_session_s_worktree_pick_drops_its_kept_file():
    # Catches: a file of A's old worktree reopened in the new one at A's next pick.
    v = view.select(left_on_a(), B)                                          # A kept with its file
    picked = view.pick_worktree(v, A, "/w/side")                             # A's Files show another worktree
    assert picked.centres == ((A, Kept("diff", None, True)),)                # the tab and the drawer stay


def test_the_layout_carries_the_centres_and_the_start_s_mark():
    # Catches: centres lost at a start, the selected session's own entry written twice, or a mark not read back.
    v = replace(view.select(left_on_a(), B), remembered=Shown(BAR, None, True, True))  # A kept; a start's memory
    data = view.to_layout(v)                                                 # plain JSON
    assert data["centres"] == [{"key": A, "tab": "diff", "file": "src/a.py", "drawer": True}]
    assert data["remembered"] == {"wings": ["bar"], "file": None, "centre": True, "start": True}
    assert view.from_layout(data) == replace(v, unfolded=(), picks=())       # the same view back
    damaged = {**data, "selected": A}                                        # the selected row's entry in the file
    assert view.from_layout(damaged).centres == ()                           # never the selected one's


def test_an_old_layout_reads_as_before_and_a_plain_view_writes_as_before():
    # Catches: a layout written before the centres (or by a view with none) changing shape or failing.
    old = {"selected": A, "tab": "diff", "remembered": {"wings": ["bar"], "file": "b.py"}}  # no centres, no start
    read = view.from_layout(old)                                             # an older file
    assert (read.centres, read.remembered) == ((), Shown(BAR, "b.py", True, False))
    assert "centres" not in view.to_layout(read)                             # nothing kept: not written
    assert "start" not in view.to_layout(read)["remembered"]                 # not marked: not written


def test_a_file_opened_under_a_pick_is_not_written():
    # Catches (C6): a file of a picked worktree read in the session's own folder after a start.
    v = View(selected=A, file="a.py", remembered=Shown(BAR, "b.py"), picks=((A, "/w/side"),))  # under a pick
    data = view.to_layout(v)                                                 # plain JSON
    assert (data["file"], data["remembered"]["file"]) == (None, None)        # neither file
    assert view.to_layout(replace(v, picks=()))["file"] == "a.py"            # no pick: written


def test_alone_keeps_the_frame_and_puts_the_wings_in_a_marked_memory():
    # Catches (D6): the widths, the sections and the branch's toggle thrown away by «the session alone».
    left = View(wings=BOTH, widths=Widths(300, 400), collapsed=frozenset({Section.FILES}), branch_shown=False,
                last=A, centres=((A, Kept("diff")),), tab=Tab.DIFF, shell=True)  # nothing selected, a frame
    alone = view.alone(left)                                                 # the start «the session alone»
    assert alone == replace(left, wings=frozenset(), tab=Tab.SESSION, shell=False,  # nothing shown
                            remembered=Shown(BOTH, None, True, True))        # the wings, marked
    plain = View(last=A, remembered=Shown(BAR, None))                        # no wing shown: the person's memory
    assert view.alone(plain) == plain                                        # as it was
    marked = View(last=A, remembered=Shown(BAR, None, True, True))           # a mark of an earlier start
    assert view.alone(marked) == marked and view.unmarked(marked).remembered == Shown(BAR, None)  # kept; cleared


def test_the_first_pick_of_the_last_row_brings_the_wings_back():
    # Catches (D7): «Resume where I left» opening the session alone, or a wing shown since then hidden by it.
    started = view.alone(view.select(left_on_a(), None))                     # the start, over A left
    assert (started.wings, started.remembered) == (frozenset(), Shown(BAR, None, True, True))
    resumed = view.select(started, A)                                        # «Resume where I left»
    assert (resumed.wings, resumed.remembered) == (BAR, None)                # the bar back, the memory spent
    assert centre(resumed) == (Tab.DIFF, "src/a.py", True, True)             # A's centre back
    menu = view.set_wing(started, Wing.MENU, True)                           # the menu shown by hand meanwhile
    assert view.select(menu, A).wings == BOTH                                # the union


def test_a_first_pick_of_another_row_leaves_the_wings_hidden():
    # Catches (D7): the start's wings brought back by any pick, or the mark kept so that a later pick brings them.
    started = view.alone(view.select(left_on_a(), None))                     # the start, over A left
    on_b = view.select(started, B)                                           # another row first
    assert (on_b.wings, on_b.remembered) == (frozenset(), Shown(BAR, None))  # hidden; an ordinary memory
    back = view.select(on_b, A)                                              # A then: still folded
    assert (back.wings, back.file, back.remembered) == (frozenset(), None, Shown(BAR, "src/a.py"))  # put away
    assert (view.fold(back).wings, view.fold(back).file) == (BAR, "src/a.py")  # the fold brings both
    new = view.select(started, C)                                            # a new session first
    assert (new.wings, centre(new)) == (frozenset(), (Tab.SESSION, None, False, True))  # hidden; its default


def test_what_is_kept_of_a_row_goes_along_to_the_one_that_takes_its_place():
    # Catches: a session that went to another account while its person looked at another row, back without its open file.
    v = view.select(left_on_a(), B)
    kept = [(key, what) for key, what in v.centres]
    assert [key for key, _ in kept] == [A]
    after = view.follow_kept(v, A, "work/c")
    assert after.centres == (("work/c", kept[0][1]),) and after.selected == B
    assert centre(view.select(after, "work/c")) == centre(left_on_a())       # as it was left

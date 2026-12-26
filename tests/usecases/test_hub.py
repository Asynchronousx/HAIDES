"""The hub (`usecases/view`) and the three functions of `model/state` it pushes with: rows as the page draws them,
who is driving, the settings. Expected values are written out here, never produced by the code under test.
"""
import dataclasses                                                           # enrichment, as `Sessions` adds it

from ade.model import palette, state                                         # the state's functions; a built-in palette
from ade.model.changes import Counts                                         # a row's `+n,-n`
from ade.model.claude.entry import row_from_entry                            # an entry → a row
from ade.model.driving import Driving, Outside                               # who is driving
from ade.model.settings import DEFAULTS, Settings                            # the settings
from ade.model.view import Tab, Wing, select, set_tab                        # transitions
from ade.usecases.view import ViewHub                                        # under test
from tests.fakes.clock import FakeClock                                      # a clock that stands still
from tests.fakes.log import FakeLog                                          # the log in memory
from tests.fakes.settings_store import FakeSettingsStore                     # the layout in memory
from tests.usecases.rig import entry, interactive                            # made-up entries


def test_row_state_draws_every_decision_of_a_background_row():
    """A live background row: its raw values beside the parsed ones, its group, words, actions and folder name;
    it may be attached by passing over it (it has a pid)."""
    raw = entry("0000000a", state="blocked", status="waiting", waitingFor="permission prompt")  # needs approval
    row = dataclasses.replace(row_from_entry(raw), counts=Counts(3, 1), caller="a script",  # enriched
                              behind="runs Claude Code 2.1.346; 2.1.347 is installed")  # an older program
    drawn = state.row_state(row, 2)                                          # the second row, no shown form given
    assert drawn == {"key": "0000000a", "number": 2, "kind": "background", "id": "0000000a",
                     "session_id": "00000000-0000-4000-8000-00000000000a", "name": "made-up text 0000000a",
                     "cwd": "/home/user/project-1", "cwd_shown": "/home/user/project-1",  # as written
                     "folder": "project-1", "started_at": 1794508000010, "pid": 4242,
                     "state": "blocked", "status": "waiting", "waiting_for": "permission prompt", "raw": raw,
                     "group": "needs_you", "words": "needs approval", "orange": True, "waited": "",  # no wait given
                     "tone": "orange", "hint": "needs you: a permission prompt is waiting", "attachable": True,
                     "counts": {"added": 3, "removed": 1}, "counts_seen": False,
                     "actions": ["select", "logs", "stop", "restart", "delete", "hide", "rename"],  # every action
                     "caller": "a script", "layer": None, "recorded": False,  # listed
                     "listed_name": "made-up text 0000000a",                 # Claude Code's name, beside
                     "behind": "runs Claude Code 2.1.346; 2.1.347 is installed"}  # as given, drawn as is
    assert state.row_state(row, 2, "~/project-1")["cwd_shown"] == "~/project-1"  # the form `usecases/sessions` gives


def test_row_state_without_a_process_is_not_attachable_and_cannot_be_stopped():
    """No pid: passing over it must never attach (attaching restarts it), and `stop` does not apply."""
    drawn = state.row_state(row_from_entry(entry("0000000b", pid=None, state="stopped")), 1)  # stopped, no process
    assert (drawn["attachable"], drawn["words"], drawn["orange"]) == (False, "stopped", False)
    assert drawn["actions"] == ["select", "logs", "restart", "delete", "hide", "rename"]  # no stop: no pid
    assert drawn["pid"] is None and "pid" not in drawn["raw"]                # as written: absent


def test_row_state_of_an_interactive_row_and_of_a_first_prompt_wait():
    """An interactive row is read-only and never attachable; a blocked row whose transcript holds no prompt is
    calm («waiting for your first prompt», not orange)."""
    inter = state.row_state(row_from_entry(interactive()), 3)                # open in another terminal
    assert (inter["key"], inter["attachable"], inter["actions"], inter["words"], inter["group"]) == (
        "sid:00000000-0000-4000-8000-0000000000b1", False, ["select", "hide", "rename"], "open in another terminal",
        "interactive")                                                       # hidden and renamed too
    first = dataclasses.replace(row_from_entry(entry("0000000c", state="blocked", status="waiting")), has_prompt=False)
    drawn = state.row_state(first, 1)                                        # no prompt yet
    assert (drawn["words"], drawn["orange"], drawn["group"]) == ("waiting for your first prompt", False, "done")


def test_driving_state_is_what_came_from_outside_last():
    """The command, who sent it and when, for the notice; None before the first."""
    told = Driving(outside=Outside("select", "a script", 7.0))
    assert state.driving_state(told) == {"outside": {"command": "select", "caller": "a script", "at": 7.0}}
    assert state.driving_state(Driving()) == {"outside": None}


def test_settings_state_with_and_without_a_palette():
    """Without a palette the page keeps its own defaults; with one, every variable, the widget's theme and kind."""
    bare = state.settings_state(DEFAULTS, None)                              # nothing derived
    assert (bare["vars"], bare["ansi"], bare["kind"], bare["failed_roles"]) == ({}, None, None, [])
    assert bare["values"]["corners"] == "square" and bare["values"]["cap"] is None  # the settings as JSON
    dark = palette.apply_limits(palette.from_file(palette.BUILTIN["dark"]))  # a built-in palette
    drawn = state.settings_state(Settings(corners="round", size=15), dark)   # rounded corners, a larger font
    assert drawn["kind"] == "dark" and drawn["vars"]["--radius"] == "6px" and drawn["vars"]["--size"] == "15px"
    assert drawn["vars"]["--font"] == '"Hack Nerd Font Mono", monospace'     # the default family, then monospace
    assert set(drawn["ansi"]) >= {"background", "foreground", "cursor", "black", "brightWhite"}  # xterm's names
    assert drawn["failed_roles"] == list(dark.failed)                        # as the limits named them


def hub():
    """A hub over a fake store, log and clock, and the trees it pushed to one page."""
    store, log, clock = FakeSettingsStore(), FakeLog(), FakeClock()          # in memory
    h, pushed = ViewHub(clock, store, log), []                               # under test; what a page received
    h.subscribe(pushed.append)                                               # one open page
    return h, pushed, store, log                                             # all a test reads


def test_restore_takes_the_layout_left_or_the_home_view():
    """`as_left` reads the stored layout; `session_alone` the home view."""
    h, pushed, store, _log = hub()                                           # a fresh hub
    store.layout = {"selected": "0000000a", "tab": "diff", "wings": ["bar", "menu"], "file": "a.py"}  # left so
    h.restore(start="as_left")                                               # a start that opens as it was left
    assert (h.view.selected, h.view.tab, h.view.wings, h.view.file) == ("0000000a", Tab.DIFF,
                                                                        frozenset({Wing.BAR, Wing.MENU}), "a.py")
    assert pushed[-1]["view"]["selected"] == "0000000a"
    h.restore(start="session_alone")                                         # the session alone
    assert h.view.selected is None and pushed[-1]["view"]["wings"] == []     # the home view


def test_restore_reads_a_missing_or_invalid_bar_width_as_never_dragged():
    """A kept view whose bar width is missing or not a number is restored with None (the page's rule), and pushed
    as null; a kept number is the person's width."""
    h, pushed, store, _log = hub()                                           # a fresh hub
    for widths in (None, {"file": 600}, {"bar": "wide", "file": 600}):       # missing, or invalid
        store.layout = {"selected": "0000000a"} if widths is None else {"selected": "0000000a", "widths": widths}
        h.restore(start="as_left")                                           # a start as left
        assert h.view.widths.bar is None and pushed[-1]["view"]["widths"]["bar"] is None, widths
    store.layout = {"widths": {"bar": 300, "file": 600}}                     # a width the person chose
    h.restore(start="as_left")                                               # a start as left
    assert pushed[-1]["view"]["widths"] == {"bar": 300, "file": 600, "shell": None}  # kept as chosen, the shell's too


def test_apply_keeps_the_layout_and_pushes_only_what_changed():
    """A transition is saved and pushed once; applying a transition that changes nothing pushes nothing."""
    h, pushed, store, _log = hub()                                           # one page got the empty tree
    h.apply(lambda v: select(v, "0000000a"))                                 # a selection
    assert len(pushed) == 2 and pushed[-1]["view"]["selected"] == "0000000a"  # one push
    assert store.layout["selected"] == "0000000a"                            # kept for the next start
    h.apply(lambda v: set_tab(v, Tab.SESSION))                               # already the Session tab
    assert len(pushed) == 2                                                  # nothing new drawn: no push


def test_apply_with_a_layout_that_cannot_be_saved_still_changes_the_view():
    """A refused save is logged, never hidden, and the window still follows the person."""
    h, pushed, store, log = hub()                                            # a fresh hub

    def refuse(_data):
        """The disk is full."""
        raise OSError(28, "No space left on device")                         # ENOSPC
    store.save_layout = refuse                                               # every save fails
    h.apply(lambda v: select(v, "0000000b"))                                 # still applied
    assert pushed[-1]["view"]["selected"] == "0000000b"                      # drawn
    assert log.events[-1][0] == "layout.unsaved" and "No space left" in log.events[-1][1]["error"]


def test_put_replaces_one_part_and_refuses_the_hubs_own():
    """A dotted part reaches into `panels`; `view` and `driving` are put only by the hub itself."""
    h, pushed, _store, _log = hub()                                          # a fresh hub
    h.put("panels.folders", [{"path": "/home/user/project-1", "shown": "~/project-1"}])  # one panel
    assert pushed[-1]["panels"]["folders"] == [{"path": "/home/user/project-1", "shown": "~/project-1"}]
    assert pushed[-1]["panels"]["artifacts"] == [] and pushed[0]["panels"]["folders"] == []  # the old tree untouched
    for part in ("view", "driving", "panels", "nope"):                       # not parts a use case puts
        try:
            h.put(part, None)                                                # a mistake of the build
        except ValueError as error:                                          # refused
            assert part in str(error)                                        # named
        else:
            raise AssertionError(f"{part} was put")                          # never accepted


def test_touch_clears_the_outside_notice():
    """A press ends the notice (pushed); wherever it was made, the quiet period begins at it."""
    h, pushed, _store, _log = hub()                                          # a fresh hub
    h.drive(lambda d: dataclasses.replace(d, outside=Outside("tab", "a script", 1.0)))  # a notice is shown
    assert pushed[-1]["driving"]["outside"] == {"command": "tab", "caller": "a script", "at": 1.0}
    h.touch(in_terminal=False)                                               # a press in the bar
    assert pushed[-1]["driving"]["outside"] is None
    assert h.driving.last_input == 1000.0                                    # the fake clock's monotonic instant
    count = len(pushed)                                                      # pushes so far
    h.touch(in_terminal=True)                                                # a key in the terminal
    assert len(pushed) == count                                              # nothing drawn changed: no push

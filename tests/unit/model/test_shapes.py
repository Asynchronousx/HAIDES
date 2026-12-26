"""The data shapes and constants written in full: the starting values, the defaults, the listing's entry."""
from ade.model import command, keymap, settings                              # under test
from ade.model.driving import Driving                                        # a fresh start
from ade.model.view import View                                              # the home state


def test_starting_values_of_the_plan():
    """Every starting value is a named constant with that value."""
    assert (settings.POLL_VISIBLE_S, settings.POLL_HIDDEN_S, settings.COUNTS_TICK_S) == (2.0, 10.0, 10.0)
    assert (settings.WATCH_DEBOUNCE_MS, settings.REST_BEFORE_ATTACH_MS, settings.RESIZE_DELAY_MS) == (200, 400, 120)
    assert (settings.DIFF_MAX_LINES, settings.DIFF_MAX_BYTES) == (2000, 524288)  # 2,000 lines or 512 KB per diff
    assert (settings.DIFF_TAB_MAX_BYTES, settings.FILE_MAX_BYTES, settings.DIR_MAX_ENTRIES) == (2097152, 1048576, 500)
    assert settings.HIDDEN_FOLDERS == (".git", "node_modules", ".venv", "__pycache__", ".claude/worktrees")
    assert (settings.FONT_SIZE_MIN, settings.FONT_SIZE_MAX, settings.RADIUS_PX) == (9, 24, 6)
    assert (settings.FILE_TAKES_CENTRE_PX, settings.BAR_HIDDEN_PX, settings.CODE_LIFETIME_S) == (1100, 700, 10.0)
    assert settings.QUIET_SECONDS == 5.0                                     # the quiet period


def test_defaults_and_person_only():
    """Corners are round by default; ten settings are a person's alone."""
    assert settings.DEFAULTS.corners == "square" and settings.CORNERS == ("square", "round")
    assert settings.DEFAULTS.cap is None                                     # no cap, as in Claude Code
    assert settings.PERSON_ONLY == frozenset({"cap", "quiet_seconds", "notify", "quick_commands", "updates", "sound",
                                              "start", "sessions", "cli_icon", "by_cli", "control"})
    assert settings.DEFAULTS.control == "off" and settings.CONTROL == ("off", "on", "any")  # nobody may, until the person says so


def test_launch_settings_are_in_place_with_an_ansi_theme():
    """The inline launch settings, one per palette kind."""
    assert settings.LAUNCH_SETTINGS["dark"] == {"worktree": {"bgIsolation": "none"}, "theme": "dark-ansi"}
    assert settings.LAUNCH_SETTINGS["light"] == {"worktree": {"bgIsolation": "none"}, "theme": "light-ansi"}


def test_a_session_that_is_to_have_a_worktree_is_told_so_and_no_other_is():
    # Catches: a value changed for the next session as well: they share one table.
    assert settings.launch_settings("light", True) == {"worktree": {"bgIsolation": "worktree"}, "theme": "light-ansi"}
    assert settings.launch_settings("light", False) == settings.LAUNCH_SETTINGS["light"]
    assert settings.LAUNCH_SETTINGS["light"]["worktree"] == {"bgIsolation": "none"}


def test_a_fresh_start_is_the_session_alone():
    """No wing, no file, nothing selected; nothing from outside."""
    assert View().wings == frozenset() and View().file is None and View().selected is None
    assert Driving().outside is None


def test_spec_info_and_answers():
    """A spec lists as plain JSON; an answer is `{ok, result}` or `{ok, error}`."""
    spec = command.Spec("tab", command.Kind.OPEN, (command.Arg("tab", "choice", False, ("session", "diff"), "which"),),
                        "show a tab", changes_view=True)                     # a made-up entry
    assert command.spec_info(spec) == {"name": "tab", "kind": "open", "help": "show a tab", "args": [
        {"name": "tab", "type": "choice", "required": False, "choices": ["session", "diff"], "help": "which"}]}
    assert command.ok(3) == {"ok": True, "result": 3} and command.refused("no") == {"ok": False, "error": "no"}


def test_default_keys_hold_the_reserved_chord():
    """`ctrl+q` is the one chord kept from the session, bound to the command that unfolds."""
    assert keymap.DEFAULT_KEYS["ctrl+q"] == "unfold" == keymap.RESERVED_COMMAND
    assert [k for k, v in keymap.DEFAULT_KEYS.items() if v == "unfold"] == ["ctrl+q"]  # exactly one
    assert {v for v in keymap.DEFAULT_KEYS.values() if v.startswith("page:")} <= keymap.LOCAL_ACTIONS

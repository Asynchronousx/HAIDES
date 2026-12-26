"""`SettingsService.load`: the kept settings, palette and key map, each checked, pushed as `settings` and
`keys`; a missing file gives the defaults, a damaged one or a refused value gives the defaults and says so.
Expected values are written out here, never produced by the code under test.
"""
from ade.model.path_form import LINUX, MACOS, WINDOWS                        # the systems' names
from tests.fakes.settings_store import FakeSettingsStore                     # files in memory
from tests.usecases.settings_rig import MADE_UP, DamagedStore, Settled  # the service over the fakes

DEFAULT_VALUES = {"palette": "haides", "font": "Hack Nerd Font Mono", "size": 13, "corners": "square",
                  "cap": None, "quiet_seconds": 5.0, "start": "start_screen",
                  "poll_visible_s": 2.0, "poll_hidden_s": 10.0, "quick_commands": "asked", "updates": "on", "sound": "on",
                  "markdown": "formatted", "svg": "formatted", "csv": "formatted", "json": "text", "html": "text",
                  "notebook": "formatted", "sessions": "logo", "cli_icon": "several", "by_cli": "off",
                  "control": "off", "style": "retro", "notify": "all", "edge_peek": "on",
                  "last_model": None, "last_effort": None, "zoom": 100}       # Settings()
DEFAULT_KEYS = {"up": "page:up", "down": "page:down", "alt+up": "page:move-up", "alt+down": "page:move-down",
                "left": "page:group-fold", "right": "page:group-unfold",
                "enter": "page:type", "esc": "page:back", "tab": "tab", "o": "page:open",
                "e": "centre", "f": "fold", "n": "page:new", "+": "page:new", "s": "stop", "r": "restart", "d": "hide", "p": "pin",
                ",": "page:settings", "?": "page:help", "ctrl+q": "unfold", "ctrl++": "zoom-in", "ctrl+=": "zoom-in",
                "ctrl+-": "zoom-out", "ctrl+0": "zoom-reset", "w": "page:waiting",
                 "m": "page:edit", "h": "page:history", "/": "page:filter", "a": "page:cli-row", "c": "page:clis", "ctrl+`": "shell",
                 "ctrl+shift+s": "shell", "ctrl+tab": "page:switch",         # model/keymap
                 "ctrl+shift+v": "page:view"}                                 # .DEFAULT_KEYS, written out


def test_a_kept_setting_that_left_is_dropped_and_the_file_read_whole():
    """`colours`, of the coloured labels, in a file an earlier version wrote: the rest is as kept, nothing is said."""
    # Catches: a person's whole settings set aside for one key that this version has no more, or the key kept for ever.
    s = Settled()                                                            # fresh fakes
    s.store.settings = {"colours": "coloured", "corners": "round", "zoom": 90}  # as that version kept it
    s.service.load()                                                         # at start
    assert s.settings["values"] == {**DEFAULT_VALUES, "corners": "round", "zoom": 90} and s.said() == []
    s.service.set_corners("square")                                          # the next change writes the file anew
    assert "colours" not in s.store.settings and s.store.settings["zoom"] == 90


def test_nothing_stored_gives_the_defaults_and_says_nothing():
    """A first start: the default settings, the built-in `haides` palette derived, the default key map; no problem."""
    # Catches: a first start reported as a damaged file, or a page left without variables until a change.
    s = Settled()                                                            # nothing stored
    s.service.load()                                                         # at start
    assert s.settings["values"] == DEFAULT_VALUES and s.keys == DEFAULT_KEYS  # pushed
    assert (s.settings["kind"], s.settings["vars"]["--ground"], s.settings["vars"]["--radius"]) == ("dark", "#20282a", "0px")
    assert s.settings["vars"]["--red"] == "#f7737f" and s.settings["failed_roles"] == []  # the red, limits passed
    assert s.settings["ansi"]["background"] == "#20282a" and s.said() == []  # the widget's theme; nothing said


def test_kept_settings_and_a_kept_key_map_are_pushed_as_stored():
    """What was saved comes back: the palette, the size, the corners, the font; a key map of the person's own."""
    s = Settled()                                                            # the store
    s.store.settings = {"palette": "dark", "size": 15, "corners": "round", "font": "Made-up Mono"}
    s.store.keys = {"ctrl+q": "unfold", "j": "page:down", "k": "page:up", "x": "stop"}  # names of the table
    s.service.load()                                                         # at start
    vars_ = s.settings["vars"]                                               # the page's variables
    assert (vars_["--ground"], vars_["--size"], vars_["--radius"]) == ("#272822", "15px", "6px")
    assert vars_["--font"] == '"Made-up Mono", monospace' and s.service.get().size == 15
    assert s.keys == {"ctrl+q": "unfold", "j": "page:down", "k": "page:up", "x": "stop"} and s.said() == []


class CountingStore(FakeSettingsStore):
    """The in-memory store, counting its writes of the settings."""

    def __init__(self, settings: dict):
        """`settings` as the person's file holds them; no write yet."""
        super().__init__()                                                   # a first start
        self.settings, self.saves = dict(settings), 0                        # the file; its writes

    def save_settings(self, data) -> None:
        """Kept, and counted."""
        self.saves += 1                                                      # one more write
        super().save_settings(data)                                          # as the fake keeps it


def test_a_saved_round_stays_round_and_its_file_is_not_rewritten():
    """Corners are square at a first start; a person who saved `round` keeps round corners, and the file stays."""
    # Catches: the new default overriding a person's saved choice, or a load that rewrites the file to the default.
    store = CountingStore({"palette": "dark", "corners": "round"})           # chosen before the default changed
    s = Settled(store)                                                       # the service over it
    s.service.load()                                                         # at start
    assert (s.settings["values"]["corners"], s.settings["vars"]["--radius"]) == ("round", "6px")  # drawn round
    assert store.settings == {"palette": "dark", "corners": "round"} and store.saves == 0  # the file as it was
    assert s.said() == []                                                    # nothing said


def test_a_settings_file_without_corners_gets_square_and_is_not_rewritten():
    """A file that never set `corners` (left at the default before): square now, the file left without the key."""
    # Catches: a missing key read as round, or a load that writes the default into the person's file.
    store = CountingStore({"palette": "dark", "size": 15})                   # no `corners` in it
    s = Settled(store)                                                       # the service over it
    s.service.load()                                                         # at start
    assert (s.settings["values"]["corners"], s.settings["vars"]["--radius"]) == ("square", "0px")  # drawn square
    assert store.settings == {"palette": "dark", "size": 15} and store.saves == 0  # the file as it was
    assert s.said() == []                                                    # nothing said


def test_a_kept_imported_palette_is_applied():
    """`palette` names a file of `themes/`: read, derived, applied."""
    s = Settled()                                                            # the store
    s.store.themes["made-up night"] = dict(MADE_UP)                          # imported once
    s.store.settings = {"palette": "made-up night"}                          # chosen
    s.service.load()                                                         # at start
    assert (s.settings["vars"]["--ground"], s.settings["vars"]["--cursor"]) == ("#101418", "#f0c060")
    assert s.service.palette().name == "made-up night" and s.said() == []    # the launches' kind follows it


def test_a_damaged_settings_file_gives_the_defaults_and_says_so():
    """The store cannot read `settings.json`: the defaults apply, and the problem is said with the store's words."""
    # Catches: a crash at start, or a silent fallback to the defaults.
    s = Settled(DamagedStore(settings=True))                                 # not JSON
    s.service.load()                                                         # does not raise
    assert s.settings["values"] == DEFAULT_VALUES and s.keys == DEFAULT_KEYS  # the defaults, pushed
    assert s.said() == [("settings.problem", {"setting": "settings", "error": (
        "settings.json cannot be read, the default settings apply: /made-up/config/ade/settings.json: not JSON: "
        "Expecting value: line 1 column 1 (char 0)")})]                      # said, with the raw text


def test_a_refused_value_takes_its_default_alone_and_is_named():
    """A size out of its range: that setting takes its default, the others stay the person's, and the value is named."""
    # Catches: a refused value kept, or everything a person chose lost for one value.
    s = Settled()                                                            # the store
    s.store.settings = {"palette": "dark", "size": 99}                    # one value out of range
    s.service.load()                                                         # does not raise
    assert s.settings["values"] == {**DEFAULT_VALUES, "palette": "dark"}     # the size alone is the default
    assert s.said() == [("settings.problem", {"setting": "settings", "error": (
        "settings.json: 1 setting was left out, every other one is as you set it: size: must be from 9 to 24, not 99")})]


def test_the_settings_of_another_version_are_left_out_in_one_message_and_the_rest_stays():
    # Catches: a message a line; the settings of a person lost to a newer build's file.
    s = Settled()                                                            # the store
    s.store.settings = {"size": 16, **{f"made_up_{n}": n for n in range(7)}}  # seven names nobody knows here
    s.service.load()                                                         # does not raise
    assert s.settings["values"]["size"] == 16                                # the person's
    (_kind, fields), = s.said()                                              # one
    assert "7 settings were left out" in fields["error"] and fields["error"].endswith("made_up_4: unknown setting; and 2 more")


def test_an_unknown_setting_gives_the_defaults_and_names_it():
    """A key this version does not know is refused, never silently dropped."""
    s = Settled()                                                            # the store
    s.store.settings = {"colour": "blue"}                                    # unknown
    s.service.load()                                                         # does not raise
    assert s.settings["values"] == DEFAULT_VALUES and s.said()[0][1]["error"].endswith("colour: unknown setting")


def test_a_kept_palette_that_is_gone_gives_the_default_palette_and_says_so():
    """`palette` names a file that no longer exists: the default palette applies, the other settings stay."""
    s = Settled()                                                            # the store
    s.store.settings = {"palette": "gone", "size": 16}                       # the file was removed by hand
    s.service.load()                                                         # does not raise
    assert (s.settings["values"]["palette"], s.settings["values"]["size"]) == ("haides", 16)  # the size stays
    assert s.settings["vars"]["--ground"] == "#20282a"                       # the default palette
    assert s.said() == [("settings.problem", {"setting": "palette", "error": (
        "the palette «gone» cannot be used, the default palette applies: themes/gone.json: no such palette")})]


def test_a_kept_palette_missing_a_colour_gives_the_default_palette_and_names_the_colour():
    """An imported file that lost a colour: refused by the colour's name, the default applies."""
    s = Settled()                                                            # the store
    s.store.themes["broken"] = {k: v for k, v in MADE_UP.items() if k != "bright_cyan"}  # one of the 16 gone
    s.store.settings = {"palette": "broken"}                                 # chosen
    s.service.load()                                                         # does not raise
    assert s.settings["values"]["palette"] == "haides" and s.said()[0][1]["error"].endswith("bright_cyan: missing")


def test_a_key_that_names_an_unknown_command_is_left_out_alone_and_named():
    """A value that is neither a command of the table nor a page action is left out, by its chord; the rest stays."""
    # Catches: a key map that would send a name the table does not have, or every key of the person lost for one line.
    s = Settled()                                                            # the store
    s.store.keys = {"ctrl+q": "unfold", "x": "explode"}                      # `explode` is no command
    s.service.load()                                                         # does not raise
    assert s.keys == {"ctrl+q": "unfold"}                                    # the person's own, nothing added
    assert s.said() == [("settings.problem", {"setting": "keys", "error": (
        "keys.json: 1 key was left out, every other one is as you set it: chord 'x': 'explode' is neither a command "
        "nor a page action")})]


def test_a_key_map_without_the_reserved_chord_gives_the_default_map():
    """The reserved chord is required: a map without it would leave the person no way back to the list."""
    s = Settled()                                                            # the store
    s.store.keys = {"j": "page:down"}                                        # no `unfold`
    s.service.load()                                                         # does not raise
    assert s.keys == DEFAULT_KEYS and "exactly one chord must be bound to 'unfold'" in s.said()[0][1]["error"]


def test_a_damaged_key_map_gives_the_default_map_and_says_so():
    """The store cannot read `keys.json`: the default map, said with the store's words; the settings stay."""
    s = Settled(DamagedStore(keys=True))                                     # not an object
    s.store.settings = {"size": 14}                                          # read fine
    s.service.load()                                                         # does not raise
    assert s.keys == DEFAULT_KEYS and s.settings["values"]["size"] == 14     # only the map fell back
    assert s.said() == [("settings.problem", {"setting": "keys", "error": (
        "keys.json cannot be read, the default key map applies: /made-up/config/ade/keys.json: not a JSON object")})]


def test_a_key_map_kept_from_before_the_switch_is_used_as_kept_without_its_chord():
    """A map stored before `page:switch` had a chord: pushed as stored, no default added, and the chords kept from
    the session are its own."""
    # Catches: a kept map refused or merged with the defaults for lacking the switch's chord.
    s = Settled()                                                            # files in memory
    kept = {c: v for c, v in DEFAULT_KEYS.items() if v != "page:switch"}     # the map of before
    s.store.keys = dict(kept)                                                # as stored
    s.service.load()                                                         # at start
    assert s.keys == kept and s.said() == []                                 # as kept, nothing said
    assert s.hub.state()["window_keys"] == ["ctrl++", "ctrl+-", "ctrl+0", "ctrl+=", "ctrl+`", "ctrl+q", "ctrl+shift+s"]


def test_a_first_start_and_a_kept_map_are_the_systems_own():
    # Catches: the map of today's system pushed on another; a chord another system keeps for itself bound without a
    # word; or a map kept today refused today.
    for host, chord in ((LINUX, "ctrl+="), (WINDOWS, "ctrl+="), (MACOS, "meta+=")):  # each system's zoom
        s = Settled()                                                        # nothing stored
        s.hub.use_host(host)                                                 # as the launcher will tell it
        s.service.load()                                                     # a first start
        assert s.keys[chord] == "zoom-in" and chord in s.hub.state()["window_keys"] and s.said() == [], host
    for host, kept in ((LINUX, True), (WINDOWS, False)):                     # one map with `alt+tab` in it
        s = Settled()                                                        # another start
        s.hub.use_host(host)                                                 # told
        s.store.keys = {"ctrl+q": "unfold", "alt+tab": "page:switch"}        # as a person wrote it
        s.service.load()                                                     # read
        assert s.keys == (s.store.keys if kept else {"ctrl+q": "unfold"}), host  # taken, or without that line
        assert ["'alt+tab'" in fields["error"] for _kind, fields in s.said()] == ([] if kept else [True]), host  # named

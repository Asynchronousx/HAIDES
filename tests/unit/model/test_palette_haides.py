"""The built-in palette `haides` («Ink and teal flame», made for the app, from no named theme), first of the built-in
palettes and the first start's; the role `accent` (the brand's flame: the mark's lit square).

Every expected value is written out here, as the palette's own rules give it, never produced by the code under test.
"""
from ade.model import palette                                                # under test
from ade.model.palette import BUILTIN, ROLES, TEXT_ROLES                     # the palettes, the roles
from ade.model.settings import DEFAULTS, Settings, validate                  # the first start's settings
from tests.unit.model.test_palette import FILE, cie76                        # made-up primaries; CIE76 worked out apart

HAIDES_FILE = {                                                              # the file, as bundled
    "name": "haides", "kind": "dark", "ground": "#20282a", "text": "#d3dddd", "cursor": "#10b8b8",
    "black": "#20282a", "red": "#c95462", "green": "#6fa957", "yellow": "#c8a64b",
    "blue": "#5f8ad0", "magenta": "#957bd0", "cyan": "#10b8b8", "white": "#b9c4c4",
    "bright_black": "#5d6a6b", "bright_red": "#f2606f", "bright_green": "#8cc265", "bright_yellow": "#e6c560",
    "bright_blue": "#7ea6f0", "bright_magenta": "#b49af2", "bright_cyan": "#4fd8d8", "bright_white": "#eef4f4",
    "roles": {"orange": "#ff8f3f", "accent": "#10b8b8", "dim": "#97a2a2", "red": "#f7737f"},  # stated
}
HAIDES_ROLES = {                                                             # its twenty roles once derived
    "ground": "#20282a", "raised": "#2b3335", "line": "#444c4e", "text": "#d3dddd", "dim": "#97a2a2",
    "cursor": "#10b8b8", "purple": "#b49af2", "blue": "#7ea6f0", "green": "#8cc265", "red": "#f7737f",
    "yellow": "#e6c560", "orange": "#ff8f3f", "accent": "#10b8b8",          # dim, red, orange, accent stated
    "syntax_keyword": "#b49af2", "syntax_string": "#8cc265", "syntax_comment": "#97a2a2",
    "syntax_number": "#4fd8d8", "syntax_name": "#7ea6f0",                    # cyan's brighter one for numbers
    "diff_added": "#334435", "diff_removed": "#473639",                      # the ground 18 % toward green, red
}


def test_haides_is_the_first_built_in_palette_and_its_file_is_as_bundled():
    """`haides` first, then its light twin and the two generic ones; its file exactly as bundled."""
    # Catches: the identity's palette missing, placed after `dark` (the theme list's first row), or mistyped.
    assert list(BUILTIN) == ["haides", "haides-light", "dark", "light"]
    assert dict(BUILTIN["haides"]) == HAIDES_FILE


def test_haides_derives_its_twenty_one_roles():
    """Every role of `ROLES` once derived, written out."""
    # Catches: a rule that drifts on this ground, a stated role overridden by a derived one.
    roles = palette.derive(palette.from_file(BUILTIN["haides"])).roles       # every role
    assert roles == HAIDES_ROLES and list(roles) == list(ROLES)              # in ROLES's order


def test_haides_passes_both_limits_and_keeps_its_status_colours_apart():
    """No role fails; every text role reads at 4.5:1 or more (red the lowest, 5.52); purple, blue, red and accent
    stand 25 or more (CIE76) from the orange; green, yellow, orange and red 25 or more from each other."""
    # Catches: an unreadable role shipped as the default, or a flame (accent) or a hue mistaken for «needs you».
    p = palette.apply_limits(palette.derive(palette.from_file(BUILTIN["haides"])))  # the pipeline of a palette file
    assert p.failed == ()                                                    # nothing replaced
    ratios = {role: round(palette.contrast(p.roles[role], p.ground), 2) for role in TEXT_ROLES}  # on the ground
    assert ratios == {"text": 10.84, "dim": 5.73, "purple": 6.33, "blue": 6.15, "green": 7.17, "red": 5.52,
                      "yellow": 8.95, "orange": 6.62}                        # red the lowest
    for role in ("purple", "blue", "red", "accent"):                         # never read as «needs you»
        assert cie76(p.roles[role], p.roles["orange"]) >= 25, role
    status = ("green", "yellow", "orange", "red")                            # the status colours
    for i, a in enumerate(status):                                           # each pair once
        for b in status[i + 1:]:                                             # told apart
            assert cie76(p.roles[a], p.roles[b]) >= 25, (a, b)


def test_accent_follows_the_cyan_rule_unless_stated():
    """`accent` right after `orange` in ROLES; the three other built-ins derive it as the stronger of cyan and
    bright cyan on their ground; a stated accent is kept."""
    # Catches: the role in the wrong place, a rule that takes the dim cyan on a dark ground, a stated one overridden.
    assert ROLES[ROLES.index("orange") + 1] == "accent"                      # the brand's flame, after the orange
    derived = {name: palette.derive(palette.from_file(BUILTIN[name])).roles["accent"] for name in ("dark", "light")}
    assert derived == {"dark": "#66d9ef", "light": "#0d7383"}                # bright, the normal
    assert palette.derive(palette.from_file(FILE)).roles["accent"] == "#00ffff"  # primaries: bright cyan on black
    stated = palette.from_file({**FILE, "roles": {"accent": "#123456"}})     # stated outright
    assert palette.derive(stated).roles["accent"] == "#123456"               # kept


def test_the_first_start_takes_haides_and_a_kept_choice_stays():
    """The default palette is `haides`; a stored `dark` is read back as `dark`."""
    # Catches: a first start still on `dark`, or a person's kept choice rewritten to the new default.
    assert DEFAULTS.palette == "haides" and Settings().palette == "haides"
    assert validate({"palette": "dark"}).palette == "dark"


def test_the_page_takes_the_accent():
    """`style_vars` gives `--accent` with the other roles."""
    # Catches: the mark's lit square drawn with no colour (a variable the page never receives).
    out = palette.style_vars(palette.from_file(BUILTIN["haides"]), Settings())  # the page's variables
    assert out["--accent"] == "#10b8b8" and out["--ground"] == "#20282a"


def test_haides_light_reads_on_its_ground_and_on_raised():
    """`haides-light`, the light twin: every text role at 4.5:1 or more on the ground and on `raised` (the selected
    row's ground), the accent at 3:1 or more on both, nothing failed, a light palette."""
    # Catches: a light palette whose words or flame fade on the selected row, a role the limits had to replace, or the
    # twin shipped as a dark palette (launches would get the wrong `-ansi` theme).
    p = palette.apply_limits(palette.derive(palette.from_file(BUILTIN["haides-light"])))  # the pipeline
    assert (p.name, p.kind, p.failed) == ("haides-light", "light", ())
    for ground in (p.ground, p.roles["raised"]):                             # both grounds words sit on
        assert all(palette.contrast(p.roles[r], ground) >= palette.MIN_CONTRAST for r in TEXT_ROLES), ground
        assert palette.contrast(p.roles["accent"], ground) >= 3, ground      # the flame, a mark and a line

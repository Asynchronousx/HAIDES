"""`model/palette`: a palette file → every role by fixed rules, the two limits, the page's variables.

Colours here are made up or plain primaries; expected values are worked out by hand in the comments.
"""
import pytest                                                                # tables of cases

from ade.model import palette, scale                                         # under test; the measures' names
from ade.model.palette import ANSI_NAMES, REQUIRED, ROLES, TEXT_ROLES, Palette, PaletteError  # names, the error
from ade.model.settings import Settings                                      # font, size, corners

PRIMARIES = ("#000000", "#800000", "#008000", "#808000", "#000080", "#800080", "#008080", "#c0c0c0",
             "#808080", "#ff0000", "#00ff00", "#ffff00", "#0000ff", "#ff00ff", "#00ffff", "#ffffff")  # the 16
FILE = {"name": "made-up primaries", "ground": "#000000", "text": "#ffffff", **dict(zip(ANSI_NAMES, PRIMARIES))}
DULL = {**FILE, "ground": "#303030", "text": "#b0b0b0", "roles": {"blue": "#303080"}}  # purple, blue, red never read


def without(key):
    """The palette file with `key` left out."""
    return {k: v for k, v in FILE.items() if k != key}                       # one colour missing


@pytest.mark.parametrize("key", REQUIRED)
def test_missing_colour_refused_by_name(key):
    """A file lacking ground, text or one of the 16 is refused, the missing colour named."""
    # Catches: a missing colour silently defaulted (a palette drawn with a colour nobody chose), or an error
    # that does not say which colour to add.
    with pytest.raises(PaletteError) as caught:                              # refused
        palette.from_file(without(key))                                      # one colour missing
    assert caught.value.colour == key and key in str(caught.value)          # named


@pytest.mark.parametrize("key, value", [
    ("ground", "#12345"), ("text", "white"), ("bright_red", "#ff00zz"), ("cursor", "#fff"), ("black", 0),
    ("blue", "#0000ff00"), ("red", None),                                    # short, a word, bad digits, alpha, null
])
def test_malformed_colour_refused_by_name(key, value):
    """A colour that is not `#rrggbb` is refused, named; so is a null for a required one."""
    with pytest.raises(PaletteError) as caught:                              # refused
        palette.from_file({**FILE, key: value})                              # one colour malformed
    assert caught.value.colour == key                                        # named


def test_from_file_keeps_what_is_stated():
    """Name, colours in lower case, the 16 in order, a missing cursor as the text, stated roles only."""
    p = palette.from_file({**FILE, "ground": "#0A0B0C", "roles": {"orange": "#E08020"}})  # upper case accepted
    assert (p.name, p.kind, p.ground, p.text, p.cursor) == ("made-up primaries", "dark", "#0a0b0c", "#ffffff", "#ffffff")
    assert p.ansi == PRIMARIES and p.roles == {"orange": "#e08020"} and p.failed == ()  # stated roles only
    assert palette.from_file({**FILE, "cursor": "#ff8000"}).cursor == "#ff8000"  # a cursor of its own


def test_kind_stated_or_read_from_the_ground():
    """A stated kind is kept; a missing one is light from a ground of lightness L* 50 up; a third kind refused."""
    assert palette.from_file({**FILE, "kind": "light"}).kind == "light"      # stated, even on a black ground
    assert palette.from_file({**FILE, "ground": "#fafafa"}).kind == "light"  # a light ground
    assert palette.from_file({**FILE, "ground": "#767676"}).kind == "dark"   # #767676: L* 49.64
    assert palette.from_file({**FILE, "ground": "#777777"}).kind == "light"  # #777777: L* 50.03
    with pytest.raises(PaletteError) as caught:                              # a kind of no meaning
        palette.from_file({**FILE, "kind": "dim"})                           # neither dark nor light
    assert caught.value.colour == "kind"                                     # named


@pytest.mark.parametrize("roles, named", [
    ({"lilac": "#aa88ff"}, "lilac"), ({"ground": "#111111"}, "ground"), ({"cursor": "#ffffff"}, "cursor"),
    ({"purple": "#zzz"}, "purple"), (["purple"], "roles"),
])
def test_stated_roles_checked(roles, named):
    """A stated role must be a role (not one of the file's own fields) with a colour."""
    with pytest.raises(PaletteError) as caught:                              # refused
        palette.from_file({**FILE, "roles": roles})                          # a bad `roles`
    assert caught.value.colour == named                                      # named


def test_a_file_that_is_not_an_object_refused():
    """A list, or a name that is not text."""
    for bad in (["#000000"], {**FILE, "name": 3}):                           # two shapes
        with pytest.raises(PaletteError):                                    # refused
            palette.from_file(bad)                                           # checked


def test_derive_by_the_fixed_rules():
    """Every role from ground, text and the 16, worked out by hand for black, white and the primaries."""
    # Catches: a rule that drifts (orange not the midpoint, a hue taken from the dim variant on a dark ground).
    roles = palette.derive(palette.from_file(FILE)).roles                    # every role
    assert roles == {
        "ground": "#000000", "text": "#ffffff", "cursor": "#ffffff",         # the file's own
        "raised": "#0f0f0f", "line": "#333333",                              # 255 × 6% = 15.3; × 20% = 51
        "dim": "#999999",                                                    # 40% toward black: 153, 7.4:1 reads
        "purple": "#ff00ff", "blue": "#0000ff", "green": "#00ff00", "red": "#ff0000", "yellow": "#ffff00",  # bright
        "orange": "#ff8000",                                                 # (255+255)/2, (0+255)/2 = 127.5 → 128
        "accent": "#00ffff",                                                 # cyan's brighter one on black
        "syntax_keyword": "#ff00ff", "syntax_string": "#00ff00", "syntax_comment": "#999999",
        "syntax_number": "#00ffff", "syntax_name": "#0000ff",                # cyan's brighter one; the blue
        "diff_added": "#002e00", "diff_removed": "#2e0000",                  # 255 × 18% = 45.9 → 46
    }
    assert list(roles) == list(ROLES)                                        # in ROLES's order


def test_orange_is_the_midpoint_rounded_half_up():
    """The orange is the channel-by-channel midpoint of bright red and bright yellow, a half rounded up."""
    # Catches: Python's `round`, which takes 126.5 to 126 (to the even), so the orange shifts by one step.
    p = palette.from_file({**FILE, "bright_red": "#fd0000", "bright_yellow": "#fffd00"})  # 253 and 255; 0 and 253
    assert palette.derive(p).roles["orange"] == "#fe7f00"                    # (253+255)/2 = 254; 126.5 → 127


def test_derive_on_a_light_ground_takes_the_darker_hues():
    """On white the normal (darker) colours stand out more; dim stops where 4.5:1 still holds."""
    roles = palette.derive(palette.from_file({**FILE, "ground": "#ffffff", "text": "#000000"})).roles
    assert (roles["purple"], roles["green"], roles["syntax_number"]) == ("#800080", "#008000", "#008080")  # normal
    assert roles["dim"] == "#666666"                                         # 40% toward white: 102, 5.7:1 on white


def test_derive_keeps_stated_roles_and_what_follows_them():
    """A stated purple stays, and the keyword colour follows it; a stated orange is not the midpoint."""
    roles = palette.derive(palette.from_file({**FILE, "roles": {"purple": "#aa88ff", "orange": "#e08020"}})).roles
    assert (roles["purple"], roles["syntax_keyword"], roles["orange"]) == ("#aa88ff", "#aa88ff", "#e08020")


def test_contrast_reference_values():
    """WCAG 2: black on white 21:1; #767676 on white 4.54:1 (the darkest grey that passes AA); a colour on itself 1."""
    assert palette.contrast("#000000", "#ffffff") == 21.0 == palette.contrast("#ffffff", "#000000")  # either order
    assert round(palette.contrast("#767676", "#ffffff"), 2) == 4.54          # passes
    assert round(palette.contrast("#777777", "#ffffff"), 2) == 4.48          # just fails
    assert palette.contrast("#3779b1", "#3779b1") == 1.0                     # no contrast


def test_a_role_that_does_not_read_keeps_its_hue_moved_toward_the_text_by_the_smallest_step():
    """Below 4.5:1 on the ground or on the selected row's ground: moved toward the text, 5% at a time, until it reads on
    both; not named in `failed`, which says who took the text colour. Those that read already stay as they are."""
    # Catches: a hue lost to the text colour, a step larger than it needs, a colour that reads on the row at rest and
    # not on the selected one, a role named as replaced while it is drawn in its own hue.
    limited = palette.apply_limits(palette.derive(palette.from_file(FILE)))  # pure blue on black: 2.44:1
    assert limited.roles["raised"] == "#0f0f0f" and palette.contrast("#6666ff", "#0f0f0f") < 4.5  # 40%: 4.48:1 there
    assert limited.roles["blue"] == "#7373ff" and limited.failed == ()       # 45%: 255 × 0.45 = 114.75 → 115; 5.14:1
    assert (limited.roles["purple"], limited.roles["red"], limited.roles["green"]) == ("#ff00ff", "#ff0000", "#00ff00")


def test_a_role_no_step_makes_readable_on_the_selected_row_keeps_what_reads_on_the_ground():
    """Half the way to the text at most. When no step reads on both grounds, the smallest that reads on the ground."""
    # Catches: a colour that is more the text's than its own and is named by nobody, a hue lost that the ground keeps.
    data = {**FILE, "ground": "#101010", "roles": {"blue": "#000040"}}       # nearly black on nearly black
    p = palette.apply_limits(palette.from_file(data))                        # raised #1e1e1e
    assert p.roles["blue"] == "#8080a0" and "blue" not in p.failed           # 50%: 5.00:1 on the ground, 4.38 on raised
    grey = {**FILE, "ground": "#282828", "text": "#959595"}                  # a text that is itself 4.47:1 on raised
    p = palette.apply_limits(palette.from_file(grey))                        # its pure magenta reads at 4.70:1
    assert p.roles["purple"] == "#ff00ff" and "purple" not in p.failed       # as it is: nothing to gain, nothing lost


def test_role_failing_a_limit_takes_text_colour():
    """No step within half the way to the text reads on the ground, or a purple or blue too close to the orange: the
    text colour, named."""
    # Catches: an unreadable role left on screen, a blue that reads as «needs you», or a fix the panel cannot name.
    dull = palette.apply_limits(palette.from_file(DULL))                     # 50% gives #707098, 2.80:1 on its ground
    assert dull.roles["blue"] == "#b0b0b0" and "blue" in dull.failed         # nothing of its hue can read
    close = palette.apply_limits(palette.from_file(                          # derived inside, then limited
        {**FILE, "roles": {"orange": "#ff8000", "purple": "#ff8a10", "blue": "#3399ff"}}))  # a purple like the orange
    assert close.roles["purple"] == "#ffffff" and close.failed == ("purple",)  # CIE76 ≈ 4, under 25: too close
    assert close.roles["blue"] == "#3399ff"                                  # a readable blue far from the orange


def test_limits_on_text_and_twice():
    """Text below the limit is named and stays; a second call keeps what the first named."""
    grey = palette.apply_limits(palette.from_file({**FILE, "ground": "#777777", "text": "#888888"}))  # no contrast
    assert "text" in grey.failed and grey.roles["text"] == "#888888"         # named, nothing can replace it
    once = palette.apply_limits(palette.from_file(DULL))                     # three failed
    assert palette.apply_limits(once).failed == ("purple", "blue", "red") == once.failed  # unchanged by a second call


def toward(colour: str, text: str, percent: int) -> str:
    """`colour` moved toward `text` by `percent`, a half rounded up, in whole numbers: worked out here."""
    pairs = ((int(colour[i:i + 2], 16), int(text[i:i + 2], 16)) for i in (1, 3, 5))  # channel by channel
    return "#" + "".join(f"{(2 * (100 * a + (b - a) * percent) + 100) // 200:02x}" for a, b in pairs)  # `#rrggbb`


def test_every_text_role_reads_after_the_limits():
    """Whatever the 16, after `apply_limits` every text role reads on the ground, or is named in `failed`; it reads on
    the selected row's ground too whenever a step within half the way to the text does; and exactly the named ones
    are in the text colour."""
    # Catches: a palette whose words fade on the selected row, a role in the text colour that the panel does not name,
    # one named that kept its hue.
    for ground in ("#000000", "#ffffff", "#777777", "#3779b1"):              # dark, light, mid grey, a blue
        file = palette.from_file({**FILE, "ground": ground, "text": "#ffffff" if ground != "#ffffff" else "#000000"})
        before, p = palette.derive(file).roles, palette.apply_limits(file)   # as the rules give them; as drawn
        both = (p.ground, p.roles["raised"])                                 # a row at rest; the selected one
        for role in TEXT_ROLES:                                              # each text role
            got, steps = p.roles[role], [toward(before[role], p.text, n) for n in range(0, 55, 5)]  # and what it may be
            if role in p.failed:                                             # named: in the text colour, for a reason
                assert got == p.text and not any(palette.contrast(c, p.ground) >= 4.5 for c in steps), (ground, role)
                continue                                                     # nothing of its own hue reads there
            assert got in steps and palette.contrast(got, p.ground) >= 4.5, (ground, role)  # its own hue, and it reads
            if any(min(palette.contrast(c, g) for g in both) >= 4.5 for c in steps):  # one step reads on the two
                assert min(palette.contrast(got, g) for g in both) >= 4.5, (ground, role)  # so does what is drawn


def test_ansi_theme_uses_xterm_names():
    """Background, foreground, cursor and the 16 under xterm's names."""
    theme = palette.ansi_theme(palette.from_file({**FILE, "cursor": "#ff8000"}))  # a cursor of its own
    assert theme == {"background": "#000000", "foreground": "#ffffff", "cursor": "#ff8000",
                     "black": "#000000", "red": "#800000", "green": "#008000", "yellow": "#808000",
                     "blue": "#000080", "magenta": "#800080", "cyan": "#008080", "white": "#c0c0c0",
                     "brightBlack": "#808080", "brightRed": "#ff0000", "brightGreen": "#00ff00",
                     "brightYellow": "#ffff00", "brightBlue": "#0000ff", "brightMagenta": "#ff00ff",
                     "brightCyan": "#00ffff", "brightWhite": "#ffffff"}      # written out


def test_style_vars():
    """One `--<role>` per role, the font as a quoted CSS list, the size in px, the radius by the corners setting, the
    zoom's factor, and every measure of `model/scale` in whole pixels with the line."""
    p = palette.derive(palette.from_file(FILE))                              # every role
    square = palette.style_vars(p, Settings(corners="square"))               # square corners, the other defaults
    assert square["--radius"] == "0px" and square["--size"] == "13px"        # square corners, size 13
    assert square["--font"] == '"Hack Nerd Font Mono", monospace'            # quoted, then the fallback
    assert square["--syntax-keyword"] == "#ff00ff" and square["--diff-added"] == "#002e00"  # `_` written `-`
    values = {"--ready", "--waiting", "--resting", "--accent-word", "--font", "--size", "--radius", "--zoom", "--line-height"}
    assert set(square) == {"--" + r.replace("_", "-") for r in ROLES} | values | set(scale.MEASURES)  # and no more
    assert (square["--control"], square["--s8"], square["--line-height"]) == ("24px", "8px", "19.5px")  # at 100 %
    used = palette.style_vars(p, Settings(size=12, zoom=90))                 # the settings in use
    assert (used["--control"], used["--s8"], used["--line-height"], used["--zoom"]) == ("22px", "7px", "16px", "0.9")
    odd = palette.style_vars(p, Settings(font='My "Odd"\\ Mono\n', size=24, corners="round"))  # quote, backslash
    assert odd["--font"] == '"My \\"Odd\\"\\\\ Mono", monospace' and odd["--radius"] == "6px" and odd["--size"] == "24px"
    assert palette.style_vars(palette.from_file(FILE), Settings())["--orange"] == "#ff8000"  # derived when needed


BUILTIN_FAILED = {                                                           # what the limits name, written out
    "haides": (),                                                            # made for HAIDES: everything reads
    "dark": (),                                                              # its stated red and purple read
    "haides-light": (),                                                      # made for HAIDES: everything reads
    "light": (),                                                             # made for ade: everything reads
}
STATED = {                                                                   # role → (stated, what the rules give without)
    "dark": {"red": ("#f9709f", "#f92672"), "purple": ("#b287fe", "#ae81ff")},  # Monokai's bright ones, 35% and 5%
    "light": {"orange": ("#ab4d14", "#ba5213"), "green": ("#1e7831", "#1e7d32"),  # 10%, 5%
              "dim": ("#686868", "#6c6c6c")},                                # 5%
}
FOLLOWS = {"dark": {"diff_removed": "#4d3539", "syntax_keyword": "#b287fe"},  # what is drawn from them
           "light": {"diff_added": "#d2e3d6", "syntax_string": "#1e7831", "syntax_comment": "#686868"}}
RESTING = {"haides": 66, "haides-light": 56, "dark": 65, "light": 76}        # a resting dot's share of `dim`, percent


def cie76(a: str, b: str) -> float:
    """The CIE76 distance of two `#rrggbb` colours (sRGB, D65), worked out here, apart from the code under test."""
    def lab(colour: str) -> "tuple[float, float, float]":
        """CIE L*a*b* of one colour."""
        lin = [(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4) for c in
               (int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5))]          # linear light
        xyz = [sum(m * v for m, v in zip(row, lin)) / w for row, w in zip(
            ((0.4124, 0.3576, 0.1805), (0.2126, 0.7152, 0.0722), (0.0193, 0.1192, 0.9505)), (0.95047, 1.0, 1.08883))]
        f = [t ** (1 / 3) if t > (6 / 29) ** 3 else t / (3 * (6 / 29) ** 2) + 4 / 29 for t in xyz]  # the curve
        return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])    # L*, a*, b*
    return sum((x - y) ** 2 for x, y in zip(lab(a), lab(b))) ** 0.5          # Euclidean in Lab


@pytest.mark.parametrize("name", sorted(STATED))
def test_dark_and_light_state_the_roles_that_would_fade_on_the_selected_row(name):
    """Each role stated is what the palette's rules give moved toward its text by the smallest step of 5% that reads at
    4.5:1 on the ground and on `raised`, the selected row's ground; none is named in `failed`; what is drawn from a
    role follows it. The red stays at a CIE76 distance of 25 or more from the orange, and the terminal's sixteen (the
    colours Claude Code draws with) are as the file has them."""
    # Catches: a status, a count or a word that fades on the selected row, a hue moved further than it needs, a red
    # that reads but looks like «needs you», a diff ground still tinted with the old hue, the terminal's colours changed
    # with the roles.
    data, stated = palette.BUILTIN[name], STATED[name]                       # the palette file; what it states
    assert data["roles"] == {role: value for role, (value, _was) in stated.items()}  # no other
    bare = palette.derive(palette.from_file({k: v for k, v in data.items() if k != "roles"}))  # with none stated
    p = palette.apply_limits(palette.from_file(data))                        # the pipeline
    both = (p.ground, p.roles["raised"])                                     # a row at rest; the selected one
    for role, (value, was) in stated.items():                                # each one stated
        assert bare.roles[role] == was, role                                 # what it is moved from
        steps = [toward(was, p.text, n) for n in range(0, 55, 5)]            # the colour itself, then 5% at a time
        reads = [c for c in steps if min(palette.contrast(c, g) for g in both) >= palette.MIN_CONTRAST]  # on the two
        assert value == reads[0] != was and p.roles[role] == value, role     # the smallest; kept by the limits
    assert palette.apply_limits(bare).roles == {**p.roles, **{r: bare.roles[r] for r in FOLLOWS[name]}}  # imported
    assert {role: p.roles[role] for role in FOLLOWS[name]} == FOLLOWS[name] and p.failed == ()  # the tints, the syntax
    assert cie76(p.roles["red"], p.roles["orange"]) >= 25                    # never mistaken for «needs you»
    assert p.ansi == tuple(str(data[n]).lower() for n in ANSI_NAMES)         # the terminal's as they were


@pytest.mark.parametrize("name", sorted(RESTING))
def test_a_resting_dot_takes_the_least_of_dim_that_reads_and_stays_quieter_than_a_working_one(name):
    """`--resting`: the smallest share of `dim`, from 55% up, that reads at 3:1 on the ground and on `raised`, held where a
    working dot (the accent, whole) would have less than one and a half times its contrast."""
    # Catches: a dot that cannot be seen on the selected row, one as strong as a working dot (the person: «i need to
    # look carefully to understand if they're working or not»), a share larger than it needs.
    p = palette.apply_limits(palette.from_file(palette.BUILTIN[name]))       # the pipeline
    assert palette.style_vars(p, Settings())["--resting"] == f"{RESTING[name]}%"  # what the page draws it with
    both, dim, accent = (p.ground, p.roles["raised"]), p.roles["dim"], p.roles["accent"]  # where, and with what

    def seen(share: int) -> "tuple[float, float]":
        """At one share: the lower contrast on the two grounds; how many times it a working dot's is, at least."""
        dots = [(palette.contrast(toward(g, dim, share), g), palette.contrast(accent, g)) for g in both]  # over each
        return min(rest for rest, _ in dots), min(work / rest for rest, work in dots)  # the worst of the two
    reads, times = seen(RESTING[name])                                       # as drawn
    assert times >= 1.5                                                      # always clearly quieter
    if name == "haides-light":                                               # its teal is itself 3.40:1 on `raised`
        assert reads < 3 and seen(RESTING[name] + 1)[1] < 1.5 and seen(73)[0] >= 3 > 1.2 > seen(73)[1]  # never both
    else:
        assert reads >= 3 > seen(RESTING[name] - 1)[0]                       # it reads, and one less would not


def test_a_resting_dot_never_goes_under_its_least_share_nor_over_dim_itself():
    """A faint accent holds it at 55%; a `dim` that is itself under 3:1 is drawn whole when the accent leaves room."""
    # Catches: a dot that vanishes beside a faint accent, a share over 100%.
    faint = {**FILE, "roles": {"accent": "#303030", "dim": "#999999"}}       # an accent at 1.6:1 on black
    assert palette.style_vars(palette.from_file(faint), Settings())["--resting"] == "55%"
    for dim, share in (("#626262", "96%"), ("#505050", "100%")):             # 3:1 on #0f0f0f at 96%; 2.4:1 whole
        low = {**FILE, "roles": {"dim": dim}}                                # beside a bright cyan, which leaves room
        assert palette.style_vars(palette.from_file(low), Settings())["--resting"] == share, dim


WORD = {"haides": "#10b8b8", "haides-light": "#0c7070", "dark": "#66d9ef", "light": "#0d7383"}  # a word's accent


@pytest.mark.parametrize("name", sorted(WORD))
def test_a_word_under_the_pointer_takes_the_accent_by_measure(name):
    """`--accent-word`: the accent itself where it reads at 4.5:1 on the ground, on the band
    of a pointed row and on a menu's raised line (three of the four), else the least step that does (`haides-light`)."""
    # Catches: a word at 3.86:1, or one at 3.97:1 on a menu's line, a palette told by its name, an accent changed for the icons and the lines too.
    p = palette.apply_limits(palette.from_file(palette.BUILTIN[name]))       # the pipeline
    out = palette.style_vars(p, Settings())
    assert out["--accent-word"] == WORD[name] and all(palette.contrast(WORD[name], ground) >= 4.5
        for ground in (p.ground, out["--raised"], palette._mix(p.ground, out["--accent"], 0.08)))  # each it stands on
    assert (out["--accent-word"] == out["--accent"]) == (name != "haides-light")  # one moved, and the accent did not


def test_a_word_under_the_pointer_reads_with_any_palette():
    """An accent that no step makes readable gives way to the text's colour."""
    # Catches: an imported palette whose words vanish under the pointer.
    faint = {**FILE, "roles": {"accent": "#101010"}}                         # next to nothing on black
    p = palette.from_file(faint)
    word = palette.style_vars(p, Settings())["--accent-word"]
    assert word == p.text or palette.contrast(word, p.ground) >= 4.5


def test_builtin_text_contrast_at_least_4_5():
    """The four built-in palettes: after the limits every text role reads at 4.5:1 on the ground and on `raised`, the
    selected row's; the roles the limits replaced are exactly those written out; a few source values are pinned
    against typos."""
    # Catches: a built-in palette shipped with an unreadable role, a role failing that nobody reported, a new or
    # missing built-in, or a colour mistyped when copied from its source.
    assert set(palette.BUILTIN) == {"haides", "haides-light", "dark", "light"}  # the four, no more
    for name, data in palette.BUILTIN.items():                               # each built-in
        p = palette.apply_limits(palette.derive(palette.from_file(data)))    # the pipeline of a palette file
        assert (p.name, p.failed) == (name, BUILTIN_FAILED[name])            # named as keyed; failed as written
        assert all(palette.contrast(p.roles[r], g) >= palette.MIN_CONTRAST for r in TEXT_ROLES
                   for g in (p.ground, p.roles["raised"])), name             # at rest and selected
        assert p.roles == palette.derive(palette.from_file(data)).roles, name  # the limits move nothing of ours
    dark = palette.BUILTIN["dark"]                                           # the one with a source
    assert (dark["ground"], dark["text"], dark["cursor"]) == ("#272822", "#f8f8f2", "#f8f8f0")  # editor.*
    assert (dark["red"], dark["bright_blue"], dark["bright_magenta"]) == ("#C4265E", "#819aff", "#AE81FF")  # ansi*
    assert (palette.BUILTIN["light"]["kind"], palette.BUILTIN["light"]["ground"]) == ("light", "#fafafa")


def test_a_palette_built_by_hand_is_derived_before_use():
    """`apply_limits` and `style_vars` derive first, so an underived palette is never half-drawn."""
    bare = Palette("bare", "dark", "#000000", "#ffffff", "#ffffff", PRIMARIES, {})  # no role at all
    assert set(palette.apply_limits(bare).roles) == set(ROLES)               # complete

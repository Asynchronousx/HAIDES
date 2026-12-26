"""The page's icons come from one family of the app's own, tables of cells read in the page's modules (never run): T1
every sign has a drawing at each size (`SIZES`), square, of whole cells, that reaches its box's edges as its neighbours do
and is no other sign's; T2 no page module makes a drawing of its own beside the one door, `js/cells`, but the mark
(`js/mark`), the two dots of state (over Files' opener, at the person icon) and the ground of the marked line in the
switcher; the same signs as thin lines are `js/line_signs` alone (each in both: `shell/test/unit/page_lines.test.js`);
T3 no string of the page holds a glyph a control used to show (`‹ › ✕ × ↗ ▸ ▾`), but the one menu path in words of
`js/notify`, and no control is made of a bare `+`; T4 every icon a module names, and every glyph of the file kinds'
table, is a sign of the family.
"""
import re                                                                    # the tables, out of the modules' text
from pathlib import Path                                                     # the repository

from tests.guard.jswalk import js_files                                      # the page's modules, parsed

ROOT = Path(__file__).resolve().parents[2]                                   # the repository's root
JS = ROOT / "ade/web/js"                                                     # the page's modules
GLYPHS = ("‹", "›", "✕", "×", "↗", "▸", "▾")                                  # the faces the icons replaced
WORDS_EXEMPT = {"js/notify.js"}                                              # its MISSING names a menu path in words
SIZES = (25, 20, 18, 16, 15, 12, 11)                                         # cells a sign is drawn at; 11 stands for 22
TABLES = ("signs_list.js", "signs_window.js", "signs_files.js")              # the modules of the family
SMALL = {"chevron-right", "chevron-left", "chevron-down", "chevron-up", "dots"}  # quiet on purpose


def signs() -> "dict[str, dict[int, list[str]]]":
    """A sign's name → its drawings, by size, read as `js/signs` reads them."""
    out = {}
    for name in TABLES:                                                      # each module
        for key, text in re.findall(r'^  "?([\w-]+)"?: `\n(.*?)`,$', (JS / name).read_text(), re.MULTILINE | re.DOTALL):
            assert key not in out, key                                       # named once
            lines, left, out[key] = text.split("\n"), 0, {}                  # the columns, one after the other
            for top in lines[0].split(" "):
                column = "\n".join(line[left:left + len(top)].rstrip() for line in lines).strip("\n")
                for part in re.split(r"\n\n+", column):                      # one under the other
                    out[key][len(part.split("\n"))] = part.split("\n")
                left += len(top) + 1
    return out


def module(name: str):
    """One page module, parsed."""
    return next(f for f in js_files(ROOT) if f.rel == f"ade/web/js/{name}")  # by its file name


def object_keys(js, const: str) -> dict:
    """The pairs of the object literal assigned to `const` in `js`: key → the value's text, quotes taken off."""
    for node in js.nodes():                                                  # every node
        name = node.child_by_field_name("name") if node.type == "variable_declarator" else None
        if name is not None and name.text.decode() == const:                 # the declaration
            pairs = [p for p in node.child_by_field_name("value").named_children if p.type == "pair"]
            unq = lambda n: n.text.decode().strip("\"'")                     # a key or a string, unquoted
            return {unq(p.child_by_field_name("key")): unq(p.child_by_field_name("value")) for p in pairs}
    raise AssertionError(f"no {const} in {js.rel}")                          # the table is missing


def test_every_sign_is_drawn_at_every_size_and_none_twice():
    # Catches: a size missing (its sign small in its box beside the others), a row cut short (the drawing would lean), a
    # sign copied for another meaning, a drawing that fills half of its box.
    family = signs()
    assert len(family) >= 45                                                 # the whole family was read
    for name, sizes in family.items():
        assert tuple(sizes) == SIZES, (name, tuple(sizes))                   # finest first
        for n, rows in sizes.items():
            assert all(len(row) == n and set(row) <= {"#", "."} for row in rows), (name, n)  # square, whole cells
            wide = max(row.rindex("#") for row in rows if "#" in row) - min(row.index("#") for row in rows if "#" in row) + 1
            high = sum("#" in row for row in rows)                           # the rows with any ink
            assert name in SMALL or max(wide, high) >= 0.8 * n, (name, n, wide, high)
    for n in SIZES:                                                          # one drawing, one meaning
        faces = {}
        for name, sizes in family.items():
            faces.setdefault("\n".join(sizes[n]), []).append(name)
        assert [names for names in faces.values() if len(names) > 1] == [], n


def test_each_arrow_beside_a_pillar_points_where_its_column_goes():
    # Catches: a drawing turned the wrong way, or its two states exchanged: hide the list and widen the file to the left,
    # bring the list back and give the session its room back to the right.
    family, to = signs(), {"bar-hide": "left", "panel-right-open": "left", "panel-left-open": "right", "panel-right-close": "right"}
    for name, way in to.items():
        for n, rows in family[name].items():
            high = [sum(row[x] == "#" for row in rows) for x in range(n)]    # the ink of each column
            arrow = [x for x in range(n) if 0 < high[x] < 0.7 * n            # those of the arrow, not the pillar's
                     and "#" * high[x] in "".join(row[x] for row in rows)]   # nor its head's and foot's
            head = max(arrow, key=lambda x: high[x])                         # where its head is widest
            assert (head - arrow[0] < arrow[-1] - head) == (way == "left"), (name, n, high)


def test_no_module_draws_a_sign_beside_the_one_door():
    # Catches: a sign made where it is needed, which would stay as it is when the style changes; an icon drawn on another
    # grid beside the family's (two families on one screen).
    made = sorted({f.rel[len("ade/web/js/"):] for f in js_files(ROOT) for _callee, args, _line in f.calls()
                   if any(a.type == "string" and a.text.decode().strip("\"'") == "svg" for a in args[:2])})
    assert made == ["account_menu.js", "cells.js", "files.js", "mark.js", "switch_look.js"]
    found = sorted({f.rel for f in js_files(ROOT) if b"0 0 16 16" in f.source or b"0 0 15 15" in f.source})  # their own
    assert found == ["ade/web/js/files.js", "ade/web/js/mark.js"]            # the dot over Files' opener; the mark
    assert [f.rel for f in js_files(ROOT) if b"0 0 24 24" in f.source] == ["ade/web/js/mark.js"]  # the mark, larger


def test_no_glyph_face_left():
    # Catches: a control or a chevron drawn as a font's glyph again (it sits at the font's own heights, in another
    # family), or a control made of a bare `+`.
    left = [(f.rel, line, text) for f in js_files(ROOT) if f.rel[len("ade/web/"):] not in WORDS_EXEMPT
            for kind, text, line in f.leaves() if kind == "string_fragment" and any(g in text for g in GLYPHS)]
    plus = [(f.rel, line) for f in js_files(ROOT) for callee, args, line in f.calls()
            if callee == "control" and args and args[0].type == "string" and args[0].text.decode().strip("\"'") == "+"]
    assert (left, plus) == ([], [])


def test_every_icon_named_is_drawn():
    # Catches: a control or a file kind naming an icon the family does not hold (drawn as nothing, or an error).
    drawn = set(signs())                                                     # the drawings
    named = [(f.rel, line, args[0].text.decode().strip("\"'")) for f in js_files(ROOT)
             for callee, args, line in f.calls() if callee == "icon" and args and args[0].type == "string"]
    assert [n for n in named if n[2] not in drawn] == [] and named           # literal names, each drawn
    kinds = object_keys(module("look.js"), "KIND_ICONS")                     # the file kinds' glyphs
    assert sorted(set(kinds.values()) - drawn) == []                         # each glyph drawn

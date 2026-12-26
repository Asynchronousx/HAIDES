"""The signs of the coding CLIs on the page (`js/cli_sign`, `js/sources`, clis.css), on the fake app: alone; with thirty
sessions on six accounts of five CLIs (`tests.fakes.clis.five_accounts`); with two accounts of one CLI (`two_accounts`);
and with one account.

1. A drawing is made of cells in a box of 14 px, whole pixels of the screen filled in the words' grey, never a line: a
   text that is markup makes no element of its own and runs nothing; at most it colours some cells. (The app refuses
   such a file, and pushes cells alone: `model/cli_sign`, `model/cli_cells`. The page does not count on it.) A letter
   stands in the same box. Neither takes the pointer, and a reader hears neither.
2. Every session has its CLI's sign at its left, Claude Code's as any other's (its place to the pixel:
   `test_sign_place.py`). A sign takes no room in the lines: every row, every name and every dot stands where it
   stands without it; the dot keeps its glyph, its colours and its motion. So on a pinned row, on one open in another
   terminal, on a name cut short, on a row with counts, in a window 820 px wide.
3. A sign is grey: 3:1 or more in the four palettes on the ground, the selected row's and the band under the pointer. It never moves.
4. The switcher's entries have the signs of the list's rows, in the same place.
5. The first line of a row's hint says whose it is, and so does its name as a screen reader is given it.
6. Two accounts of one CLI have its one sign; the hint and the spoken name say the account.
7. The rule of the names, for every kind of list.
8. One account: no row has a sign, a row has the parts it always had and the sheet of the signs moves nothing on the
   page. Its hint says nothing of whose it is.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_cli_signs.py
"""
import json                                                                  # values written into page scripts

import pytest                                                                # the `browser` marker

from ade.model.cli_cells import cells_of                                     # a line in cells, as it is pushed
from ade.model.palette import contrast                                       # the ratio the palettes are held to
from tests.e2e.cdp import CTRL                                               # the manager's chord
from tests.e2e.facts_page import row_facts                                   # what a rest of the pointer says
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.peek_page import move                                         # the pointer
from tests.e2e.reader_page import heard                                      # the page as a reader is given it
from tests.e2e.switcher_page import BOX, chord                               # the session switcher
from tests.e2e.test_row_hover import PALETTES, VARS, channels, hexed, share  # the four palettes, their band; bytes
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.clis.five_accounts import ROWS, USUAL, WORK                 # what the scene lists, in its order

pytestmark = pytest.mark.browser                                             # collected only with --e2e
MADE = """(async (given) => { const { signEl } = await import('./js/cli_sign.js');
  const line = document.createElement('div'); document.body.append(line);
  line.style.cssText = 'position:fixed;top:0;left:0;display:flex;z-index:99';
  const all = given.map((one) => { const el = signEl(one); line.append(el); return el; });
  await new Promise((done) => setTimeout(done, 100));
  const seen = all.map((el) => { const box = el.getBoundingClientRect(), css = getComputedStyle(el);
    const rest = el.querySelector('.cells-rest'), ink = rest && rest.getBBox(), look = rest && getComputedStyle(rest);
    return {size: [box.width, box.height], inside: [...new Set([...el.querySelectorAll('*')].map((e) => e.localName))],
      ink: ink && [ink.width, ink.height], look: look && [look.stroke, look.fill === css.color, look.shapeRendering],
      hidden: el.getAttribute('aria-hidden'), pointer: css.pointerEvents, weight: css.fontWeight,
      text: el.textContent}; });
  line.remove(); return {seen, ran: window.ran || null}; })"""
MARKUP = '"/></svg><img src=x onerror="window.ran=1"><svg><path d="M4 12h16'  # what markup would make an element of
SIX, TWO = "tests.fakes.clis.five_accounts", "tests.fakes.clis.two_accounts"  # the scenes
LIST, ENTRIES = "#sessions .row", ".switcher .switch-entry"                  # a session's row; its entry
DRAWN = """((all) => [...document.querySelectorAll(all)].map((row) => { const part = (s) => row.querySelector(s);
  const box = (e) => { const r = e.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; };
  const [name, sign, dot, pin] = ['.name', '.cli-sign', '.dot', '.pin-mark'].map(part), css = getComputedStyle(dot);
  const path = sign && part('.cli-sign .cells-rest path'), [line, second] = row.querySelectorAll('.line');
  return {row: box(row), line: box(line), text: box(name), dot: box(dot), sign: sign && box(sign),
    draws: path ? path.getAttribute('d') : sign && sign.textContent, glyph: dot.textContent,
    parts: [...line.children].map((e) => e.classList[0]), first: second.children[0].classList[0], cut: name.scrollWidth > name.clientWidth,
    pinned: !!pin && pin.getClientRects().length > 0,
    look: [css.color, css.fontSize, css.textShadow, css.animationName]}; }))"""  # each row, as drawn
SIGNS = """(async (s) => { const { signEl } = await import('./js/cli_sign.js'), line = document.createElement('div');
  document.body.append(line); line.style.cssText = 'position:fixed;top:0;left:0;display:flex';
  const all = s.sources.map((one) => { const el = signEl(s.sources.find((c) => c.cli === one.cli));
    el.style.width = el.style.height = '16px'; line.append(el); return [one.id, el]; });
  await new Promise((done) => setTimeout(done, 100)); line.remove();
  const drawn = (el) => el.querySelector('.cells-rest path')?.getAttribute('d') ?? el.textContent;
  return Object.fromEntries(all.map(([id, el]) => [id, drawn(el)]));
  })(window.__ade.state())"""                                                # account → its CLI's sign, at a row's size
BARE = """(() => { const sheet = new CSSStyleSheet(); sheet.replaceSync('.row .cli-sign { display: none; }');
  document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet]; return 1; })()"""  # the rows without signs
AGAIN = "(document.adoptedStyleSheets = document.adoptedStyleSheets.slice(0, -1), 1)"  # and with them
INK = """((sel) => { const css = getComputedStyle(document.querySelector(sel));
  return [css.color, css.animationName, css.textShadow, css.transitionDuration]; })"""  # its colour; its motion
NAMED = """(async (states) => { const { whose } = await import('./js/sources.js');
  return states.map(([sources, id]) => whose({ sources }, id)); })"""       # the rule itself
CLAUDE, CODEX = {"cli": "claude", "name": "Claude Code"}, {"cli": "codex", "name": "Codex"}  # each CLI's first account
WIDE, NARROW = (1280, 860), (820, 700)                                       # the drawing's window; a small one
PARTS = ["name", "icon", "icon", "icon", "dot", "ctl", "ctl", "ctl"]         # a row's first line: the pin, its own window,
#                                                                              that it leads


async def looked(person, _app) -> dict:
    """A drawing, a text that is none, a letter: each made by the module, placed in the page and measured."""
    given = [{"sign": cells_of("M4 7h6")}, {"sign": MARKUP}, {"letter": "M"}, {"letter": "<b>"}]
    return await person.page.eval(f"{MADE}({json.dumps(given)})")


def test_a_sign_is_cells_or_a_letter_and_never_markup(tmp_path, request):
    """Four signs, each in its own 14 px."""
    # Catches: a text written into markup, where a file could put any element into the page; a line among cells.
    seen = run_pair(tmp_path, request, (), looked)
    drawn, wrong, letter, odd = seen["seen"]
    assert drawn["inside"] == ["svg", "g", "path"] and set(wrong["inside"]) <= {"svg", "g", "path"}
    assert (drawn["ink"], drawn["look"]) == ([10, 2], ["none", True, "crispedges"])  # 2 of its 12 cells thick
    assert max(wrong["ink"]) <= 14 and seen["ran"] is None                   # inside its box, and nothing run
    assert (letter["inside"], letter["text"], letter["weight"]) == ([], "M", "500") and odd["text"] == "<b>"
    for one in seen["seen"]:
        assert (one["size"], one["hidden"], one["pointer"]) == ([14, 14], "true", "none")


async def shown(person, size: "tuple[int, int]") -> None:
    """A window of this size with the bar open in it."""
    await person.page.viewport(*size); await settle(0.4)                     # laid out again
    if await person.page.eval("document.getElementById('bar').hidden"):      # a narrow window folds it
        await person.key("q", CTRL); await until(person.page, "!document.getElementById('bar').hidden")


async def rows_of_six(person, _app) -> dict:
    """The thirty rows wide and narrow, with and without their signs; the switcher; what is said of three."""
    page, seen = person.page, {}
    await unfolded(person); await until(page, "document.querySelectorAll('#sessions .row').length === 30", 15)
    seen["signs"] = await page.eval(SIGNS)
    for size in (WIDE, NARROW):
        await shown(person, size)
        drawn = await page.eval(f"{DRAWN}({json.dumps(LIST)})"); await page.eval(BARE)
        seen[size] = [drawn, await page.eval(f"{DRAWN}({json.dumps(LIST)})")]; await page.eval(AGAIN)
    await shown(person, WIDE)
    seen["heard"] = [one["name"] for one in await heard(page, LIST)][:5]     # as a reader is given them
    seen["box"] = [one["cli"] for one in (await row_facts(page)).values()][:5]   # as a rest of the pointer says it
    await chord(page); await until(page, BOX); await settle()
    seen["entries"] = await page.eval(f"{DRAWN}({json.dumps(ENTRIES)})")
    await person.key("Escape")
    return seen


async def inks(person, _app) -> dict:
    """A sign's colour in the four palettes: on its row at rest, selected, under the pointer."""
    page, seen = person.page, {}
    await unfolded(person); await until(page, "document.querySelectorAll('#sessions .row').length === 30", 15)
    await command(page, "select", {"session": "codex/00000007"}); await settle(0.6)  # its row, and another CLI's after
    other = "#sessions .row[data-key='your-cli/00000005']"                     # a letter, on a row beside it
    spot = await page.eval(f"((r) => [r.left + 80, r.top + 20])(document.querySelector({json.dumps(other)})"
                           ".getBoundingClientRect())")                      # on its name
    for palette in PALETTES:
        await command(page, "palette", {"name": palette})
        await until(page, f"window.__ade.state().settings.values.palette === {palette!r}")
        one = {"vars": await page.eval(VARS)}
        for state, at in (("rest", (900, 600)), ("over", spot)):         # the pointer away, then on the row
            await move(page, *at); await settle(0.3)
            one[state] = await page.eval(f"{INK}({json.dumps(other + ' .cli-sign')})")
        one["selected"] = await page.eval(f"{INK}('#sessions .row.selected .cli-sign')")
        await chord(page); await until(page, BOX); await settle(0.3)     # the entry marked is the next one
        one["marked"] = await page.eval(f"{INK}('.switch-entry.marked .cli-sign')")
        await person.key("Escape"); await settle(0.2)
        seen[palette] = one
    return seen


async def said_of_two(person, _app) -> dict:
    """Two accounts of one CLI: the rows of the list and of the switcher, the rows' names in the box and to a reader."""
    page = person.page
    await unfolded(person); await until(page, "document.querySelectorAll('#sessions .row').length === 17", 15)
    rows = await page.eval(f"{DRAWN}({json.dumps(LIST)})")
    await chord(page); await until(page, BOX); await settle()                # the switcher too
    entries = await page.eval(f"{DRAWN}({json.dumps(ENTRIES)})")
    return {"rows": rows, "entries": entries, "heard": [one["name"] for one in await heard(page, LIST)],
            "box": [one["cli"] for one in (await row_facts(page)).values()]}


async def one_alone(person, _app) -> dict:
    """One account: its rows, and the rule of the names."""
    page = person.page
    await unfolded(person, "0000000d"); await until(page, "!!document.querySelector('#strip .entry')"); await settle(1)
    seen = {"box": [one["cli"] for one in (await row_facts(page)).values()]}  # with no sign on a row
    seen["off"] = await page.eval(f"{DRAWN}({json.dumps(LIST)})")
    seen["signs"] = await page.eval("document.querySelectorAll('.cli-sign').length")
    seen["names"] = await page.eval(f"{NAMED}({json.dumps([[list(sources), id] for sources, id, _ in NAMES])})")
    return seen


def a(id: str, account: str = "", **more) -> dict:
    """An account of the pushed state: `more` is what the first one of a CLI says for all."""
    return {"id": id, "account": account, "cli": "claude", **more}


NAMES = (                                                                    # the accounts; which; what it is called
    ((a("", "personal", **CLAUDE), a("w", "work"), a("x", **CODEX)), "", "Claude Code · personal"),
    ((a("", "personal", **CLAUDE), a("w", "work"), a("x", **CODEX)), "w", "Claude Code · work"),
    ((a("", "personal", **CLAUDE), a("w", "work"), a("x", **CODEX)), "x", "Codex"),  # its CLI has one here
    ((a("", **CLAUDE), a("w", "work"), a("x", **CODEX)), "", "Claude Code"),  # nobody named it
    ((a("", "personal", **CLAUDE), a("x", **CODEX)), "", "Claude Code"),     # named, and alone of its CLI
    ((a("", "personal", **CLAUDE), a("w", "Work PC")), "w", "Work PC"),      # one CLI: the account, as typed
    ((a("", **CLAUDE), a("w", "work")), "", "Claude Code"),                  # one CLI, no name
    ((a("", "personal", **CLAUDE),), "", ""),                                # one account: nothing to tell apart
    ((a("", **CLAUDE), a("w", "work")), "gone", ""),                         # one that left
)


def at_the_left(one: dict) -> bool:
    """Whether a row's sign stands 12 px into it, 16 px wide, in the middle of its height, before its name."""
    sign, row = one["sign"], one["row"]
    return (abs(sign[0] - row[0] - 12) < 0.1 and sign[2] - sign[0] == 16 and sign[2] <= one["text"][0]
            and abs((sign[1] + sign[3] - row[1] - row[3]) / 2) <= 0.5)


def test_every_session_has_its_clis_sign_at_its_left(tmp_path, request):
    """The thirty rows, in two windows, and the switcher."""
    seen = run_pair(tmp_path, request, (SIX,), rows_of_six)
    want = [seen["signs"][one[0]] for one in ROWS]                           # its account's CLI's, in the list's order
    assert len(set(want)) == 5 and want[0] == seen["signs"][USUAL] == seen["signs"][WORK]  # five CLIs, six accounts
    for size in (WIDE, NARROW):
        drawn, without = seen[size]
        assert [one["draws"] for one in drawn] == want                       # Catches: a row of Claude Code without one
        assert len({round(one["row"][3] - one["row"][1], 2) for one in drawn}) == 1  # one height for all of them
        for one, bare in zip(drawn, without):
            # Catches: a row, a dot or a list that a sign moves.
            assert all(one[part] == bare[part] for part in ("row", "text", "dot", "look"))
            assert (one["parts"], one["first"]) == ([*PARTS, "cli-sign"], "where") and at_the_left(one)
    wide = seen[WIDE][0]
    assert wide[1]["pinned"] and wide[6]["cut"] and wide[18]["glyph"] == "○"  # the kinds the drawing does not show
    assert wide[2]["look"] == wide[7]["look"]                                # both at work: one dot, whichever the sign
    assert [one["draws"] for one in seen["entries"]] == want                 # Catches: the switcher without them
    assert all(one["first"] == "where" and at_the_left(one) for one in seen["entries"])
    assert seen["box"] == ["Claude Code · personal", "Codex", "Claude Code · personal", "Claude Code · work", "your-cli"]
    assert seen["heard"][0] == "tidy the retry test, needs approval, pinned, Claude Code personal, folder shop"
    assert seen["heard"][1].endswith("pinned, Codex, folder shop") and ", Claude Code work, " in seen["heard"][3]


def test_a_sign_is_grey_and_reads_on_every_ground(tmp_path, request):
    """Four palettes."""
    seen = run_pair(tmp_path, request, (SIX,), inks)
    for palette, one in seen.items():
        colours = one["vars"]
        for state in ("rest", "selected", "marked"):
            assert hexed(channels(one[state][0])) == colours["--dim"], (palette, state)  # Catches: a sign in another colour
            assert one[state][1:] == ["none", "none", "0s"], (palette, state)   # Catches: a glow, a motion
        # Catches: a sign that stays grey beside its lit name (accent.css's one rule; its growth is test_pointer_rule's).
        assert hexed(channels(one["over"][0])) == colours["--accent-word"], palette
        for ground in (colours["--ground"], colours["--raised"], hexed(share(colours))):  # the last: under the pointer
            assert contrast(colours["--dim"], ground) >= 3, palette


def test_two_accounts_of_one_cli_have_its_one_sign(tmp_path, request):
    """«personal» and «work», both of Claude Code."""
    seen = run_pair(tmp_path, request, (TWO,), said_of_two)
    signs = [one["sign"] for one in (*seen["rows"], *seen["entries"])]       # Catches: a sign for an account
    assert len(signs) == 34 and None not in signs and len({json.dumps(one["draws"]) for one in seen["rows"]}) == 1
    whose = [{USUAL: "personal", WORK: "work"}[one[0]] for one in ROWS if one[0] in (USUAL, WORK)]
    assert seen["box"] == [f"Claude Code · {name}" for name in whose]        # the CLI too: there one looks it up
    assert all(f", {name}, folder " in said for name, said in zip(whose, seen["heard"]))  # and to a reader


def test_one_account_has_its_clis_sign(tmp_path, request):
    """The usual window; and the rule of the names, by itself."""
    seen = run_pair(tmp_path, request, ("whole",), one_alone)
    assert seen["signs"] >= len(seen["off"]) > 0                              # Catches: a sign that waits for a second CLI
    assert all(at_the_left(one) for one in seen["off"])
    assert set(seen["box"]) == {"Claude Code"}                               # Catches: a box that names no CLI
    assert seen["names"] == [name for _, _, name in NAMES]                   # Catches: a name too much, or too little

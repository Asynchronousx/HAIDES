"""Where the words of the session list begin (`--names`, clis.css; groups.css), and the pin on a group's line, in headless
Chrome on the fake app, the bar 240 px wide at zoom 100 and 140. The sign itself and a row's pin: `test_sign_place.py`.

1. Both lines of a row begin at one edge, measured from the bar's: 40 px after the sign, with one CLI in the list as with
   several; 54 px in a group made by hand, a step to the right of its name, the sign after the thin line, at 26 px. With
   no sign on the rows 12 px, under the first letter of SESSIONS, and 54 px in a group all the same.
   In the list by CLI a heading's sign is at 32 px and its word at 56; its loose rows begin under the sign, so does the
   arrow of a group there, its name at 52, and only a group's rows are a step in, under that name; the thin line at 35.
2. On the edge of the rows outside a group stand the agent view's row, «… n more» (in the switcher too) and the
   filter's folder lines.
3. A pinned group's line has the pin after its count and before the dot, 12 px, grey; its name gives way, «needs you» first.
4. No text of the list is a session's number, at rest, in a group, under a heading, in the edit mode or in the switcher.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_row_edges.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.groups_page import SCENES as SIX, group, pushed               # several CLIs; a group made by hand
from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.switcher_page import BOX, chord                               # the session switcher
from tests.e2e.test_edit_mode import PENCIL                                  # the edit mode's control
from tests.e2e.test_filter_folders import LENS                               # the head's lens
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.agents_row import GARDEN                             # the agent view's folder

pytestmark = pytest.mark.browser                                             # collected only with --e2e
VIEW, ONE = "agents_row", ("whole",)                                         # a folder for the agent view; one CLI
EDGES = """(() => { const zoom = parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--s14')) / 14;
  const bar = document.querySelector('#sessions').getBoundingClientRect().left, words = (e) => { const r = document.createRange();
    r.selectNodeContents(e); return r.getBoundingClientRect().left; };
  const from = (left) => Math.round((left - bar) / zoom * 10) / 10, all = (s) => [...document.querySelectorAll(`#sessions ${s}`)]
    .filter((e) => e.getClientRects().length), box = (e) => from(e.getBoundingClientRect().left);
  const row = (e) => [box(e.querySelector('.name')), box(e.querySelector('.where')), ...[...e.querySelectorAll('.cli-sign')].map(box)];
  const same = (rows) => [...new Set(rows.map((e) => JSON.stringify(row(e))))].map((one) => JSON.parse(one));
  return { head: from(words(all('.label-sessions')[0])), loose: same(all('.row[data-key]:not(.in-group, [data-key="agents"])')),
    inside: same(all('.row.in-group')), view: all('.row[data-key="agents"]').map(row), more: all('.list-more').map((e) => from(words(e))),
    folders: [...new Set(all('.filter-folder .icon').map(box))], heads: [...new Set(all('.group-sign').map(box))],
    names: all('.group-line .group-name').map(box), lines: [...new Set(all('.row.in-group').map((e) => Math.round((e.getBoundingClientRect()
      .left - bar + parseFloat(getComputedStyle(e, '::after').left)) / zoom)))] }; })()"""       # each kind's beginnings, each value once
NUMBERS = """[...document.querySelectorAll('#sessions *, .switcher *')].map((e) => e.textContent.trim())
  .filter((text) => /^\\d+\\.$/.test(text)).length"""                         # what would be a session's number
LINE = """(() => { const e = document.querySelector('#sessions .group-line'), at = (s) => { const b = e.querySelector(s)
    .getBoundingClientRect(); return [b.left, b.right]; }; const pin = e.querySelector('.pin-mark'), name = e.querySelector('.group-name');
  return { name: at('.group-name'), count: at('.group-count'), pin: at('.pin-mark'), need: at('.group-need'), dot: at('.dot'),
    ink: getComputedStyle(pin).color, cut: name.scrollWidth > name.clientWidth }; })()"""  # a group's line, its parts
MORE = """['.switch-entry .name', '.switcher .list-more'].map((s) => { const r = document.createRange();
  r.selectNodeContents(document.querySelector(s)); return r.getBoundingClientRect().left; })"""  # two beginnings


def near(seen, want) -> bool:
    """Whether every measure is the wanted one, to the pixel that a zoom rounds."""
    if isinstance(want, list):
        return len(seen) == len(want) and all(map(near, seen, want))
    return abs(seen - want) <= 1


async def measured(person, name: str, seen: dict) -> None:
    """The list as it is now, at 240 px and both zooms."""
    for zoom in (100, 140):
        assert (await command(person.page, "zoom", {"percent": zoom}))["ok"]; await settle(0.5)
        seen[f"{name} {zoom}"] = await person.page.eval(EDGES)
        await person.shot(f"edges-{name}-{zoom}")
    seen["numbers"] = seen.get("numbers", 0) + await person.page.eval(NUMBERS)


async def listed(person, _app) -> dict:
    """The rows alone, with the agent view's; what the filter offers; a group; the edit mode; the switcher."""
    page, seen = person.page, {}
    await unfolded(person); assert (await command(page, "widths", {"bar": 240}))["ok"]
    assert (await command(page, "agent-view", {"folder": GARDEN}))["ok"]
    await until(page, "!!document.querySelector('#sessions .row[data-key=\"agents\"]')", 10.0)
    await page.viewport(1440, 420); await settle(0.5); await measured(person, "loose", seen)  # a list with more under it
    await page.viewport(1440, 900); await press_head(person, LENS)
    await until(page, "!!document.querySelector('#sessions .filter-folder')", 5.0); await settle(0.4)
    await measured(person, "offer", seen); assert (await command(page, "filter", {}))["ok"]; await settle(0.5)
    keys = await pushed(page)
    await group(page, keys[0], keys[2], keys[3], name="a made-up name that is longer than the bar", pinned=True); await settle(0.4)
    await measured(person, "group", seen); assert (await command(page, "zoom", {"percent": 100}))["ok"]
    await page.eval(PENCIL); await settle(0.5); seen["numbers"] += await page.eval(NUMBERS); await page.eval(PENCIL)
    await chord(page); await until(page, BOX); await settle(0.4); seen["numbers"] += await page.eval(NUMBERS)
    seen["switcher"] = await page.eval(MORE); await person.key("Escape"); await settle(0.4)
    return seen


@pytest.mark.parametrize("scenes, loose, inside", [(ONE, [40, 40, 12], [54, 54, 26]), (SIX, [40, 40, 12], [54, 54, 26])],
                         ids=["one CLI", "several"])  # with one CLI the sign stands too
def test_the_words_begin_under_the_heading_or_after_the_sign(tmp_path, request, scenes, loose, inside):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, (VIEW, *scenes), listed)
    print(json.dumps(seen))
    for zoom in (100, 140):
        rows, offer, grouped = (seen[f"{name} {zoom}"] for name in ("loose", "offer", "group"))
        # Catches: an empty place where a sign would stand, a second line under the sign, an edge that holds at one zoom.
        assert near([rows["head"], rows["loose"]], [12, [loose]]), (zoom, rows)
        assert near([rows["view"], rows["more"], offer["folders"]], [[loose[:2]], [loose[0]], [loose[0]]]), (zoom, rows, offer)
        assert near([grouped[one] for one in ("inside", "loose", "names")], [[inside], [loose], [40]]), (zoom, grouped)
    assert near(*seen["switcher"]), seen["switcher"]                        # Catches: its «… n more» off the names
    assert seen["numbers"] == 0                                              # Catches: a number left anywhere


async def headed(person, _app) -> dict:
    """The list by CLI."""
    page, seen = person.page, {}
    await unfolded(person); assert (await command(page, "widths", {"bar": 240}))["ok"]
    keys = await page.eval("window.__ade.state().rows.filter((r) => !r.source).map((r) => r.key)")  # of one account
    await group(page, *keys[1:3], name="inside a CLI")
    assert (await command(page, "setting", {"name": "by_cli", "value": "on"}))["ok"]
    await until(page, "!!document.querySelector('#sessions .group-sign')", 5.0); await settle(0.4)
    await measured(person, "by", seen)
    return seen


def test_by_cli_only_the_sessions_of_a_group_are_a_step_in(tmp_path, request):
    """Catches: loose sessions a step to the right of their CLI's sign; a step that holds at one zoom."""
    seen = run_pair(tmp_path, request, SIX, headed)
    print(json.dumps(seen))
    for zoom in (100, 140):
        by = seen[f"by {zoom}"]                                              # the list by CLI
        assert near([by[one] for one in ("loose", "heads", "inside")], [[[32, 32]], [32], [[52, 52]]]), by
        assert near(sorted(by["names"]), [52] + [56] * (len(by["names"]) - 1)) and len(by["names"]) > 2, by  # the words of
        # the headings, and the one group's name, where its sessions begin
        assert near(by["more"], [32] * len(by["more"])) and near(by["lines"], [35]), by  # «… n more»; the thin line
    assert seen["numbers"] == 0


async def pinned_group(person, _app) -> dict:
    """A pinned group of a name too long, one of its sessions waiting, folded."""
    page = person.page
    await unfolded(person); assert (await command(page, "widths", {"bar": 280}))["ok"]
    keys = await pushed(page)                                                # the first one waits for the person
    await group(page, keys[0], keys[2], name="a made-up name that is longer than the bar", folded=True, pinned=True)
    await command(page, "select", {"session": keys[5]}); await settle(0.6); await person.shot("edges-pinned-group")
    return {**await page.eval(LINE), "dim": await page.eval(f"{ROLE}('dim')")}


def test_a_pinned_groups_line_has_the_pin_after_its_count(tmp_path, request):
    """Catches: a pin in the accent or over the count, words that push the name out, a pin that gives way to the name."""
    seen = run_pair(tmp_path, request, SIX, pinned_group)
    print(json.dumps(seen))
    (left, right), ends = seen["pin"], [seen[part] for part in ("name", "count", "pin", "dot")]
    assert seen["ink"] == seen["dim"] and abs(right - left - 12) < 0.1 and seen["cut"]
    assert all(a[1] <= b[0] + 0.1 for a, b in zip(ends, ends[1:])) and seen["need"] == [0, 0], seen

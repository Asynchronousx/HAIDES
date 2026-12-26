"""What a hide says before its second press (`js/hide_words`, `js/edit_all`, edit.css), in headless Chrome on the fake
app with the scene `hide_work`: seven sessions, three of them at work that a hide stops. Alone, and among the sessions
of five CLIs, where every row has a sign. At the owner's size (1920×1080, zoom 140, bar 240 px) and at 1440×900, zoom
100, bar 336 px.

E1. The trash of the head pressed once: a line of its own right under the head, over the row of the CLIs' signs, across
    the bar, in the palette's `red`: `press again: hide all 7, stops 3 at work`, or `again: hide all 7` with
    `stops 3 at work` under it. Whole at both sizes, with the signs and without, the robot's row open and closed. It
    begins where the names begin, or at the rows' edge where the words need that room. The head keeps every box it had,
    the list goes down by the line, and Esc takes it all back. A reader hears the whole sentence.
E2. The numbers are of the rows drawn, on one line or on its two (E1 looks at those): with a filter, with a session hidden, with a group folded (its sessions count).
    With none at work the first part stands alone. A session that begins no work meanwhile changes nothing.
E3. One row's trash and `d`: at work `again: stops it, hides it`, or a shorter true form, whole on the row's second line at
    both sizes; at rest `again to hide · esc cancel`, or a shorter one. The row keeps its height. Its own second line comes back.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_edit_hide_words.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_hide_all import ROW_CTL                             # a row's trash
from tests.e2e.test_edit_mode import PENCIL, to_list                         # the mode; the list's keys
from tests.e2e.test_quiet_colours import ROLE                                # a role variable as the page draws it
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.hide_work import ATTIC, CELLAR, KITCHEN, PORCH, ROOF, SHED  # its rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIZES = {"owner": (1920, 1080, 140, 240), "usual": (1440, 900, 100, 336)}    # window, zoom, bar
LINE = """(() => { const region = document.getElementById('sessions'), l = region.querySelector('.hide-all-line');
  const box = (e) => (r => [r.left, r.top, r.right, r.bottom].map((v) => Math.round(v * 10) / 10))(e.getBoundingClientRect());
  const drawn = (e) => e && e.getClientRects().length > 0, head = region.querySelector('.section-head'), cli = region.querySelector('.cli-row');
  const text = (e) => { const r = document.createRange(); r.selectNodeContents(e); return r; };
  const name = [...region.querySelectorAll('.row:not([data-key=agents]) .name, .group-line .group-name')].find(drawn), end = box(region)[2];
  return { words: drawn(l) ? [...l.children].map((e) => e.textContent) : null, box: drawn(l) ? box(l) : null,
    starts: drawn(l) ? [...l.children].map((e) => box(e)[0]) : null, colour: getComputedStyle(l).color,
    rows: [...l.children].map((e) => text(e).getClientRects().length), ends: [...l.children].map((e) => end - box(e)[2]),
    head: box(head), kids: [...head.querySelectorAll('*')].filter(drawn).filter((e) => !e.closest('svg'))
      .map((e) => [e.className, ...box(e), getComputedStyle(e).visibility]),
    cli: drawn(cli) ? box(cli) : null, name: name ? box(name)[0] : null, edge: box(region)[0],
    first: box(region.querySelector('.rows'))[1] }; })()"""                  # the line, the head, what is under them
ROW = """(key => { const el = document.querySelector(`#sessions .row[data-key="${key}"]`), w = el.querySelector('.where');
  const p = el.querySelector('.pending'), r = el.getBoundingClientRect();
  return { text: w.innerText.replace(/\\s+/g, ' ').trim(), pending: p.hidden ? '' : p.textContent, height: r.height,
    cut: p.scrollWidth > p.clientWidth || p.getBoundingClientRect().right > w.getBoundingClientRect().right + 0.5 }; })(%s)"""
SHOWN = "(k => { document.querySelector(`#sessions .row[data-key=\"${k}\"]`).scrollIntoView({ block: 'center' }); return 1; })(%s)"
TOLD = """(() => { window.__told = []; new MutationObserver(() => { const t = document.getElementById('told').textContent;
  if (t) window.__told.push(t); }).observe(document.getElementById('told'), { childList: true, characterData: true, subtree: true }); return 1; })()"""


async def sized(person, name: str) -> None:
    """The window, the zoom and the bar of a size."""
    page, (wide, high, zoom, bar) = person.page, SIZES[name]
    await page.viewport(wide, high); assert (await command(page, "zoom", {"percent": zoom}))["ok"]
    assert (await command(page, "widths", {"bar": bar}))["ok"]; await settle(0.8)


async def armed(person) -> dict:
    """The line at rest, after a press on the head's trash, and after Esc."""
    page = person.page
    rest = await page.eval(LINE); await press_head(person, ".hide-all"); await settle(0.4)
    once = await page.eval(LINE)
    await person.key("Escape"); await settle(0.4)
    return {"rest": rest, "once": once, "back": await page.eval(LINE)}


async def one_row(person, key: str, by_key: bool) -> list:
    """A row before, while its trash (or `d`) waits for a second press, and after Esc."""
    page = person.page
    await page.eval(SHOWN % json.dumps(key)); await settle(0.3); rest = await page.eval(ROW % json.dumps(key))
    if by_key:
        await command(page, "select", {"session": key}); await settle(0.5)
        await to_list(page); rest = await page.eval(ROW % json.dumps(key)); await person.key("d")
    else:
        x, y = await page.eval(ROW_CTL % json.dumps(key)); await (await person.front()).mouse(x, y)
    await settle(0.4); once = await page.eval(ROW % json.dumps(key))
    if key == KITCHEN and not by_key:
        await person.shot(f"hide-words-row-{person.size}")
    await person.key("Escape"); await settle(0.3)
    return [rest, once, await page.eval(ROW % json.dumps(key))]


async def looks(person, _app) -> dict:
    """E1 and E3 at both sizes."""
    page, seen = person.page, {}
    await unfolded(person); await until(page, "document.querySelectorAll('#sessions .row').length > 6", 15.0)
    seen["signs"] = await page.eval("document.querySelectorAll('#sessions .cli-sign').length > 0"); await page.eval(TOLD)
    seen["asks"] = await page.eval(f"{ROLE}('yellow')")             # a press that waits for its second
    seen["n"] = await page.eval("window.__ade.state().rows.length")
    seen["work"] = await page.eval("window.__ade.state().rows.filter((r) => ['alive', 'orange'].includes(r.tone) && r.actions.includes('stop')).length")
    for size in SIZES:
        person.size = f"{size}-{'signs' if seen['signs'] else 'plain'}"
        await sized(person, size); await page.eval(PENCIL); await settle(0.4)
        for row in (False, True):                                            # the robot's row
            assert (await command(page, "filter-clis", {"on": row}))["ok"]; await settle(0.5)
            await press_head(person, ".hide-all"); await settle(0.4)
            await person.shot(f"hide-words-all-{person.size}-{'robot' if row else 'closed'}")
            await person.key("Escape"); await settle(0.3)
            seen[f"{size} {row}"] = await armed(person)
        await command(page, "filter-clis", {"on": False}); await settle(0.4)
        seen[f"{size} rows"] = {f"{key} {by}": await one_row(person, key, by) for key in (KITCHEN, ATTIC, PORCH) for by in (False, True)}
        await page.eval(PENCIL); await settle(0.3)                           # the mode left
    seen["told"] = await page.eval("window.__told")
    return seen


@pytest.mark.parametrize("scenes", [("hide_work",), ("whole", "tests.fakes.clis.five_accounts", "hide_work")], ids=["one CLI", "signs"])
def test_what_the_second_press_does_is_said_whole_at_every_width(tmp_path, request, scenes):
    """E1 and E3; every value read, then judged."""
    seen = run_pair(tmp_path, request, scenes, looks)
    print(json.dumps(seen, ensure_ascii=False))
    n, work = seen["n"], seen["work"]
    assert seen["signs"] is True and ((n, work) == (7, 3) or len(scenes) > 1 and work >= 3)  # one CLI has them too
    one, two = f"press again: hide all {n}, stops {work} at work", [f"again: hide all {n}", f"stops {work} at work"]
    for size in SIZES:
        for robot in (False, True):
            case = seen[f"{size} {robot}"]; rest, once = case["rest"], case["once"]
            # Catches: words cut, left out or in two pieces at a width; in another colour; not where the names begin.
            assert once["words"] in ([one], two) and all(rows == 1 for rows in once["rows"]), (size, once)
            assert all(end >= 12 * (1.4 if size == "owner" else 1) - 0.6 for end in once["ends"]) and once["colour"] == seen["asks"]
            assert set(once["starts"]) in ({once["name"]}, {once["edge"] + 12 * (1.4 if size == "owner" else 1)}), (size, once)
            # Catches: a line in the head, under the robot's row, or over the list; a head that changes.
            assert once["box"][1] == once["head"][3] and once["head"] == rest["head"]
            assert [k for k in once["kids"] if "hide-all" not in k[0]] == [k for k in rest["kids"] if "hide-all" not in k[0]]
            assert [k[1:] for k in once["kids"]] == [k[1:] for k in rest["kids"]]
            assert robot is False or once["cli"][1] == once["box"][3]
            assert abs(once["first"] - rest["first"] - (once["box"][3] - once["box"][1])) < 0.6
            assert rest["words"] is case["back"]["words"] is None and case["back"]["first"] == rest["first"]
        for key, (rest, once, back) in seen[f"{size} rows"].items():
            # Catches: words cut, a row that grows, one at work that is stopped unsaid, a second line that stays away.
            assert once["cut"] is False and once["pending"] and once["height"] == rest["height"] and back == rest, (size, key, rest, once, back)
            assert ("stops" in once["pending"]) is (not key.startswith(PORCH)) and "again" in once["pending"], (size, key, once)
            assert once["pending"].startswith("d ") is key.endswith("True")
    assert any(f"hide all {n}" in said and f"stops {work} at work" in said and "esc" in said for said in seen["told"]), seen["told"]
    assert any("stops it, hides it" in said for said in seen["told"])        # Catches: a reader given the short form


MOVING = """import('./js/hide_words.js').then((m) => { const el = document.querySelector('#sessions .row[data-key="%s"]');
  const p = el.querySelector('.pending'), forms = m.rowForms({ session_id: 's', actions: ['open'], tone: 'alive' }, 'd');
  p.hidden = false; m.fitRow(el, forms); const r = p.getBoundingClientRect(), w = el.querySelector('.where').getBoundingClientRect();
  return { forms, said: p.textContent, cut: p.scrollWidth > p.clientWidth || r.right > w.right + 0.5 }; })"""


async def moving(person, _app) -> dict:
    """E3: the words of a row on its way to another account, at both sizes."""
    seen = {}; await unfolded(person); await until(person.page, "document.querySelectorAll('#sessions .row').length > 6", 15.0)
    for size in SIZES:
        await sized(person, size); seen[size] = await person.page.eval(MOVING % KITCHEN)
    return seen


def test_a_session_on_its_way_says_when_it_can_be_hidden(tmp_path, request):
    """Catches: a second press promised that is refused; its words cut in the narrow list."""
    for size, one in run_pair(tmp_path, request, ("hide_work",), moving).items():
        assert one["said"] in one["forms"] and one["cut"] is False and one["said"].startswith("on its way"), (size, one)
        assert one["forms"][0] == "on its way: hide it once it is there"


async def numbers(person, _app) -> dict:
    """E2."""
    page, seen = person.page, {}
    async def words() -> list:
        return ["press " * (one[0][:5] != "press") + ", ".join(one)] if (one := (await armed(person))["once"]["words"]) else one
    await unfolded(person); await until(page, "document.querySelectorAll('#sessions .row').length === 7", 15.0)
    await page.eval(PENCIL); await settle(0.4); seen["all"] = await words()
    await command(page, "filter", {"text": "attic"}); await settle(0.6); seen["one at work"] = await words()
    await command(page, "filter", {"text": "porch"}); await settle(0.6); seen["one at rest"] = await words()
    await command(page, "filter", {}); await settle(0.6)
    answer = await command(page, "group", {"session": KITCHEN, "with": ROOF}); assert answer["ok"], answer
    group = await page.eval("window.__ade.state().groups[0].id")
    assert (await command(page, "group-set", {"group": group, "folded": True}))["ok"]; await settle(0.6)
    seen["folded"] = [await page.eval("document.querySelectorAll('#sessions .row').length"), await words()]
    await press_head(person, ".hide-all"); await press_head(person, ".hide-all")  # the second press does it
    await until(page, "window.__ade.state().rows.length === 0", 15.0)
    for key in (PORCH, ROOF, SHED):
        entry = next(h for h in (await command(page, "history"))["result"] if h["session_id"].endswith(key[4:]))
        assert (await command(page, "restore", {"session_id": entry["session_id"]}))["ok"]
    await until(page, "window.__ade.state().rows.length === 3", 15.0); await settle(0.6); seen["none"] = await words()
    return seen


def test_the_numbers_are_of_the_rows_drawn_and_of_those_it_stops_at_work(tmp_path, request):
    """E2; every value read, then judged."""
    seen = run_pair(tmp_path, request, ("hide_work",), numbers)
    print(json.dumps(seen, ensure_ascii=False))
    # Catches: a session at rest, or one of another terminal, counted as at work.
    both = ["press again: hide all 7, stops 3 at work"]  # `words` joins the two lines of a narrow bar
    assert seen["all"] == both
    assert seen["one at work"] == ["press again: hide all 1, stops 1 at work"]
    assert seen["one at rest"] == ["press again: hide all 1"]                # Catches: «stops 0 at work»
    assert seen["folded"] == [5, both]  # Catches: a folded group left out
    assert seen["none"] == ["press again: hide all 3"]

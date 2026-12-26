"""A session row's second line (`js/row_line`, style.css), in headless Chrome at 1440×900 on the fake app (scene
`five_accounts`; folders and states written over the pushed ones). No session starts.

1. The folder begins where the name begins, the state ends where the dot does: in every row, whatever its folder is
   called, whether it has counts, and in a group too, at 100 and at 140 %, in the list by CLI, and in the box of
   Ctrl+Tab. The counts of lines stand right behind the folder.
2. The folder's name gives way first, down to seven characters (a shorter one is never cut); with room it is whole.
3. What has no room goes by whole parts: the counts, then the wait. A state's own words are cut last, with `…`; what a
   colon adds to them is said in a wide list. That a session ends with the window stands at the left, behind the folder,
   in its colour, and is the first to go: whole or not at all, so that its state ends under its dot like any other.
4. The words weigh what they ask: orange where it needs somebody, green where it is ready, readable in the four
   palettes on the ground, on the selected row's and on the box's marked entry's; the others have the folder's colour.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_row_second_line.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.switcher_page import chord, opened                            # the box of Ctrl+Tab

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "tests.fakes.clis.five_accounts")                         # rows that work, wait, stand still
PALETTES = ("haides-light", "dark", "light", "haides")                       # the four built in; the usual one last
LONG = "a-worktree-with-a-long-name"                                         # as a worktree's folder is named
ORANGE, ASLEEP, AWAY = "needs approval", "asleep: a click wakes it", "waiting for your first prompt"
WAITS = {"orange": True, "tone": "orange", "waited": "12m"}                  # what a row that calls carries
NOT = {"orange": False, "tone": "alive", "waited": ""}                       # any other
ROWS = ({"folder": LONG, "words": ORANGE, **WAITS, "counts": {"added": 12, "removed": 3}},
        {"folder": LONG, "words": "working", **NOT, "counts": {"added": 1202, "removed": 0}},  # the same, with counts
        {"folder": "ui", "words": ORANGE, **WAITS, "counts": None},
        {"folder": "books", "words": "ready", **NOT, "tone": "ready", "counts": {"added": 1, "removed": 0}},
        {"folder": LONG, "words": "", **NOT, "counts": None}, {"folder": "guide", "words": ASLEEP, **NOT, "counts": None},
        {"folder": LONG, "words": AWAY, **NOT, "counts": None})              # every kind of line
ENDS = "ends with the window"                                                # as the backend adds it to a state's words
KEPT_BY_NOTHING = ({"folder": "shop", "words": f"working · {ENDS}", **NOT, "counts": None},
                   {"folder": "shop", "words": f"{ORANGE} · {ENDS}", **WAITS, "counts": None},
                   {"folder": "shop", "words": ENDS, **NOT, "tone": "dim", "counts": {"added": 3, "removed": 1}},
                   {"folder": LONG, "words": f"ready · {ENDS}", **NOT, "tone": "ready", "counts": None})
WRITE = """(async (rows) => { const { getState, setState } = await import('./js/store.js'), s = getState();
  setState({...s, rows: s.rows.map((r, i) => ({...r, counts_seen: false, ...(rows[i] || {folder: 'books'})}))}); return 1; })"""
LINES = """((sel) => { const x = document.createElement('canvas').getContext('2d', { willReadFrequently: true });
  const light = (c) => { x.clearRect(0, 0, 1, 1); x.fillStyle = c; x.fillRect(0, 0, 1, 1);
    const [R, G, B] = [...x.getImageData(0, 0, 1, 1).data].map((v) => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
    return 0.2126 * R + 0.7152 * G + 0.0722 * B; };
  const ground = (e) => { for (let n = e; n; n = n.parentElement) { const c = getComputedStyle(n).backgroundColor;
    if (!/, 0\\)$|transparent/.test(c)) return c; } };
  const reads = (e) => { const [a, b] = [light(getComputedStyle(e).color), light(ground(e))].sort((m, n) => n - m);
    return Math.round((a + 0.05) / (b + 0.05) * 100) / 100; };
  return [...document.querySelectorAll(sel)].filter((r) => r.dataset.key).slice(0, 7).map((r) => {
    const at = (q) => r.querySelector(q), box = (q) => at(q).getBoundingClientRect(), cut = (e) => e.scrollWidth > e.clientWidth;
    const line = box('.where-state'), seen = (q) => { const e = at(q); if (!e || !e.textContent) return false;
      const b = e.getBoundingClientRect(); return b.width > 0 && b.top < line.bottom - 1; };
    const text = document.createRange(); text.selectNodeContents(at('.where-folder')); const folder = at('.where-folder').textContent;
    return { folder, short: cut(at('.where-folder')), room: box('.where-folder').width * folder.length / text.getBoundingClientRect().width,
      left: box('.where-folder').left - box('.name').left, right: line.right - box('.dot').right, wide: line.width,
      words: seen('.words') ? at('.words').textContent : '', cut: cut(at('.words')), more: seen('.words-more') ? at('.words-more').textContent : '',
      ends: seen('.where-ends') ? at('.where-ends').textContent : '', whole: !cut(at('.where-ends')),
      same: getComputedStyle(at('.where-ends')).color === getComputedStyle(at('.where-folder')).color,
      waited: seen('.waited') ? at('.waited').textContent : '', counts: seen('.counts') ? at('.counts').textContent : '',
      behind: seen('.counts') ? box('.counts').left - box('.where-folder').right : 0, meet: line.left - box('.where-place').right,
      quiet: getComputedStyle(at('.words')).color === getComputedStyle(at('.where-folder')).color, reads: reads(at('.words')),
      grouped: r.classList.contains('in-group'), selected: r.classList.contains('selected'), high: r.getBoundingClientRect().height }; }); })"""  # each line, as seen


async def checks(person, _app) -> dict:
    """The list at two sizes and four widths; a group; by CLI; the box; the four palettes."""
    page, seen = person.page, {}
    await unfolded(person)

    async def look(name: str, where: str = "#sessions .row", rows=ROWS) -> None:
        for _ in range(8):                                                   # a push of the app writes its own rows again
            await page.eval(f"{WRITE}({json.dumps(rows)})"); await settle(0.25)
            seen[name] = await page.eval(f"{LINES}({json.dumps(where)})")
            seen[name] = seen[name][:len(rows)]
            if [(one["folder"], bool(one["words"])) for one in seen[name]] == [(one["folder"], one["words"] not in ("", ENDS)) for one in rows]:
                break                                                        # as written
        await person.shot(f"second-line-{name}")

    for width in (240, 270, 360, 560):
        assert (await command(page, "widths", {"bar": width}))["ok"]; await settle(0.5); await look(f"100@{width}")
        await look(f"ends@{width}", rows=KEPT_BY_NOTHING)
    assert (await command(page, "zoom", {"percent": 140}))["ok"]
    assert (await command(page, "widths", {"bar": 291}))["ok"]; await settle(0.6); await look("140@291")
    keys = await page.eval("[...document.querySelectorAll('#sessions .row')].map((r) => r.dataset.key).filter(Boolean)")
    assert (await command(page, "group", {"session": keys[0], "with": keys[2]}))["ok"]; await settle(0.5)  # a group
    await look("group")
    assert (await command(page, "setting", {"name": "sessions", "value": "by_cli"}))["ok"]; await settle(0.5)
    await look("by CLI")
    green = [{**one, "words": "ready", **NOT, "tone": "ready"} for one in ROWS]  # each on its ground
    for palette in PALETTES:
        assert (await command(page, "palette", {"name": palette}))["ok"]; await settle(0.4); await look(f"ready {palette}", rows=green)
        await chord(page); await opened(page); await look(f"ready box {palette}", "#app > .switcher .switch-entry", green)
        await person.key("Escape"); await settle(0.3)
    await chord(page); await opened(page); await look("box", "#app > .switcher .switch-entry"); await person.key("Escape")
    third = await page.eval("document.querySelectorAll('#sessions .row')[2].dataset.key")
    assert (await command(page, "select", {"session": third}))["ok"]; await settle(0.6)
    for palette in PALETTES:                                                 # and on the selected row's
        assert (await command(page, "palette", {"name": palette}))["ok"]; await settle(0.4); await look(f"selected {palette}", rows=green)
    return seen


def test_the_state_stands_under_its_dot(tmp_path, request):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, SCENES, checks)
    print(json.dumps(seen, ensure_ascii=False))
    assert any(one["grouped"] for one in seen["group"]) and not all(one["grouped"] for one in seen["group"])  # both
    ending = {name: seen.pop(name) for name in [*seen] if name.startswith("ends@")}
    for case, lines in ending.items():                                       # those that nothing keeps
        # Catches: a state that its end pushes from under its dot, or that gives it its colour; an end that is cut.
        assert [one["words"] for one in lines] == ["working", ORANGE, "", "ready"], (case, lines)
        assert all(abs(one["right"]) < 0.5 and one["whole"] and one["same"] and not one["cut"] for one in lines), (case, lines)
        assert all(one["ends"] in ("", f" · {ENDS}") for one in lines), (case, lines)
    assert all(one["ends"] for one in ending["ends@560"]) and ending["ends@560"][0]["folder"] == "shop", ending  # with room: said
    assert not any(one["ends"] and one["words"] == ORANGE and not one["waited"] for lines in ending.values() for one in lines), ending
    assert not ending["ends@240"][1]["ends"] and ending["ends@360"][1]["waited"] == " · 12m", ending  # it is the first to go
    for case, lines in seen.items():
        assert [one["folder"] for one in lines] == [one["folder"] for one in ROWS], (case, lines)  # was seen
        assert len({round(one["high"], 1) for one in lines}) == 1, (case, lines)  # Catches: a line that broke in two
        for one in lines:
            # Catches: a state that hangs on its folder's length, on counts or on a group's step: it ends under its dot.
            assert abs(one["left"]) < 0.5 and abs(one["right"]) < 0.5, (case, one)
            assert one["meet"] > 8 and (not one["counts"] or 7 < one["behind"] < 14), (case, one)  # the counts tell of the folder
            assert not one["short"] or one["folder"] == LONG, (case, one)    # Catches: a short name cut
            assert not one["cut"] or not (one["more"] or one["waited"] or one["counts"]), (case, one)  # its words go last
            assert not one["waited"] or one["words"] == ORANGE, (case, one)  # Catches: a wait without its state
            assert one["quiet"] == (one["words"] not in (ORANGE, "ready")), (case, one)  # the weight of what it asks
            assert not one["words"] or one["reads"] >= 4.5, (case, one)
            # Catches: words cut, or a wait or counts left out, while the folder could still give way.
            tight = one["room"] < 8.5 or not one["short"]                    # at its least, or whole and short
            assert tight or (not one["cut"] and bool(one["waited"]) == (one["words"] == ORANGE)), (case, one)
    assert all(sum(one["selected"] for one in seen[f"selected {name}"]) == 1 for name in PALETTES), seen
    narrow, wide, owner = seen["100@240"], seen["100@560"], seen["140@291"]
    assert not any(one["cut"] for one in wide) and [one["short"] for one in wide] == [True] + [False] * 5 + [True], wide  # two have more to say
    assert [one["counts"] for one in wide][:4] == ["+12,-3", "+1202", "", "+1"], wide
    assert [one["more"] for one in wide] == [""] * 5 + [ASLEEP[6:], ""], wide  # with room: what to do as well
    assert not any(one["more"] for one in [*narrow, *owner]), (narrow, owner)  # else never on some rows alone
    assert owner[0]["waited"] == owner[2]["waited"] == " · 12m", owner       # Catches: a wait lost at the usual width
    assert owner[4]["room"] > 24, owner                                      # Catches: a row at rest cut for a state it has not
    assert [one["counts"] for one in owner][:2] == ["", "+1202"], owner      # no room beside a call and its wait
    assert any(one["cut"] and one["words"] == AWAY for one in narrow), narrow  # too long for the least list: cut

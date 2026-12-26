"""The small picture beside «Sessions» in Settings (`js/settings_picture`), in headless Chrome on the fake app.

Each of the four choices is made by a press, at 100 and at 140 %, and the picture is read at once: the signs of the CLIs
there are, headings with a session under each, the numbers as the list writes them, the names alone. With five CLIs and
with one. The box is as tall for each choice and the row under it stays where it is; every mark is on the middle of its
bar; nothing in it moves by itself; its colours are the palette's own, in all four; a reader passes it by.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_settings_picture.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.settings_page import click, into_view                         # a real press on an element; in sight
from tests.e2e.test_edit_mode import to_list                                 # the keys to the list
from tests.e2e.test_row_hover import PALETTES, VARS, channels, hexed         # the four palettes, their colours
from tests.e2e.test_sessions_looks import LOOKS, SCENES                      # the choices; five CLIs, one
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
RADIO = "#panel [aria-label='Sessions'] [role=radio]"                        # the four choices
PICTURE = """(() => { const el = document.querySelector('.settings-picture'), box = (e) => e.getBoundingClientRect(), r = box(el);
  const mid = (e) => (box(e).top + box(e).bottom) / 2, ink = (e, what) => getComputedStyle(e)[what];
  const lines = [...el.children].map((one) => [...one.children].map((e) => e.dataset.icon || (e.matches('.picture-name') ? 'name'
    : e.querySelector('path') ? 'sign' : e.textContent)));
  const names = [...el.querySelectorAll('.picture-name')], marks = [...el.querySelectorAll('.cli-sign, .icon')];
  const all = [...el.nextElementSibling.querySelectorAll('[role=radio]')].map(box), first = all[0], row = el.parentElement;
  return { lines, tall: r.height, wide: r.width, next: box(row.parentElement.nextElementSibling).top - box(row).top,
    right: Math.min(...all.map((one) => one.left)) - r.right, top: first.top - r.top,
    off: marks.map((e) => mid(e) - mid(e.parentElement.querySelector('.picture-name'))), from: names.map((e) => box(e).left - r.left),
    within: el.scrollWidth <= el.clientWidth && el.scrollHeight <= el.clientHeight, muted: el.ariaHidden,
    moves: el.getAnimations({ subtree: true }).length, bar: ink(names[0], 'backgroundColor'),
    mark: marks[0] ? ink(marks[0], 'color') : null, paths: [...el.querySelectorAll('.cli-sign .cells-rest path')].map((e) => e.getAttribute('d')) }; })()"""


async def each(person, _app) -> dict:
    """Every choice at both sizes, then every palette."""
    page, seen = person.page, {}
    await unfolded(person); await settle(0.4)
    await to_list(page); await person.key(","); await until(page, "!!document.querySelector('.panel-settings')")
    for zoom in (100, 140):
        assert (await command(page, "zoom", {"percent": zoom}))["ok"]; await settle(0.5)
        await into_view(page, RADIO, "logo")
        for look, word in LOOKS.items():
            await click(person, RADIO, word)
            await until(page, f"document.querySelector(\"{RADIO}.chosen\").textContent === '{word}'")
            seen[f"{look} {zoom}"] = await page.eval(PICTURE); await person.shot(f"picture-{look}-{zoom}")
    await click(person, RADIO, "logo"); await settle(0.3)
    for palette in PALETTES:
        assert (await command(page, "palette", {"name": palette}))["ok"]; await settle(0.5)
        seen[palette] = {**await page.eval(PICTURE), "vars": await page.eval(VARS)}; await person.shot(f"picture-in-{palette}")
    return seen


@pytest.mark.parametrize("scene", list(SCENES))
def test_the_picture_is_the_list_as_chosen(tmp_path, request, scene):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, SCENES[scene], each)
    print(json.dumps(seen, ensure_ascii=False))
    heads = [["chevron-down", "sign", "name"], ["name"]] * (2 if scene == "five" else 1)  # a CLI, its session
    want = {"logo": [["sign", "name"]] * 2, "by_cli": heads, "numbers": [["1.", "name"], ["2.", "name"]], "off": [["name"]] * 2}
    for look in LOOKS:
        for zoom in (100, 140):
            one, usual = seen[f"{look} {zoom}"], seen[f"logo {zoom}"]
            assert one["lines"] == want[look], (look, zoom, one["lines"])    # Catches: a picture of another choice
            # Catches: a box that grows with the choice, a row under it that moves, one wider than its room or cut.
            assert (one["tall"], one["wide"], one["next"]) == (usual["tall"], usual["wide"], usual["next"]) and one["within"], (look, zoom)
            # Catches: it is under its choice again (it stands beside it, 12 px before it), or not on the same line.
            assert abs(one["wide"] / zoom - 1.44) < 0.05 and abs(one["top"]) <= 1, (look, zoom, one["wide"], one["top"])
            assert 11 <= one["right"] * 100 / zoom <= (13 if zoom == 100 else 99), (look, zoom, one["right"])  # two lines at 140
            assert all(abs(off) <= 0.5 for off in one["off"]), (look, zoom, one["off"])  # Catches: a sign off its bar
            assert one["moves"] == 0 and one["muted"] == "true", (look, zoom)
    name, under = seen["by_cli 100"]["from"][:2]                             # Catches: a session under the CLI's word
    assert round(name - under) == 22, (name, under)                          # it is under the sign, 14 px and 8 before it
    first, second = seen["logo 100"]["paths"]                                # Catches: two CLIs drawn as one, one as two
    assert (first != second) == (scene == "five")
    for palette in PALETTES:                                                 # Catches: a colour that is not the palette's
        one = seen[palette]
        assert hexed(channels(one["mark"])) == one["vars"]["--dim"], palette
    assert len({seen[palette]["bar"] for palette in PALETTES}) == len(PALETTES)  # each palette's own line

"""The four choices of «Sessions» in Settings, in headless Chrome on the fake app: `logo`, `by CLI`, `numbers`, `off`; the
rule itself is `ade/model/settings`' and `js/sources`'.

Each is chosen by a press in Settings, then the list is read with a bar of 240 and of 336 px, at 100 and at 140 %: one
list with each row's sign; headings, with no mark on a row; one list with each row's number, in the sign's place, which
counts what is drawn; neither. With thirty sessions of five CLIs and with those of one account. No choice leaves the bar
wider than it is, moves a dot, or puts a mark off the middle of its row.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_sessions_looks.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.settings_page import click                                    # a real press on an element
from tests.e2e.test_edit_mode import to_list                                 # the keys to the list
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = {"five": ("whole", "tests.fakes.clis.five_accounts"), "one": ("whole",)}  # of five CLIs; of one account
LOOKS = {"logo": "logo", "by_cli": "by CLI", "numbers": "numbers", "off": "off"}  # as kept; as Settings says it
SIZES = [(bar, zoom) for zoom in (100, 140) for bar in (240, 336)]           # the narrowest bar, and a roomy one
LIST = """(() => { const region = document.querySelector('#sessions'), box = (e) => e.getBoundingClientRect();
  const rows = [...region.querySelectorAll('.row[data-key]')].map((e) => { const mark = [...e.querySelectorAll('.cli-sign')].find((s) => s.getClientRects().length);
    const row = box(e), at = mark && box(mark); return { key: e.dataset.key, mark: !mark ? null : mark.classList.contains('number') ? mark.textContent : 'sign',
      off: mark ? Math.abs((at.top + at.bottom - row.top - row.bottom) / 2) : 0, left: mark ? at.left - row.left : null, whole: !mark || mark.scrollWidth <= mark.clientWidth + 1,
      name: box(e.querySelector('.name')).left - row.left, dot: row.right - box(e.querySelector('.dot')).right }; });
  return { rows, heads: region.querySelectorAll('.group-line .group-sign').length, wide: region.scrollWidth <= region.clientWidth + 1 }; })()"""


async def each(person, _app) -> dict:
    """Every choice, by a press in Settings, then every size."""
    page, seen = person.page, {}
    await unfolded(person); await settle(0.5)
    for look, word in LOOKS.items():
        await to_list(page); await person.key(","); await until(page, "!!document.querySelector('.panel-settings')")
        await click(person, "#panel [aria-label='Sessions'] [role=radio]", word)
        await until(page, f"window.__ade.state().settings.values.sessions === '{look}'"); await settle(0.4)
        await person.shot(f"looks-settings-{look}"); await person.key("Escape")
        for bar, zoom in SIZES:
            await command(page, "zoom", {"percent": zoom}); await command(page, "widths", {"bar": bar}); await settle(0.6)
            seen[f"{look} {bar} {zoom}"] = await page.eval(LIST); await person.shot(f"looks-{look}-{bar}-{zoom}")
        await command(page, "zoom", {"percent": 100}); await command(page, "widths", {"bar": 336}); await settle(0.4)
    return seen


@pytest.mark.parametrize("scene", list(SCENES))
def test_each_choice_draws_its_own_list_in_every_size(tmp_path, request, scene):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, SCENES[scene], each)
    print(json.dumps(seen, ensure_ascii=False))
    for case, drawn in seen.items():
        look, zoom = case.split()[0], int(case.split()[2]) / 100
        rows, marks = drawn["rows"], [one["mark"] for one in drawn["rows"]]
        want = {"logo": ["sign"] * len(rows), "numbers": [f"{n}." for n in range(1, len(rows) + 1)]}.get(look, [None] * len(rows))
        assert len(rows) > 2 and marks == want, (case, marks)                # Catches: a choice that draws another one's list
        # Catches: headings left behind by the choice before; «by CLI» that changes nothing with one CLI.
        assert (drawn["heads"] > 0) == (look == "by_cli"), (case, drawn["heads"])
        assert drawn["wide"] and all(one["whole"] for one in rows), case     # Catches: a number cut, a bar pushed wider
        assert all(one["off"] <= 0.5 * zoom for one in rows), (case, [one["off"] for one in rows])  # in the middle
        assert {round(one["dot"] / zoom) for one in rows} == {round(rows[0]["dot"] / zoom)}, case

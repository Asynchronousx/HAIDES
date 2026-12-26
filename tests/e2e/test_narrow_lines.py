"""The line over the session and the key menu in a narrow window, 680 px wide at 100 %, 900 and 1100 px at 140 %, the
selected session on an account with a long name of a second CLI, in headless Chrome on the fake app with sessions of
five CLIs. Every part is inside its line and on top where it is drawn, no two of them meet, and the controls at the
right end keep their size; the Diff's numbers, the session's name and the account's words are what gives way, the name
keeps 12 letters or all it has. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_narrow_lines.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.lead_page import allows                                       # the leading sign, off until allowed
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIX = ("whole", "tests.fakes.clis.five_accounts")                            # the scenes, in this order
PARTS = """((line, list) => { const box = document.querySelector(line).getBoundingClientRect();
  return [...document.querySelectorAll(list)].filter((e) => e.getClientRects().length && e.getBoundingClientRect().width)
    .map((e) => { const r = e.getBoundingClientRect(), top = document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2);
      return {name: e.getAttribute('aria-label') || e.id || e.className, left: r.left, right: r.right, top: r.top,
        bottom: r.bottom, inside: r.left >= box.left - 0.5 && r.right <= Math.min(box.right, innerWidth) + 0.5
          && r.bottom <= innerHeight + 0.5, seen: !!top && (e.contains(top) || top.contains(e))}; }); })"""
LINE = f"{PARTS}('#tabs', '#tabs > .ctl, #tab-row > .tab, .tab-pages, #whose, #marks, #controls > .ctl')"
MENU = f"{PARTS}('#keymenu', '.menu-keys > .ctl, .menu-right > .ctl')"
NAME = """(() => { const e = document.querySelector('#tabs .tab-session .tab-text');
  const n = e.textContent.length;
  return [Math.min(n, n * (e.clientWidth + 1) / e.scrollWidth), Math.min(n, 12)]; })()"""  # letters seen; the least
FORMS = """new Promise((done) => { const seen = new Set(), step = (left) => { seen.add(document.getElementById('whose')?.className);
  if (left) requestAnimationFrame(() => step(left - 1)); else done([...seen]); }; step(12); })"""  # over twelve frames
LONG = """(async () => { const { getState, setState } = await import('./js/store.js'), real = getState();
  setState({...real, sources: real.sources.map((s) => s.account ? {...s, account: 'the accounts of a big company',
    label: 'the accounts of a big company'} : s)}); return 1; })()"""        # every account's name a long one


def meet(parts: list) -> list:
    """The pairs of parts that overlap by more than half a pixel."""
    return [(a["name"], b["name"]) for i, a in enumerate(parts) for b in parts[i + 1:]
            if min(a["right"], b["right"]) - max(a["left"], b["left"]) > 0.5
            and min(a["bottom"], b["bottom"]) - max(a["top"], b["top"]) > 0.5]


def test_nothing_is_pushed_out_or_covered_in_a_narrow_window(tmp_path, request):
    """Both widths, the line and the menu, with the list and without."""
    async def checks(person, _app) -> dict:
        page, seen = person.page, {}; seen["letters"] = letters = {}
        await allows(page); await unfolded(person, "claude@work/00000004")       # the line with all it can hold
        for width, percent in ((680, 100), (900, 140), (1100, 140)):
            for bar in (True, False):
                await command(page, "zoom", {"percent": percent})
                await page.viewport(width, 860); await command(page, "wing", {"wing": "bar", "shown": bar})
                await settle(0.8); await page.eval(LONG); await settle(0.3)
                if bar and await page.eval("document.getElementById('bar').hidden"):
                    await page.eval("(document.querySelector('#tabs > .ctl').click(), 1)")  # narrow: asked for here
                    await until(page, "!document.getElementById('bar').hidden"); await page.eval(LONG); await settle(0.3)
                name = f"{width}-{'list' if bar else 'no-list'}"
                await page.eval("(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'list'})), 1)"); await settle(0.2)
                seen[name] = {"line": await page.eval(LINE), "menu": await page.eval(MENU)}
                letters[name] = await page.eval(NAME)
                forms = await page.eval(FORMS)                               # Catches: two forms that follow each other
                assert len(forms) == 1, (name, forms)                        # for ever, each measured under the other
                await person.shot(f"narrow-{name}")
        return seen
    seen = run_pair(tmp_path, request, SIX, checks)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a session's name cut to a few letters by the account's words, a menu's word or a mark beside it.
    assert all(shown >= least for shown, least in seen.pop("letters").values()), "the name keeps fewer than 12 letters"
    for name, lines in seen.items():
        assert {"Help: what each part does", "Session alone"} <= {p["name"] for p in lines["line"]}, (name, lines["line"])
        for line, parts in lines.items():
            # Catches: a control pushed over the window's edge, one under another, or words drawn over a control.
            assert parts and not [p for p in parts if not p["inside"] or not p["seen"]] and not meet(parts), (name, line, parts, meet(parts))

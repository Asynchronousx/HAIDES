"""The history with the hidden sessions of several CLIs (`js/panel_history`, `js/history_row`, `js/cli_signs`), in headless
Chrome at 1440×900 on the fake app. The sessions of the scenes are hidden first. The panel with one CLI:
`test_history_page.py`. No session starts.

K1. Four hidden, of Claude Code's two accounts, of Codex and of one nobody drew a sign for: each row has its CLI's sign,
    14 px in a column of its own, before the name, the second line under the name. The row of signs under the head has
    one for each of those three CLIs, all lit. One pressed: its rows leave, «forget all» goes; pressed again, both are back. On the
    last one lit every one is. ↓ and ↵ go over the rows listed only, by the keys too. Opened again, every one is lit.
K2. «Sessions» off, which is the list's: every hidden session keeps its CLI's sign.
K3. Two accounts of one CLI, or one: no row of signs, each session with its CLI's sign, with «Sessions» off too.
K4. Two CLIs that nobody drew a sign for share one in the row, which is in the panel's middle; the sessions have letters.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_history_clis.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.settings_page import click                                    # a real press on an element
from tests.e2e.test_edit_mode import SENT, TAKE, to_list                     # every command sent; the list's keys
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
STOPS = "tests.fakes.clis.stopping"                                          # a session of the usual account can be hidden
SIX, TWO = ("whole", "tests.fakes.clis.five_accounts", STOPS), ("tests.fakes.clis.two_accounts", STOPS)  # the scenes
FOUR = ("0000000d", "claude@work/00000006", "codex/00000007", "your-cli/00000005")  # one of each of four accounts
DRAWN = """(() => { const p = document.querySelector('.panel-history'); if (!p) return null; const row = p.querySelector('.history-signs');
  const left = (e) => { const r = document.createRange(); r.selectNodeContents(e); return Math.round(r.getBoundingClientRect().left); };
  return { rows: [...p.querySelectorAll('.history-row')].map((r) => { const s = r.querySelector('.cli-sign'), n = r.querySelector('.name'),
      b = s && s.getBoundingClientRect(); return { name: n.textContent, sign: s ? (s.querySelector('path') ? 'line' : s.textContent) : null,
      size: b ? [b.width, b.right <= left(n)] : null, under: r.querySelector('.history-sub').getBoundingClientRect().left - n.getBoundingClientRect().left,
      said: r.ariaLabel, chosen: r.classList.contains('chosen') }; }),
    signs: row.hidden ? null : [...row.querySelectorAll('.cli-tog')].map((e) => [e.dataset.source, e.ariaPressed,
      e.querySelector('.cli-tog-name')?.textContent ?? '']),
    all: p.querySelector('.history-forget-all').getClientRects().length > 0,
    keys: document.activeElement.dataset.source ?? document.activeElement.className }; })()"""  # the panel, as drawn


def sign(source: str) -> str:
    """The selector of an account's sign in the panel."""
    return f'.panel-history .cli-tog[data-source="{source}"]'


async def opened(person) -> dict:
    """The history opened by its key, from the list."""
    await to_list(person.page); await person.key("h")
    await until(person.page, "!!document.querySelector('.panel-history .history-row')", 5.0); await settle(0.4)
    return await person.page.eval(DRAWN)


async def hide(page, *keys: str) -> None:
    """These sessions hidden."""
    for key in keys:
        answer = await command(page, "hide", {"session": key}); assert answer["ok"], answer
    await settle(0.8)


async def press(person, source: str) -> dict:
    """A sign pressed; the panel then."""
    await click(person, sign(source)); await settle(0.3)
    return await person.page.eval(DRAWN)


async def of_four(person, _app) -> dict:
    """K1 and K2."""
    page, seen = person.page, {}
    await unfolded(person); await hide(page, *FOUR)
    seen["open"] = await opened(person); await person.shot("history-clis-01")
    seen["codex"] = await press(person, "codex"); await person.shot("history-clis-02-codex-out")
    seen["back"] = await press(person, "codex")
    for source in ("", "codex"):
        seen["alone"] = await press(person, source)
    seen["every"] = await press(person, "your-cli")
    await press(person, "your-cli"); await page.eval("document.querySelector('.panel-history .cli-tog').focus()")
    await person.key("ArrowRight"); await person.key(" "); await settle(0.3); seen["keyed"] = await page.eval(DRAWN)
    await person.key("Escape"); await settle(0.2); seen["esc"] = await page.eval(DRAWN)
    await person.key("ArrowDown"); await settle(0.2); seen["down"] = await page.eval(DRAWN)
    await person.key("Escape"); await settle(0.4); seen["again"] = await opened(person)
    await person.key("Escape")
    answer = await command(page, "setting", {"name": "cli_icon", "value": "off"}); assert answer["ok"], answer
    await settle(0.4); seen["off"] = await opened(person); await person.key("Escape")
    return seen


def test_the_history_has_the_signs_of_its_clis_and_leaves_one_out(tmp_path, request):
    """Each value printed before any is judged."""
    seen = run_pair(tmp_path, request, SIX, of_four)
    print(json.dumps(seen, ensure_ascii=False))
    whole = seen["open"]
    by = {one["name"]: one for one in whole["rows"]}
    assert len(whole["rows"]) == 4 and by["shorter names for the filters"]["sign"] == "Y"
    assert sorted(one["sign"] for one in whole["rows"]) == ["Y", "line", "line", "line"]
    # Catches: a sign over the name, of another size, a second line that starts under the sign.
    assert all(one["size"] == [14, True] and abs(one["under"]) < 1 for one in whole["rows"])
    assert ", Codex," in by["why is the first page so slow on a phone"]["said"]  # Catches: a sign no reader hears
    assert whole["signs"] == [["", "true", ""], ["codex", "true", ""], ["your-cli", "true", ""]] and whole["all"]
    # Catches: «forget all» that would forget those not drawn; a sign that leaves nothing out.
    assert len(seen["codex"]["rows"]) == 3 and not seen["codex"]["all"] and "codex" not in seen["codex"]["keys"]
    assert seen["back"]["rows"] == whole["rows"] and seen["back"]["all"]
    assert [one["name"] for one in seen["alone"]["rows"]] == ["shorter names for the filters"]
    assert len(seen["every"]["rows"]) == 4 and all(on == "true" for _, on, _ in seen["every"]["signs"])
    # Catches: keys that restore a session while a sign has them, a highlight on a row not drawn.
    assert seen["keyed"]["keys"] == "codex" and len(seen["keyed"]["rows"]) == 2
    assert "history-list" in seen["esc"]["keys"] and [one["chosen"] for one in seen["down"]["rows"]] == [False, True]
    assert seen["again"]["signs"] == whole["signs"] and len(seen["again"]["rows"]) == 4  # Catches: a choice kept
    assert seen["off"]["rows"] == whole["rows"] and seen["off"]["signs"] == whole["signs"]  # Catches: the list's choice kept here


async def of_one_cli(person, _app) -> dict:
    """K3: one account, then two."""
    page, seen = person.page, {}
    await unfolded(person); await page.eval(SENT); await page.eval(TAKE)
    first = await page.eval("window.__ade.state().rows.filter((r) => !r.source).map((r) => r.key)")
    await hide(page, first[-1]); seen["one"] = await opened(person); await person.key("Escape")
    await hide(page, "claude@work/00000006"); seen["two"] = await opened(person); await person.key("Escape")
    assert (await command(page, "setting", {"name": "sessions", "value": "off"}))["ok"]; await settle(0.4)
    seen["off"] = await opened(person); await person.shot("history-clis-03-one-cli-off"); await person.key("Escape")
    return seen


def test_two_accounts_of_one_cli_need_no_row(tmp_path, request):
    """Catches: a row of one sign that could leave out everything; a session without its CLI's sign."""
    seen = run_pair(tmp_path, request, TWO, of_one_cli)
    print(json.dumps(seen, ensure_ascii=False))
    assert seen["one"]["signs"] is None and [one["sign"] for one in seen["one"]["rows"]] == ["line"]
    assert seen["two"]["signs"] is None and len(seen["two"]["rows"]) == 2
    assert [one["sign"] for one in seen["two"]["rows"]] == ["line", "line"] and seen["off"] == seen["two"]


async def of_two_letters(person, _app) -> dict:
    """K4: hidden sessions of Codex and of two CLIs with no drawing; their sign pressed, twice."""
    page, seen = person.page, {}
    await unfolded(person); await hide(page, "codex/00000007", "your-cli/00000005", "my-cli/00000020")
    seen["open"] = await opened(person); await person.shot("history-clis-04-others")
    seen["mid"] = await page.eval("""(() => { const at = [...document.querySelectorAll('.history-signs .cli-tog')].map((e) => e.getBoundingClientRect());
      const box = document.querySelector('.panel-history').getBoundingClientRect(); return (at[0].left + at.at(-1).right - box.left - box.right) / 2; })()""")
    seen["out"] = await press(person, ":others"); seen["back"] = await press(person, ":others")
    return seen


def test_two_clis_with_no_drawing_share_one_sign_in_the_history(tmp_path, request):
    """Catches: a press that leaves out one of the two, a row on the panel's left, a letter lost on a session."""
    seen = run_pair(tmp_path, request, ("whole", "tests.fakes.clis.two_unsigned", STOPS), of_two_letters)
    print(json.dumps(seen, ensure_ascii=False))
    assert seen["open"]["signs"] == [["codex", "true", ""], [":others", "true", ""]] and abs(seen["mid"]) <= 1
    assert sorted(one["sign"] for one in seen["open"]["rows"]) == ["M", "Y", "line"]
    assert [one["sign"] for one in seen["out"]["rows"]] == ["line"] and seen["out"]["signs"][1][1] == "false"
    assert len(seen["back"]["rows"]) == 3

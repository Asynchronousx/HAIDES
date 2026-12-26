"""The page draws what a coding CLI offers and nothing else, in headless Chrome at 1440x900 on the fake app.

- scenes `bring`, `account_log`, `few_abilities`: one CLI that offers little. The person icon in the top bar and no account
  read; New session with no choice of a model or an effort (the value there all the same, dim, to be read, passed by Tab) and
  no agent view, so with nothing to go on with no line for it; no
  word for the pages, whatever is pushed; a session of another terminal with no control on its card; a forget that names
  no delete. What is
  left works: a session is selected, attached and hidden.
- scene `bring`: Claude Code as it is, the page then told of each lack in turn (a state pushed inside the page): each
  one takes away its own part and no other.
- scenes `bring`, `two_sources`: a second CLI beside Claude Code. Its rows stand in the one list as any other's, with
  its sign before their folder and its name in the box at a rest of the pointer; selected, attached, restarted, hidden and
  restored as any.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_what_a_cli_offers_page.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.facts_page import row_facts                                   # what a rest of the pointer says
from tests.e2e.new_session_page import NEW, holds                            # New session, as it is drawn
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command, as a click sends it; a pause
from tests.e2e.test_account_menu import told                                 # how many reads the fake printed
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.clis.two_sources import HELD_BACK, LABEL, OTHER, OUTSIDE    # the second CLI's
from tests.fakes.scenes.bring import BUSY, HERE                              # a row of each kind

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LITTLE, TWO = "tests.fakes.clis.few_abilities", "tests.fakes.clis.two_sources"  # the scenes of this file
DRAWN = "((s) => { const e = document.querySelector(s); return !!e && e.getClientRects().length > 0; })"
ACCOUNT, PAGES = "#topbar .tb-account", "#tabs .tab-pages"                   # what an ability alone draws
OPEN_NEW = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"  # `+`
OPEN_HISTORY = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'history'})), 1)"  # the head's control
CARD = """(() => { const c = document.querySelector('.pane-card'), t = window.__ade.state().terminal.card;
  return t && [t.kind, t.lines, !!t.control, [...c.querySelectorAll('.ctl, button')].filter((e) => e.getClientRects()
    .length).length]; })()"""                                                # as pushed; the controls drawn on it
STILL = """((f) => [f.querySelector('.choice-value').textContent, f.ariaDisabled, f.tabIndex,
  f.querySelectorAll('svg:not([hidden])').length])(document.querySelector('#panel .choice-fold[data-row=model]'))"""  # its
                                                                             # words; no key, no chevron
HINTS = """[...document.querySelectorAll('.panel-history .history-forget-all, .panel-history .history-trash')]
  .map((e) => e.title)"""                                                    # what forgetting says it does
ALL = ["account", "agent_view", "carry", "delete", "leads", "logout", "pages", "told", "worktree"]     # what the page is told of
THEIRS = f"{OTHER}/00000000-0000-4000-8000-0000000b0d01"                     # the second CLI's conversation
PAGE = "{title: 'made-up page', url: 'https://example.invalid/page'}"         # one, pushed for whoever is in front
GIVEN = f"""(async () => {{ const {{ getState, setState }} = await import('./js/store.js'), real = getState();
  setState({{...real, panels: {{...real.panels, artifacts: [{PAGE}], pending: []}}}});
  const drawn = {DRAWN}({json.dumps(PAGES)}); setState(real); return drawn; }})()"""  # its word drawn, or not
LACKS = """(async (told) => { const { getState, setState } = await import('./js/store.js'), real = getState();
  const drawn = (s) => { const e = document.querySelector(s); return !!e && e.getClientRects().length > 0; };
  const { sources, models, efforts } = told, settings = {...real.settings, models, efforts};
  setState({...real, settings, panels: {...real.panels, artifacts: [PAGE], pending: []}, ...(sources ? {sources} : {})});
  document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'}));
  const fold = document.querySelector('#panel .choice-fold[data-row=model]'), view = document.querySelector('#panel .panel-agents');
  const seen = [drawn('#topbar .tb-account'), !!view && !view.hidden];
  seen.push([fold.querySelector('.choice-word').textContent, fold.querySelector('.choice-value').dataset.whole]);
  fold.click();
  seen.push([...document.querySelectorAll('.choice-inner')].filter((e) => e.getClientRects().length)
    .map((e) => e.dataset.row));
  document.querySelector('#panel .act.cancel').click();
  seen.push(drawn('#tabs .tab-pages')); setState(real); return seen; })""".replace("PAGE", PAGE)  # one state, drawn and read in one turn
ROW = """((key) => { const r = [...document.querySelectorAll('#sessions .row')].find((e) => e.dataset.key === key);
  return r && [r.className, [...r.querySelectorAll('*')].map((e) => e.className.baseVal ?? e.className)]; })"""


async def with_little(person, app) -> dict:
    """The CLI that offers little: each part of the page that an ability alone draws, then what still works."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager
    await command(page, "select", {"session": HERE})                         # a session of another terminal
    await until(page, "(c => c && c.kind === 'elsewhere')(window.__ade.state().terminal.card)")
    await settle()
    seen["elsewhere"] = await page.eval(CARD)
    seen["drawn"] = [await page.eval(f"{DRAWN}({json.dumps(ACCOUNT)})"), await page.eval(GIVEN)]
    await person.shot("few-abilities-01-elsewhere")
    await page.eval(OPEN_NEW); await holds(page, "p.focus === 'new-first-prompt'"); await settle(0.5)  # the answers too
    seen["panel"] = [await page.eval(NEW), await page.eval(STILL)]
    await person.shot("few-abilities-02-new-session")
    seen["keys"] = []
    for key in ("ArrowDown", "ArrowLeft", "Tab"):                            # the only one under the prompt; round
        await person.key(key); await settle(0.1); seen["keys"].append((await page.eval(NEW))["focus"])
    await person.key("Escape")                                               # closed
    await command(page, "select", {"session": BUSY, "now": True})            # a background one
    await until(page, "window.__ade.state().terminal.kind === 'attach' && !window.__ade.state().terminal.card", 10.0)
    seen["attached"] = [await page.eval(f"{DRAWN}({json.dumps(ACCOUNT)})"), await page.eval(GIVEN)]
    seen["hidden"] = (await command(page, "hide", {"session": HERE}))["ok"]
    await page.eval(OPEN_HISTORY); await until(page, "document.querySelectorAll('.history-row').length === 1")
    seen["hints"] = await page.eval(HINTS)
    seen["sources"] = await page.eval("window.__ade.state().sources")
    return {**seen, "reads": await told(app, 1.0)}                           # every line printed so far


def test_what_a_cli_does_not_offer_is_not_drawn_and_the_rest_works(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("bring", "account_log", LITTLE), with_little)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a control for something the CLI cannot do, or a read of an account it has not.
    assert [(one["id"], one["label"], one["can"]) for one in seen["sources"]] == [
        ("", "Claude Code", ["leads", "told"])]  # as told
    assert seen["drawn"] == seen["attached"] == [True, False] and seen["reads"] == 0  # the icon; no pages, no read
    assert seen["elsewhere"] == ["elsewhere", ["Its files and diff are shown here."], False, 0]  # no way out that fails
    panel, model = seen["panel"]                                             # it says where; a press does nothing
    assert model == ["chosen in Claude Code", "true", -1, 0] and "model: chosen in Claude Code" in panel["lines"], seen["panel"]
    assert (panel["resume"], panel["said"]) == ("", ""), panel               # no agent view, no word about the model
    # Catches: keys that stop on what can only be read, or go out of the panel with nothing after the start.
    assert seen["keys"] == ["act start", "act start", "in"], seen["keys"]
    # Catches: a delete announced that nothing can run.
    assert seen["hidden"] and seen["hints"] == [
        "Forget every hidden session listed here for good (pressed twice); no conversation's file is deleted",
        "Forget it for good (pressed twice); no conversation's file is deleted"]


async def one_at_a_time(person, _app) -> dict:
    """Claude Code as it is, a background session attached; then each lack alone, as if the backend had pushed it."""
    page = person.page                                                       # the page
    await unfolded(person)                                                   # the manager
    await command(page, "select", {"session": BUSY, "now": True})
    await until(page, "window.__ade.state().terminal.kind === 'attach' && !window.__ade.state().terminal.card", 10.0)
    lists = await page.eval("(s => [s.models, s.efforts])(window.__ade.state().settings)")  # as pushed

    async def shown(sources, models=lists[0], efforts=lists[1]) -> list:
        """What is drawn: the account, the agent view's row, the fold, its rows, the pages' word."""
        given = {"sources": sources, "models": models, "efforts": efforts}   # the one difference
        return await page.eval(f"{LACKS}({json.dumps(given)})")
    alone = [{"id": "", "label": "Claude Code", "can": [a for a in ALL if a != lack]} for lack in ALL]  # each lack
    return {"pushed": await page.eval("window.__ade.state().sources.map((one) => one.can)"), "as it is": await shown(None),
            "all": await shown([{"id": "", "label": "Claude Code", "can": ALL}]),
            **{lack: await shown([one]) for lack, one in zip(ALL, alone)},
            "models": await shown(None, models=[]), "efforts": await shown(None, efforts=[]),
            "neither": await shown(None, models=[], efforts=[]),
            "away": await shown([{"id": "", "label": "Claude Code", "can": ALL, "lacks": "program"}])}


def test_each_thing_a_cli_lacks_takes_its_own_part_away_and_no_other(tmp_path, request):
    """Every state drawn and read in one turn of the page."""
    seen = run_pair(tmp_path, request, ("bring",), one_at_a_time)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    both, whole = ["model", "Auto"], ["model", "effort"]                     # the value, its rows
    # Catches: a page with Claude Code alone that draws less than it did.
    assert seen["pushed"] == [ALL] and seen["as it is"] == seen["all"] == [True, True, both, whole, True]
    # Catches: one ability read for another's part.
    assert seen["account"] == seen["all"]                                    # its icon is there all the same
    assert seen["agent_view"] == [True, False, both, whole, True]            # not under New session's line
    assert seen["pages"] == [True, True, both, whole, False]                 # no word
    assert seen["delete"] == [True, True, both, whole, True]                 # only a hint says it
    assert seen["logout"] == seen["all"]                                     # an act less in the box, which is closed
    assert seen["away"][1] is False                                          # Catches: the view of a CLI that is not there
    # Catches: a value that names a choice there is not, or an empty row.
    assert seen["models"] == [True, True, both, ["effort"], True]
    assert seen["efforts"] == [True, True, ["model", "Auto"], ["model"], True]
    assert seen["neither"] == [True, True, ["model", "chosen in Claude Code"], [], True]


async def beside(person, _app) -> dict:
    """The second CLI's rows in the list; one attached, renamed, restarted, hidden and brought back."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager
    await until(page, f"window.__ade.state().rows.some((r) => r.key === {json.dumps(HELD_BACK)})")
    await settle(0.5)
    seen["rows"] = [await page.eval(f"{ROW}({json.dumps(key)})") for key in (BUSY, HELD_BACK)]  # as drawn
    seen["box"] = await row_facts(page)                                      # what a rest of the pointer says of each
    seen["sources"] = await page.eval("window.__ade.state().sources")
    await command(page, "select", {"session": OUTSIDE})                      # in another terminal, of the second CLI
    await until(page, "(c => c && c.kind === 'elsewhere')(window.__ade.state().terminal.card)"); await settle()
    seen["elsewhere"] = await page.eval(CARD)
    seen["pages"] = [await page.eval(GIVEN)]                                 # pages pushed for it all the same
    await command(page, "select", {"session": HERE})                         # the first's
    await until(page, f"window.__ade.state().view.selected === {json.dumps(HERE)}"); await settle()
    seen["pages"].append(await page.eval(GIVEN))
    await command(page, "select", {"session": HELD_BACK, "now": True})       # a click on it
    await until(page, "(t => t.kind === 'attach' && t.alive && !t.card)(window.__ade.state().terminal)", 10.0)
    seen["attached"] = await page.eval("window.__ade.state().terminal.session")
    seen["named"] = (await command(page, "rename", {"session": HELD_BACK, "label": "made-up label"}))["ok"]
    await until(page, "window.__ade.state().rows.some((r) => r.name === 'made-up label')"); await settle()
    seen["renamed"] = (await row_facts(page))[HELD_BACK]
    await person.shot("two-sources-01-list")
    seen["acts"] = [(await command(page, name, {"session": HELD_BACK}))["ok"] for name in ("restart", "delete", "hide")]
    await command(page, "hide", {"session": HERE})                           # one of each in the history
    await page.eval(OPEN_HISTORY); await until(page, "document.querySelectorAll('.history-row').length === 2")
    seen["hints"] = await page.eval(HINTS)
    await person.shot("two-sources-02-history")
    seen["back"] = (await command(page, "restore", {"session_id": THEIRS}))["ok"]
    await until(page, f"window.__ade.state().view.selected === {json.dumps(HELD_BACK)}")
    return seen


def test_the_rows_of_a_second_cli_are_rows_like_any_other(tmp_path, request):
    """Its own sign is the one thing that differs: the same parts, the same classes; what it lacks is not offered on its
    rows."""
    seen = run_pair(tmp_path, request, ("bring", TWO), beside)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    assert [(one["id"], one["label"], one["can"]) for one in seen["sources"]] == [("", "Claude Code", ALL), (OTHER, LABEL, [])]
    assert [(one["cli"], one["name"], one.get("letter")) for one in seen["sources"]] == [
        ("claude", "Claude Code", None), ("made-up", LABEL, "M")]            # each told from the other
    # Catches: a mark, a word or a class beside the one sign, on a row of the second CLI; none on Claude Code's.
    (row, parts), (its_row, its_parts) = seen["rows"]                        # the row's own class; the parts'
    known = {"cli-sign letter", "dot dim", "dot orange", "words", "words orange", "waited"}
    assert its_row == row and set(its_parts) <= set(parts) | known
    assert its_parts.count("cli-sign letter") == 1 and [part for part in parts if "cli-sign" in part] == ["cli-sign"]
    assert [seen["box"][key]["cli"] for key in (BUSY, HELD_BACK)] == ["Claude Code", LABEL]
    assert "also" not in seen["box"][HELD_BACK]                              # said once the person gave it another name
    assert (seen["renamed"]["name"], seen["renamed"]["also"]) == ("made-up label", "made-up other session")
    # Catches: Claude Code's way out, or its pages, for a session of another CLI.
    assert seen["elsewhere"] == ["elsewhere", ["Its files and diff are shown here."], False, 0]
    assert seen["pages"] == [False, True] and seen["attached"] == HELD_BACK and seen["named"]
    assert seen["acts"] == [True, False, True] and seen["back"]              # restarted; no delete; hidden, then back
    # Catches: Claude Code's delete, or what it is known to keep, promised for another CLI's session.
    assert seen["hints"] == [
        "Forget every hidden session listed here for good (pressed twice): its own CLI's delete for each one still "
        "listed", "Forget it for good (pressed twice): Claude Code's own delete when it still lists it; no "
        "conversation's file is deleted", "Forget it for good (pressed twice)"]

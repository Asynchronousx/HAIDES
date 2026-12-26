"""New session with several accounts (`js/panel_with`, `js/panel_choice`, `js/start_terms`): the value `with`, what the
chosen account offers, and what a start is sent with; in headless Chrome at 1440×900 on the fake app, every
command recorded. The rows of one account alone: `test_start_choice.py`; signed out: `test_new_session_sign_in.py`.

N1. A folder no session was ever started in: the list of `with` stands open on the likely account, a box for each one, the prompt
    with the keys. In a folder that was used, that folder's last account, with the model of its last start.
N2. By the keys alone: ↑ to `in`, → to `with`, ↵ closes and opens its list, ↓ → to the next accounts, ↵ takes one.
N3. By the pointer: what the account offers. Codex: its models by name, each box as wide as its name, no effort, no row
    of Claude Code's agent view. OpenCode, which has no choice of a
    model here: the value says where that is made, and opens nothing. A press on an account keeps what was
    pressed on the one before.
N4. The past conversations are asked of the chosen account, once each.
N5. The list narrowed to one account: New session begins on it, whatever the folder's last one is.
N6. An account that leaves while New session has it chosen: the lines and the start go on with one that is there.
N7. A kept model that is offered no more: `Auto`, and one dim line that says so.
N8. ↵ right after another folder was chosen: the start waits for what is known of that folder, and goes out on its
    account. With a worktree chosen for the folder before and none possible in this one, nothing starts: it says so.
N9. Two accounts of one CLI: their names alone, with no sign, for it would be the same one twice.
N10. No session listed, so no folder yet: the list of `in` stands open with the keys, ↵ on it takes nothing and says why; the
    likely account is named all the same. A folder that is typed is taken by ↵ and brings its own last account.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_new_session_with.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.new_session_page import NEW, holds, press_box, press_folder, press_line, record, sent  # as drawn
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.pane_page import settle                                       # a pause for what is on its way
from tests.e2e.sessions_menu_page import choose, press, row, to_list         # a row's menu
from tests.e2e.test_settings import click                                    # a real click in an element's middle
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIX = ("whole", "tests.fakes.clis.five_accounts", "tests.fakes.clis.in_repositories")  # the accounts; two checkouts
USED = (*SIX, "tests.fakes.clis.used_before")                                # Codex was started before, in ~/site
SHOP, GUIDE, CODEX = "0000000a", "0000000d", "codex/00000002"                # two sessions of Claude Code's; Codex's
ALL = ["personal", "work", "Codex", "OpenCode", "Antigravity", "Yyour-cli"]  # the accounts
ADD = "add a CLI or an account…"                                             # the last box
WIDE = """[...document.querySelectorAll('#panel .choice-inner[data-row=model] .choice-btn')].map((b) => {
  const words = document.createRange(), wide = (e) => e.getBoundingClientRect().width; words.selectNodeContents(b);
  return [Math.round(wide(b)), Math.round(wide(b) - wide(words))]; })"""     # the models' boxes; the room beside a name
ALONE = """((id) => import('./js/store.js').then(({ getState, setState }) => { const was = getState();
  window.__was = was; setState({ ...was, sources: was.sources.filter((one) => one.id !== id) }); return 1; }))"""  # left
GONE = """(() => { const f = window.fetch; window.fetch = async (url, opts) => { const body = String((opts && opts.body) || ''),
  answer = await f(url, opts); if (!body.includes('"start-choice"')) return answer; const said = await answer.json();
  Object.assign(said.result, { model: 'auto', dropped: { model: 'gpt-5.1' } }); return new Response(JSON.stringify(said)); };
  return 1; })()"""                                                          # the backend knows one that is offered no more


def marked(name: str, all_of: list = ALL) -> list:
    """The boxes as drawn, `name` the chosen one."""
    return [f"*{one}" if one == name else one for one in all_of]


def accounts(name: str) -> list:
    """The list of `with` as drawn, `name` the chosen one."""
    return [["account", [*marked(name), ADD]]]


async def new(person) -> None:
    """New session, as `n` opens it from the list."""
    await to_list(person.page); await person.key("n")
    await until(person.page, f"!!{NEW}", 5.0)


async def chosen(person, _app) -> dict:
    """N1 to N4."""
    page, seen = person.page, {}                                             # page 1; per step
    await unfolded(person, SHOP); await record(page); await new(person)
    seen["first"] = await holds(page, "p.open === 'with' && p.lines.length === 4")  # the answer is there
    await person.shot("new-session-01-first")
    seen["past"] = [await sent(page, "resumable")]                           # of the likely one
    steps = seen["keys"] = []                                                # N2: key by key
    for key in ("ArrowUp", "ArrowRight", "Enter", "Enter", "ArrowDown", "ArrowRight", "Enter"):
        await person.key(key); drawn = await page.eval(NEW)
        steps.append([key, drawn["focus"], drawn["open"], drawn["lines"][1]])
    seen["codex"] = await holds(page, "p.lines[1] === 'with: Codex' && p.lines[2] === 'model: Auto' && !p.resume")  # its answer
    seen["past"].append(await sent(page, "resumable"))
    await press_line(person, "model"); await press_box(person, "model", "gpt-5.4-mini")
    seen["taken"] = await page.eval(NEW); await press_line(person, "model")
    seen["model"] = [await page.eval(NEW), await page.eval(WIDE)]; await person.shot("new-session-02-codex")
    await press_line(person, "with"); await press_box(person, "account", "=opencode")  # N3
    seen["opencode"] = await holds(page, "p.lines[2] === 'model: chosen in OpenCode'")
    await person.shot("new-session-03-opencode")
    for name, value, then in (("work", "claude@work", "p.lines[2] === 'model: Auto'"), ("back", "codex", "p.lines[2] === 'model: gpt-5.4-mini'")):
        await press_line(person, "with"); await press_box(person, "account", f"={value}"); seen[name] = await holds(page, then)
    await sent(page, "start"); await person.key("Enter"); seen["start"] = await sent(page, "start", wait=1.0)
    seen["closed"] = await until(page, "document.getElementById('panel').hidden", 5.0)  # its launch is in the pane
    return seen                                                              # for the assertions


def test_with_which_account_a_session_starts(tmp_path, request):
    """N1 to N4, one run."""
    seen = run_pair(tmp_path, request, SIX, chosen)                          # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    first = seen["first"]
    # Catches: no account said for a folder nobody used, the keys taken from the prompt, a question before the panel.
    assert first["boxes"] == accounts(ALL[0]) and first["focus"] == "new-first-prompt", first
    assert first["lines"] == ["in: ~/shop", "with: personal", "model: Auto", "edits: this folder"], first
    assert (first["said"], first["go"], first["heard"]) == ("", "↵ start", "starts in ~/shop, with Claude Code, personal"), first
    # Catches: a key that leaves the panel, that changes an account from a closed list, or that starts from a value.
    assert seen["keys"] == [
        ["ArrowUp", "in", "with", "with: personal"], ["ArrowRight", "with", "with", "with: personal"],
        ["Enter", "with", None, "with: personal"], ["Enter", "account", "with", "with: personal"],
        ["ArrowDown", "account", "with", "with: personal"], ["ArrowRight", "account", "with", "with: personal"],
        ["Enter", "new-first-prompt", None, "with: Codex"]], seen["keys"]
    codex, (model, wide) = seen["codex"], seen["model"]
    # Catches: Claude Code's efforts or its agent view under another CLI; a name cut or squeezed.
    assert codex["lines"][2:] == ["model: Auto", "edits: this folder"] and codex["resume"] == "", codex
    assert model["boxes"] == [["model", marked("gpt-5.4-mini", ["auto", "gpt-5.5", "gpt-5.5-codex", "gpt-5.4-mini"])]]
    assert [room for _, room in wide] == [26] * 4, wide                      # 12 px at each side, and its edges
    # Catches: a list that stays open with nothing left to choose in it, the keys not given back to the prompt.
    assert (seen["taken"]["open"], seen["taken"]["focus"]) == (None, "new-first-prompt"), seen["taken"]
    assert seen["work"]["lines"][1:3] == ["with: work", "model: Auto"], seen["work"]  # nothing of Codex's
    # Catches: the past conversations of another account under the chosen one, or asked again and again.
    assert seen["past"] == [[{"folder": "/home/user/shop", "source": ""}],
                            [{"folder": "/home/user/shop", "source": "codex"}]], seen["past"]
    # Catches: a start on the first account whatever is chosen, a model lost with a look at another account.
    assert seen["start"] == [{"folder": "/home/user/shop", "model": "gpt-5.4-mini", "effort": "auto",
                              "source": "codex"}] and seen["closed"], seen["start"]


async def at_once(person, _app) -> dict:
    """N8."""
    page, seen = person.page, {}                                             # page 1; per step
    await unfolded(person, SHOP); await record(page); await new(person)
    await holds(page, "p.lines.length === 4")                                # what is known of the first folder
    await press_line(person, "edits"); await press_box(person, "where", "tree")
    seen["tree"] = await holds(page, "p.lines[3] === 'edits: a copy of it'")
    for name in ("refused", "started"):                                      # still on the first folder's words; read
        await press_folder(person, "~/site"); await person.key("Enter")
        seen[name] = [await sent(page, "start", wait=1.2), await page.eval(NEW)]
    await new(person); await holds(page, "p.lines.length === 4 && p.folder === '~/shop'")  # its first folder again
    await press_line(person, "edits"); await press_box(person, "where", "tree")
    await holds(page, "p.lines[3] === 'edits: a copy of it'"); await person.key("Enter")
    seen["apart"] = await sent(page, "start", wait=1.2)                      # where one can be made
    return seen                                                              # for the assertions


def test_a_start_waits_for_its_own_folder(tmp_path, request):
    """N8, one run."""
    seen = run_pair(tmp_path, request, USED, at_once)                        # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    went, panel = seen["refused"]
    # Catches: a session that edits in place where its person asked for a worktree, or one with no word of why.
    assert went == [] and panel["said"] == "no worktree can be made there: it would edit in place", seen["refused"]
    assert panel["lines"] == ["in: ~/site", "with: Codex", "model: gpt-5.5-codex"], panel  # what ↵ would do now
    # Catches: a start on the account of the folder before, or with its model.
    assert seen["started"][0] == [{"folder": "/home/user/site", "model": "gpt-5.5-codex", "effort": "auto",
                                   "source": "codex"}], seen["started"]
    # Catches: a worktree chosen and drawn, and not asked for.
    [apart] = seen["apart"]
    assert (apart["folder"], apart["worktree"]) == ("/home/user/shop", True), apart


async def of_one_cli(person, _app) -> dict:
    """N9."""
    page = person.page                                                       # page 1
    await unfolded(person, SHOP); await record(page); await new(person)
    drawn = await holds(page, "p.open === 'with' && p.lines.length > 1"); await person.shot("new-session-05-one-cli")
    signs = await page.eval("document.querySelectorAll('#panel .cli-sign').length")
    await press_box(person, "account", "=claude@work"); await holds(page, "p.lines[1] === 'with: work'")
    await person.key("Enter")
    return {"drawn": drawn, "signs": signs, "start": await sent(page, "start", wait=1.0)}  # as it went out


def test_two_accounts_of_one_cli_are_told_apart_by_their_names(tmp_path, request):
    """N9, one run."""
    seen = run_pair(tmp_path, request, ("whole", "tests.fakes.clis.two_accounts"), of_one_cli)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a sign that says nothing, «null» in the place of one, the CLI's name before each of its accounts.
    assert seen["drawn"]["boxes"] == [["account", ["*personal", "work", ADD]]] and seen["signs"] == 3, seen
    assert seen["drawn"]["lines"][1] == "with: personal", seen["drawn"]
    # Catches: a start on the first account though the second one was chosen.
    assert [one["source"] for one in seen["start"]] == ["claude@work"], seen["start"]


async def no_folder(person, _app) -> dict:
    """N10."""
    page = person.page                                                       # page 1
    await page.viewport(1440, 900)
    await record(page); await new(person); await settle(1.0)                 # whatever the panel asks as it opens
    seen = {"first": await page.eval(NEW), "asked": await sent(page, "start-choice", "models", "start")}
    await person.shot("new-session-06-no-folder")
    await person.key("Enter"); seen["empty"] = [await page.eval(NEW), await sent(page, "start")]  # nothing named
    await click(person, "#panel .act.start"); await settle(0.5)              # a start with no folder
    seen["why"] = [await page.eval(NEW), await sent(page, "start")]; await person.shot("new-session-07-why")
    await person.type("~/site"); await settle(0.5); await person.key("Enter")
    seen["typed"] = await holds(page, "p.lines[1] === 'with: Codex' && p.lines.length === 3 && p.folder === '~/site'")
    seen["then"] = await sent(page, "start-choice", "models", "start")
    return seen                                                              # for the assertions


def test_with_no_folder_yet_the_list_of_folders_stands_open(tmp_path, request):
    """N10, one run."""
    seen = run_pair(tmp_path, request, ("tests.fakes.clis.nothing_listed",), no_folder)  # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    first, (empty, none), (why, sent_then) = seen["first"], seen["empty"], seen["why"]
    # Catches: a panel that only says «choose a folder» and leaves the person to find where; no account named meanwhile.
    assert first["lines"] == ["in: which folder?", "with: Codex", "model: gpt-5.5-codex"], first
    assert (first["open"], first["focus"]) == ("in", "other-folder"), first
    # Catches: a question at each push, or one that names a folder there is none of.
    assert seen["asked"] == [["start-choice", {}], ["models", {"source": "codex"}]], seen["asked"]
    # Catches: a session in the whole home by an Enter too many; a start that does nothing and does not say why.
    assert (empty["dim"], empty["open"], none) == ("choose a folder first", "in", []), seen["empty"]
    assert (why["dim"], why["open"], why["focus"], sent_then) == ("choose a folder first", "in", "other-folder", []), why
    # Catches: the folder that is typed then not asked about, or a start by the Enter that takes it.
    site = {"folder": "/home/user/site"}
    assert seen["then"] == [["start-choice", site], ["models", {"source": "codex", **site}]], seen["then"]
    assert seen["typed"]["focus"] == "new-first-prompt", seen["typed"]


async def narrowed(person, _app) -> dict:
    """N1's folder that was used, N5 to N7."""
    page, seen = person.page, {}                                             # page 1; per step
    await unfolded(person, GUIDE); await new(person); await holds(page, "p.open === 'with'")  # never used
    await press_folder(person, "~/site")
    seen["used"] = await holds(page, "p.lines[1] === 'with: Codex'"); await person.key("Escape"); await record(page)
    await press(person, row(CODEX)); await choose(person, "Only Codex")
    await until(page, "window.__ade.state().view.hidden_sources.length === 5", 5.0)
    await new(person); seen["only"] = await holds(page, "p.lines[1] === 'with: Codex' && p.lines.length > 2")  # N5
    await page.eval(f"{ALONE}('codex')")                                     # N6: it left
    seen["left"] = await holds(page, "p.lines[1] === 'with: personal' && p.lines[2] === 'model: Auto'")
    await page.eval("import('./js/store.js').then(({ setState }) => (setState(window.__was), 1))")  # as it was
    await person.key("Escape"); await page.eval(GONE)                        # N7
    await new(person); seen["gone"] = await holds(page, "p.said !== ''"); await person.shot("new-session-04-gone")
    await press_line(person, "model"); await press_box(person, "model", "gpt-5.5")
    seen["pressed"] = await holds(page, "p.open === null")
    await person.key("Escape")
    return seen                                                              # for the assertions


def test_the_account_that_is_chosen_beforehand(tmp_path, request):
    """N5 to N7, one run."""
    seen = run_pair(tmp_path, request, USED, narrowed)                       # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a folder's last account or its model forgotten, the lines of the folder before left under another one.
    assert seen["used"]["lines"] == ["in: ~/site", "with: Codex", "model: gpt-5.5-codex"], seen["used"]  # no checkout: no «edits»
    # Catches: a list that shows one account and a start on another; its account asked for.
    assert seen["only"]["lines"][1] == "with: Codex" and seen["only"]["open"] is None, seen["only"]
    # Catches: a panel that breaks, or a start sent to an account that is not there any more.
    assert seen["left"]["lines"][:3] == ["in: ~/guide", "with: personal", "model: Auto"], seen["left"]  # none of its words
    # Catches: a model that is no longer offered sent all the same, or gone without a word; the word kept after a press.
    assert seen["gone"]["lines"][1:3] == ["with: Codex", "model: Auto"], seen["gone"]
    assert seen["gone"]["said"] == "gpt-5.1 is no longer offered: Auto", seen["gone"]
    assert seen["pressed"]["said"] == "" and seen["pressed"]["lines"][2] == "model: gpt-5.5", seen["pressed"]

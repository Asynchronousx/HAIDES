"""A first prompt typed in New session and not sent (`js/prompt_kept`): it stands there again when the panel opens the next
time, with the folder and the account it was for; in headless Chrome on the fake app with accounts of five CLIs.

P1. Typed for another folder on Codex, closed with Esc: opened again, all three are back, a line break too, the keys in
    the prompt. Closed by going to another session: the same.
P2. The field emptied: the next opening is empty, on its usual folder and account.
P3. Sent, and its session runs: gone, from a panel opened again since too; until then it stands there. A start that was refused keeps it. One refused late, the panel
    closed by Esc or by a push of another launch meanwhile, is said on the message line with the CLI's name and why, until a
    press; the text is back.
P4. A folder that no session ran in, typed and taken, is back too.
P5. Nothing of it reached the server or the page's storage before it was sent; the page loaded again has nothing.
P6. Typed for Claude Code's own account, chosen by hand while another one is the default: it is back for that account.
P7. An earlier start still has the pane (its folder's question, say), and the CLI of the new folder is still being asked
    as ↵ is pressed: the prompt is sent all the same, once, whatever is pushed meanwhile.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_prompt_kept.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.new_session_page import NEW, holds, press_box, press_folder, press_line, record  # the panel
from tests.e2e.pane_page import command, settle                              # a command; a pause for what is on its way
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome; the manager
from tests.e2e.sessions_menu_page import to_list                             # the keys in the list
from tests.e2e.test_edit_mode import TAKE                                    # every command and its arguments
from tests.e2e.test_settings import click                                    # a real click in an element's middle
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIX = ("whole", "tests.fakes.clis.five_accounts", "tests.fakes.clis.in_repositories")  # the accounts; two checkouts
SHOP, GUIDE = "0000000a", "0000000d"                                         # two sessions of Claude Code's
TEXT = "document.querySelector('#panel .first-prompt').value"                # the prompt as it stands
LATE = """(() => { const f = window.fetch; window.fetch = (url, opts) => {
  if (!String((opts && opts.body) || '').includes('"name":"start"')) return f(url, opts);
  window.fetch = f; return new Promise((done) => setTimeout(() => done(new Response(JSON.stringify(
    { ok: false, error: 'error: the port of the server is taken' }))), 1500)); }; return 1; })()"""  # after a moment, once
TAKEN = """(() => { const f = window.fetch; window.fetch = (url, opts) => {
  if (!String((opts && opts.body) || '').includes('"name":"start"')) return f(url, opts);
  window.fetch = f; window.__sent = JSON.parse(opts.body).args; return new Promise((done) => setTimeout(() => done(new Response(
    JSON.stringify({ ok: true, result: { key: null, selected: false } }))), 3000)); }; return 1; })()"""  # its session runs, once
PUSH = """import('./js/store.js').then(({ getState, setState }) => { const was = getState(); setState({ ...was, terminal: {
  ...was.terminal, kind: 'launch', alive: true, card: null } }); return 1; })"""  # another start's launch in the pane
SAID = "document.querySelector('#keymenu .said').textContent"                # the message line
CLOSED = "document.getElementById('panel').hidden"                           # the centre is back
STORED = "JSON.stringify([{...localStorage}, {...sessionStorage}])"          # what the page wrote down
REFUSE = """(() => { const f = window.fetch; window.fetch = async (url, opts) => {
  if (!String((opts && opts.body) || '').includes('"name":"start"')) return f(url, opts);
  window.fetch = f; return new Response(JSON.stringify({ ok: false, error: 'the folder is gone' })); }; return 1; })()"""  # once


async def new(person) -> dict:
    """New session, as `n` opens it from the list; what stands in it."""
    await to_list(person.page); await person.key("n")
    await until(person.page, f"!!{NEW}", 5.0)
    drawn = await holds(person.page, "p.lines.length > 1 && !p.lines.includes('with: ') && p.folder[0] !== '/'")
    return {"text": await person.page.eval(TEXT), "folder": drawn["folder"], "with": drawn["lines"][1], "focus": drawn["focus"]}


async def esc(person) -> None:
    """Closed by its own key, after the list of `with` where that stands open."""
    if (await person.page.eval(NEW))["open"]: await person.key("Escape"); await holds(person.page, "p.open === null")
    await person.key("Escape"); await until(person.page, CLOSED)


async def checks(person, _app) -> dict:
    """P1 to P5."""
    page, seen = person.page, {}
    await unfolded(person, SHOP); await record(page); seen["fresh"] = await new(person)
    await press_folder(person, "~/tools"); await settle(0.5)                 # another folder
    if not (await page.eval(NEW))["open"]: await press_line(person, "with")  # its boxes
    await press_box(person, "account", "=codex"); await holds(page, "p.lines[1] === 'with: Codex'")
    await click(person, "#panel .first-prompt"); await person.page.send("Input.insertText", {"text": "check the dates"})
    await person.page.send("Input.insertText", {"text": "\nthen list them "})
    seen["typed"] = {"text": await page.eval(TEXT), "folder": (await page.eval(NEW))["folder"]}
    await page.eval(TAKE); await esc(person); seen["told"] = await page.eval(TAKE); seen["stored"] = await page.eval(STORED)
    seen["again"] = await new(person); await person.shot("prompt-kept")      # P1
    await click_row(person, GUIDE); await until(page, CLOSED); await settle(1.0); seen["away"] = await new(person)
    await page.eval(REFUSE); await person.key("Enter"); await until(page, "document.querySelector('#panel .new-words').textContent.includes('gone')")
    await esc(person); seen["refused"] = await new(person)                   # P3
    for how in ("esc", "launch"):                                            # refused after the panel has closed
        await page.eval(LATE); await person.key("Enter"); await settle(0.4)
        await (esc(person) if how == "esc" else page.eval(PUSH)); await until(page, CLOSED)
        await until(page, f"{SAID}.includes('taken')", 5.0); await settle(5.5); seen[f"late {how}"] = [await page.eval(SAID)]
        await person.shot(f"start-refused-late-{how}"); seen[f"late {how}"].append(await new(person))
    await page.eval(f"({TEXT} = '', 1)"); await esc(person); seen["emptied"] = await new(person)  # P2
    await press_line(person, "in"); await person.type("~"); await settle(0.5); await person.key("Enter")
    await holds(page, "p.folder === '~'"); await person.page.send("Input.insertText", {"text": "a new thing"})
    await esc(person); seen["other"] = [(now := await new(person))["text"], now["folder"]]  # P4
    await page.eval(f"({TEXT} = '', 1)"); await esc(person); await new(person)
    await person.page.send("Input.insertText", {"text": "send this one"}); await page.eval(TAKEN)
    await person.key("Enter"); await settle(0.4); await esc(person); seen["start"] = await page.eval("window.__sent")
    seen["on its way"] = await new(person); await settle(3.5)                # P3: open again as the answer comes
    seen["ran"] = await page.eval(TEXT); await esc(person); seen["after"] = await new(person)
    await person.page.send("Input.insertText", {"text": "lost with the page"}); await esc(person)
    await page.send("Page.reload"); assert await person.wait_ready()
    seen["reloaded"] = await new(person)                                     # P5
    return seen


def test_a_first_prompt_that_was_not_sent_stands_there_again(tmp_path, request):
    """One run, every value printed before any is judged."""
    seen = run_pair(tmp_path, request, SIX, checks)
    print("MEASURED", json.dumps(seen, ensure_ascii=False))
    typed = seen["typed"]
    assert typed["text"] == "check the dates\nthen list them " and typed["folder"] != seen["fresh"]["folder"], seen
    # Catches: a prompt lost with the panel, or back without its folder, its account or the keys.
    for how in ("again", "away", "refused"):
        one = seen[how]
        assert [one["text"], one["folder"], one["with"], one["focus"]] == [*typed.values(), "with: Codex", "new-first-prompt"], how
    for how in ("late esc", "late launch"):                                  # a start whose end nobody hears, its words lost
        assert seen[how][0] == "Codex did not start: the port of the server is taken" and seen[how][1]["text"] == typed["text"], how
    # Catches: a prompt that is told to the server or written down before it is sent.
    assert "check the dates" not in json.dumps(seen["told"]) + seen["stored"], seen
    # Catches: an emptied prompt that comes back, or a folder that sticks without one.
    assert seen["emptied"]["text"] == "" and seen["emptied"]["with"] == seen["fresh"]["with"], seen
    assert seen["other"] == ["a new thing", "~"], seen
    # Catches: a prompt that was sent and stands there again, to be sent twice.
    assert seen["start"]["prompt"] == "send this one" and seen["on its way"]["text"] == "send this one" and seen["ran"] == "", seen
    assert seen["after"]["text"] == "" and seen["reloaded"]["text"] == "", seen


async def by_hand(person, _app) -> dict:
    """P6: Codex is the default, `personal` is chosen, the panel closed and opened again."""
    page, seen = person.page, {}
    await unfolded(person, SHOP); await record(page)
    assert (await command(page, "account-default", {"source": "codex", "on": True}))["ok"]; await settle(0.4)
    seen["default"] = (await new(person))["with"]
    if (await page.eval(NEW))["open"] != "with":
        await press_line(person, "with")                                     # its boxes
    await press_box(person, "account", "="); await holds(page, "p.lines[1] === 'with: personal'")
    await click(person, "#panel .first-prompt"); await page.send("Input.insertText", {"text": "for my own account"})
    await esc(person); back = await new(person); seen["back"] = [back["text"], back["with"]]
    await page.eval(TAKE); await person.key("Enter"); await settle(1.0)
    seen["sent"] = [args.get("source") for name, args in await page.eval(TAKE) if name == "start"]
    return seen


def test_it_comes_back_for_the_account_it_was_typed_for(tmp_path, request):
    """P6."""
    seen = run_pair(tmp_path, request, SIX, by_hand)
    # Catches: a prompt that goes to another subscription, another company's say, because the panel was closed once.
    assert seen == {"default": "with: Codex", "back": ["for my own account", "with: personal"], "sent": [""]}, seen


ASKED = """(() => { const f = window.fetch; window.fetch = (url, opts) => {
  if (!String((opts && opts.body) || '').includes('"name":"start-choice"')) return f(url, opts);
  return new Promise((done) => setTimeout(() => done(f(url, opts)), 1200)); }; return 1; })()"""  # the CLI takes its time


async def beside_a_launch(person, _app) -> dict:
    """P7: a launch in the pane, another folder chosen, ↵ at once, then a push."""
    page, seen = person.page, {}
    await unfolded(person, SHOP); await record(page); await page.eval(PUSH)
    await new(person); await page.send("Input.insertText", {"text": "tidy the tools"}); await page.eval(ASKED)
    await press_folder(person, "~/tools"); await page.eval("(document.querySelector('#panel .first-prompt').focus(), 1)")
    await page.eval(TAKE); await person.key("Enter"); await settle(0.4)
    await page.eval(PUSH); await settle(3.0)                                 # any push, that launch still in the pane
    seen["sent"] = [args.get("prompt") for name, args in await page.eval(TAKE) if name == "start"]
    return seen


def test_a_start_beside_an_earlier_launch_is_sent(tmp_path, request):
    """P7."""
    # Catches: a panel that closes over a prompt that was never sent, taking the launch in the pane for its own.
    assert run_pair(tmp_path, request, SIX, beside_a_launch) == {"sent": ["tidy the tools"]}

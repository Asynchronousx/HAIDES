"""The keys return to where they were, in headless Chrome on the fake app with the scene `keys_back`, whose loaders
stand long enough to type under them. What is typed under a loader is a letter of the key map (`h`, the history) or a plain
one: it does not act on the list, and the session has it once it is there (`test_typed_ahead` has the whole rule).

- **A session's own loader.** After a start, a press on a row, ↵ on a row and a restart, the keys are in the pane as
  soon as its loader stands and in its terminal once it went, by themselves; what was typed before is in its input then,
  and what is typed next follows it.
- **A session that comes back under another key:** a lost one woken by a press on its row, one of another terminal
  brought here by its card's control: the same.
- **Unless they were put elsewhere meanwhile:** Ctrl+Q, a press on another part of the page, a panel. And another
  session's loader, that a script's `select` brings, gives them to the list, as before.
- **A panel.** Esc in New session and Settings puts the keys where they were as it opened, by a key or by a press on its
  control: the list, the session, the drawer's shell.
- **The file pane.** Its × leaves them where they are: the session, the drawer's shell, the Shell tab.
- **A session of another coding CLI,** whose own program runs (`tests/fakes/clis/described.py`): the same.
- **Typed at once,** before the app has even heard of the press on the row, for a session of either CLI: the letters do
  nothing in the list, and are the session's once it is there, as the keys are. An arrow pressed while a session is being brought here does act on
  the list: the keys stay there.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_keys_come_back.py [--shots DIR]
"""
from __future__ import annotations

import asyncio                                                               # a pause between two reads
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.cdp import CTRL                                               # modifier bits
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command from the page
from tests.e2e.shell_page import toggled                                     # the drawer shown, the keys in it
from tests.e2e.shell_tab_page import IN_TAB_SHELL, SHELL_TAB, click          # the Shell tab; a real press
from tests.e2e.test_bring_page import pressed_twice                          # two presses on a card's control
from tests.e2e.test_window import click_row, until                           # a row's click; a page condition
from tests.fakes.clis.described import KEY                                   # another CLI's session, its terminal closed
from tests.fakes.scenes import bring, recorded                               # what each holds until it is let go
from tests.fakes.scenes.keys_back import FIRST, HOLD_S, ONE, TWO             # the two rows, their first screens

pytestmark = pytest.mark.browser                                             # collected only with --e2e
WHERE = """(a => !a ? 'none' : a.closest('#term') ? 'terminal' : a.closest('#shell') ? 'drawer'
  : a.closest('#shell-tab') ? 'tab' : a.closest('#panel') ? 'panel' : a.closest('.pane-card') ? 'loader'
  : a.closest('#sessions') ? 'list' : a.id || a.tagName)(document.activeElement)"""  # where the keys are
SAYS = "document.getElementById('app').dataset.keys"                         # what the page says of it
LOADER = "(c => !!c && c.kind === 'attaching')(window.__ade.state().terminal.card)"  # the loader stands
PANEL = "(p => p.hidden ? null : document.getElementById('pane').dataset.panel)(document.getElementById('panel'))"
TO = "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: %r})), 1)"  # as a module of the page asks it
CARDS = """(() => { const parse = JSON.parse; window.__cards = []; JSON.parse = (text, ...more) => {
  const v = parse(text, ...more), card = v && v.type === 'state' ? v.state.terminal.card : null;
  if (card) window.__cards.push(card.kind); return v; }; return 1; })()"""    # the card of each push from here on
CLOSE = "#filepane .file-close"                                              # the file pane's ×
SLOW = """(() => { const real = window.fetch; window.fetch = (url, opts) => {
  const body = JSON.parse((opts && opts.body) || 'null');
  return body && body.name === %r ? new Promise((go) => setTimeout(go, 700)).then(() => real(url, opts))
    : real(url, opts); }; return 1; })()"""                                  # the app hears of this command 0.7 s later


def live(key: str) -> str:
    """A script: the terminal of `key` is in the pane, its first screen drawn."""
    return (f"(t => t.kind === 'attach' && t.alive && !t.card && t.session === {key!r})(window.__ade.state().terminal)"
            f" && window.__ade.screen().includes({FIRST + key!r})")


async def under(person, seen: dict, name: str) -> None:
    """The loader stands: where the keys are, then a letter of the key map and a plain one typed under it."""
    page = person.page                                                       # the page
    await until(page, LOADER)                                                # its loader
    await asyncio.sleep(0.2)                                                 # the answer of the press, drawn
    seen[name] = [await page.eval(WHERE), await page.eval(SAYS)]             # where they are, as the page says too
    await person.type("h"); await person.type("x")                           # typed too early
    seen[name].append(await page.eval(PANEL))                                # no panel came of it


async def after(person, seen: dict, name: str, key: str) -> None:
    """The loader went: where the keys are by themselves, and what the session got of what is typed."""
    page = person.page                                                       # the page
    await until(page, live(key), HOLD_S + 8)                                 # its first screen
    await asyncio.sleep(0.2)                                                 # drawn
    seen[name] += [await page.eval(WHERE)]                                   # with nothing pressed
    await person.type("ok")                                                  # typed now
    await asyncio.sleep(0.5)                                                 # echoed, if it reached it
    seen[name].append((await page.eval("window.__ade.screen()")).split(FIRST + key)[-1].strip())  # what it got


async def opened(person, seen: dict) -> None:
    """A press on a row; ↵ on the other one; a restart of it with the session alone; a start from the panel."""
    page = person.page                                                       # the page
    await click_row(person, ONE)                                             # pressed
    await under(person, seen, "click"); await after(person, seen, "click", ONE)
    await page.eval(TO % "list")                                             # the list's keys
    await person.key("ArrowUp")                                              # passed over: the keys stay in the list
    await until(page, live(TWO), HOLD_S + 8)
    seen["passed"] = await page.eval(WHERE)
    await person.key("ArrowDown"); await until(page, f"window.__ade.state().view.selected === {ONE!r} && {LOADER}")
    await person.key("Enter")                                                # opened while its loader stands
    await under(person, seen, "enter"); await after(person, seen, "enter", ONE)
    await command(page, "fold"); await until(page, "window.__ade.state().view.wings.length === 0")  # the session alone
    await page.eval(TO % "terminal"); await page.eval(CARDS)                 # the keys in it; a rest may be short
    first = await command(page, "restart", {"session": ONE})                 # as the key menu's «restart to update»
    assert "words in its terminal that were not sent" in first["error"], first  # the `ok` typed there: said once
    second = await command(page, "restart", {"session": ONE})                # and again: it lets go of them
    assert second["ok"], second
    await until(page, "window.__cards.includes('asleep')")                   # it rested between two processes
    await under(person, seen, "restart"); await after(person, seen, "restart", ONE)
    await page.eval("(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)")  # New session
    await until(page, "document.activeElement.id === 'new-first-prompt'")
    await person.key("Enter")                                                # a folder and ↵: the launch in the pane
    await until(page, "window.__ade.screen().includes('claude --bg')", 15)   # its question
    await until(page, f"{WHERE} === 'terminal'")                             # answered there, by itself
    await person.key("Enter")                                                # answered: the session is listed
    await under(person, seen, "start"); await after(person, seen, "start", "000000c1")


async def elsewhere(person, seen: dict) -> None:
    """The keys put elsewhere while the loader stands; another session's loader that a script brings."""
    page = person.page                                                       # the page
    presses = {"beside": lambda: click(person, "#files .section-head"),      # a press that means nothing
               "ctrl-q": lambda: person.key("q", CTRL),                      # the reserved chord
               "press": lambda: click(person, "#sessions .filter-ctl"),      # a press on another part: the filter
               "panel": lambda: click(person, "#topbar .tb-settings")}    # a panel, by its control
    for name, act in presses.items():                                        # each from a session just pressed
        there = TWO if name in ("beside", "press") else ONE                  # another one than the pane's
        await unfolded(person)                                               # the manager
        await click_row(person, there)
        await until(page, f"{LOADER} && {WHERE} === 'loader'")               # the keys held for it
        await act()                                                          # the person's
        await asyncio.sleep(0.3)                                             # drawn
        before = await page.eval(WHERE)                                      # where they went
        await until(page, live(there), HOLD_S + 8)                           # the loader went
        await asyncio.sleep(0.2)
        seen[name] = [before, await page.eval(WHERE)]                        # where they stay
        if name == "press":
            await person.key("Escape")                                       # the filter closed again
    seen["panel-back"] = [await page.eval(PANEL), None]                      # still open
    await person.key("Escape"); await asyncio.sleep(0.3)                     # its own Esc
    seen["panel-back"][1] = await page.eval(WHERE)                           # the session that was being opened
    await command(page, "select", {"session": TWO})                          # a script's: nobody in the page asked
    await until(page, LOADER); await asyncio.sleep(0.2)
    seen["script"] = [await page.eval(WHERE)]                                # never into a session nobody opened
    await until(page, live(TWO), HOLD_S + 8); await asyncio.sleep(0.2)
    seen["script"].append(await page.eval(WHERE))


async def loaders(person, _app) -> dict:
    """Every way a loader comes, then what puts the keys elsewhere."""
    seen: dict = {}                                                          # per case
    await unfolded(person)                                                   # the manager, the keys in the list
    await opened(person, seen)
    await elsewhere(person, seen)
    return seen


def test_the_keys_wait_for_a_session_under_its_loader(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("keys_back",), loaders)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: the keys left in the list once the loader went (what is typed on acts there), a letter typed under it
    # taken for the list's (`h` opens the history), or lost.
    for name in ("click", "enter", "restart", "start"):                      # each way a loader comes
        assert seen[name] == ["loader", "term", None, "terminal", "hxok"], (name, seen[name])
    assert seen["passed"] == "list"                                          # an arrow never moves the keys
    # Catches: keys handed to the terminal though the person had put them elsewhere under the loader.
    assert seen["ctrl-q"] == seen["press"] == ["list", "list"], seen
    # Catches: a press that means nothing taken for one of them: the session waits for its keys in vain.
    assert seen["beside"] == ["loader", "terminal"], seen
    assert seen["panel"] == ["panel", "panel"] and seen["panel-back"] == ["settings", "terminal"]
    # Catches: a session that a script put in the pane given the keys meant for the one before.
    assert seen["script"] == ["list", "list"]


async def esc(person, seen: dict, name: str, how) -> None:
    """A panel opened by `how`, then its own Esc: where the keys are after it."""
    await how()                                                              # opened
    await until(person.page, f"{PANEL} !== null && {WHERE} === 'panel'")     # it has the keys
    await asyncio.sleep(0.2)                                                 # its reads answered
    await person.key("Escape")                                               # closed
    await until(person.page, f"{PANEL} === null")
    await asyncio.sleep(0.2)                                                 # drawn
    seen[name] = await person.page.eval(WHERE)                               # back


async def panels(person, seen: dict) -> None:
    """New session and Settings from the list and from the session; one opened over the other."""
    page = person.page                                                       # the page
    ask = lambda name: page.eval(f"(document.dispatchEvent(new CustomEvent('ade:panel', {{detail: {name!r}}})), 1)")
    for name, key in (("new", "n"), ("settings", ",")):                      # each by its key in the list
        await page.eval(TO % "list")                                         # the list's keys
        await esc(person, seen, f"{name}/list", lambda key=key: person.key(key))
        await page.eval(TO % "terminal")                                     # the session's
        await esc(person, seen, f"{name}/session", lambda name=name: ask(name))  # as a control asks it
        await page.eval(TO % "terminal")                                     # and by a press on its control
        control = {"new": "#sessions .plus", "settings": "#topbar .tb-settings"}[name]
        await esc(person, seen, f"{name}/pressed", lambda control=control: click(person, control))
    await page.eval(TO % "list")                                             # one over the other, from the list
    await ask("settings"); await until(page, f"{PANEL} === 'settings'")
    await esc(person, seen, "new over settings", lambda: ask("new"))
    await toggled(person, True)                                              # the drawer, the keys in its shell
    await esc(person, seen, "settings/drawer", lambda: click(person, "#topbar .tb-settings"))
    await toggled(person, False)                                             # hidden again: the session's


async def closed_by_x(person, seen: dict, name: str) -> None:
    """A file opened beside the pane by a script, closed by its ×: where the keys were, and where they are."""
    page = person.page                                                       # the page
    await command(page, "open-file", {"path": "made-up.txt"})                # beside the pane
    await until(page, "!document.getElementById('filepane').hidden")
    before = await page.eval(WHERE)                                          # nothing moved them
    await click(person, CLOSE)                                               # its ×
    await until(page, "document.getElementById('filepane').hidden")
    await asyncio.sleep(0.2)                                                 # drawn
    seen[name] = [before, await page.eval(WHERE)]                            # the same


async def files(person, seen: dict) -> None:
    """The × with the keys in the session, the drawer's shell, the Shell tab and the list; and in a narrow window."""
    page = person.page                                                       # the page
    await page.eval(TO % "terminal"); await closed_by_x(person, seen, "x/session")
    await toggled(person, True); await closed_by_x(person, seen, "x/drawer")
    await page.eval(TO % "list"); await closed_by_x(person, seen, "x/list")
    await toggled(person, False)
    await click(person, SHELL_TAB); await until(page, IN_TAB_SHELL, 15)      # the Shell tab, its shell started
    await closed_by_x(person, seen, "x/tab")
    await command(page, "tab", {"tab": "session"}); await until(page, "!document.getElementById('term').hidden")
    await page.eval(TO % "terminal")
    await page.viewport(1000, 900); await asyncio.sleep(0.4)                 # a file takes the pane's place here
    await closed_by_x(person, seen, "x/narrow")
    await command(page, "open-file", {"path": "made-up.txt"})                # the same, then a key of the list
    await until(page, "!document.getElementById('filepane').hidden")
    await person.key("ArrowDown"); await asyncio.sleep(0.2)                  # the person went on there
    await click(person, CLOSE); await until(page, "document.getElementById('filepane').hidden")
    await asyncio.sleep(0.3)
    seen["x/narrow, then the list"] = await page.eval(WHERE)


async def given_back(person, _app) -> dict:
    """The panels, then the file pane, over a session that is open."""
    seen: dict = {}                                                          # per case
    await unfolded(person, ONE)                                              # its row pressed
    await until(person.page, live(ONE), HOLD_S + 8)
    await panels(person, seen)
    await files(person, seen)
    return seen


def test_a_panel_and_the_file_pane_give_the_keys_back(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("keys_back", "shell"), given_back)   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: Esc in a panel that puts the keys into the session though they were the list's (a letter typed next is
    # sent to it), or in the list though a terminal had them.
    assert {name: seen[name] for name in seen if "x/" not in name} == {
        "new/list": "list", "new/session": "terminal", "new/pressed": "terminal", "settings/list": "list",
        "settings/session": "terminal", "settings/pressed": "terminal", "new over settings": "list",
        "settings/drawer": "drawer"}
    # Catches: a press on the × that takes the keys from the terminal or the shell: what is typed next acts on the list.
    assert [seen[f"x/{name}"] for name in ("session", "drawer", "list", "tab")] == [
        ["terminal", "terminal"], ["drawer", "drawer"], ["list", "list"], ["tab", "tab"]]
    # Catches: the session's keys left in the list when the file that took its place goes; or taken from a person who
    # went on in the list.
    assert seen["x/narrow"] == ["list", "terminal"] and seen["x/narrow, then the list"] == "list"


async def moved(person, scene, to: str, loader: str) -> list:
    """The loader `loader`, held by the scene: where the keys are, a letter of the key map typed; then
    let go, one held step after the other, until its terminal is there under the key `to`."""
    page = person.page                                                       # the page
    await until(page, f"window.__ade.state().terminal.card?.kind === {loader!r}")  # its loader
    await asyncio.sleep(0.2)                                                 # drawn
    seen = [await page.eval(WHERE)]                                          # held for it
    await person.type("h")                                                   # typed too early
    there = f"(t => t.kind === 'attach' && t.alive && !t.card && t.session === {to!r})(window.__ade.state().terminal)"
    for _ in range(12):                                                      # a held step or two, bounded
        await command(page, "restart", {"session": scene.GO})                # the scene's trigger
        await asyncio.sleep(0.8)                                             # what it lets go
        if await page.eval(there):                                           # attached
            break
    await asyncio.sleep(0.3)                                                 # drawn
    return [*seen, await page.eval(there), await page.eval(PANEL), await page.eval(WHERE)]


async def woken(person, _app) -> list:
    """The lost row of a plain terminal, pressed: it is woken as a background row of its conversation."""
    await unfolded(person)                                                   # the manager
    await until(person.page, "window.__ade.state().rows.filter((r) => r.recorded).length === 2", 15.0)  # both drawn
    await click_row(person, recorded.LOST_I)                                 # pressed
    return await moved(person, recorded, recorded.WOKEN_I, "waking")


async def brought(person, _app) -> list:
    """A session of another terminal: its card's control pressed twice, the keys in the list before."""
    await unfolded(person)                                                   # the manager
    await pressed_twice(person, bring.HERE)                                  # its control
    return await moved(person, bring, bring.HERE_BG, "bringing")


@pytest.mark.parametrize("scene,how", [("recorded", woken), ("bring", brought)])
def test_a_session_under_a_new_key_has_the_keys_too(tmp_path, request, scene, how):
    # Catches: the keys left in the list because the row that comes back is not the one that was pressed.
    seen = run_pair(tmp_path, request, (scene,), how)                        # one run
    print(f"seen: {scene}: {json.dumps(seen)}")                              # before it is judged
    assert seen == ["loader", True, None, "terminal"]


async def another_cli(person, _app) -> dict:
    """The session the run before left, pressed; then Settings over it, from the list and from the session."""
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person, KEY)                                              # its row pressed
    await until(page, "window.__ade.screen().includes('state idle')", 15.0)  # its program answered
    await asyncio.sleep(0.2)                                                 # drawn
    seen["opened"] = await page.eval(WHERE)                                  # with nothing pressed
    await person.type("ok")                                                  # typed now
    seen["typed"] = await until(page, "window.__ade.screen().includes('> ok')")  # its own program has it
    await page.eval(TO % "list")                                             # the list's keys
    await esc(person, seen, "settings/list", lambda: person.key(","))
    await page.eval(TO % "terminal")                                         # the session's
    await esc(person, seen, "settings/session", lambda: click(person, "#topbar .tb-settings"))
    return seen


def test_the_same_for_a_session_of_another_coding_cli(tmp_path, request):
    # Catches: a rule that knows Claude Code's sessions alone.
    seen = run_pair(tmp_path, request, ("tests.fakes.clis.described",), another_cli)  # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    assert seen == {"opened": "terminal", "typed": True, "settings/list": "list", "settings/session": "terminal"}


async def at_once(person, key: str, there: str) -> dict:
    """The row `key` pressed and two letters typed at once, a letter of the key map and a plain one; then two more in the
    session, once `there` holds."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person)                                                   # the manager, the keys in the list
    await page.eval(TO % "list"); await page.eval(SLOW % "select")           # no press is answered at once from here on
    await click_row(person, key)                                             # pressed
    await person.type("h"); await person.type("x")                           # meant for the session
    seen["early"] = [await page.eval(WHERE), await page.eval(PANEL)]         # nothing came of them
    await until(page, there, HOLD_S + 15); await asyncio.sleep(0.2)          # its first screen, drawn
    seen["there"] = await page.eval(WHERE)                                   # with nothing pressed
    await person.type("ok")                                                  # typed now
    await asyncio.sleep(0.5)                                                 # echoed, if it reached it
    seen["got"] = [w for w in (await page.eval("window.__ade.screen()")).split() if w.endswith("ok")]  # all of it
    return seen


@pytest.mark.parametrize("scene, key, there", [
    ("keys_back", ONE, live(ONE)), ("tests.fakes.clis.described", KEY, "window.__ade.screen().includes('state idle')"),
], ids=["Claude Code", "another CLI"])
def test_letters_typed_right_after_the_press_leave_the_keys_to_the_session(tmp_path, request, scene, key, there):
    # Catches: a letter typed before the session is in the pane taken for «the person went on in the list»: the keys stay
    # there, and the next letters stop, hide or delete the session that was meant to read them.
    seen = run_pair(tmp_path, request, (scene,), lambda person, _app: at_once(person, key, there))  # one run
    print(f"seen: {json.dumps(seen)}")                                       # every value, before any is judged
    assert seen == {"early": ["list", None], "there": "terminal", "got": ["hxok"]}


async def over_the_list(person, _app) -> list:
    """A session of another terminal brought here by its card's control, which leaves the keys in the list; an arrow to the
    next row and one back before the app has heard of it, then its loader."""
    page, selected = person.page, "window.__ade.state().view.selected"        # the page; the selection
    await unfolded(person)                                                   # the manager
    await page.eval(SLOW % "bring")                                          # time for two arrows
    await pressed_twice(person, bring.HERE)                                  # its control
    await person.key("ArrowDown"); await until(page, f"{selected} !== {bring.HERE!r}")  # the list's own keys
    await person.key("ArrowUp"); await until(page, f"{selected} === {bring.HERE!r}")
    await until(page, "window.__ade.state().terminal.card?.kind === 'bringing'")  # held by the scene
    await asyncio.sleep(0.3)                                                 # drawn
    return [await page.eval(WHERE), await page.eval(selected)]


def test_an_arrow_while_a_session_is_brought_here_leaves_the_keys_in_the_list(tmp_path, request):
    # Catches: every key typed before a command is answered taken for one the key map holds back: the keys go to the pane
    # under the hands of a person who walks through the list.
    seen = run_pair(tmp_path, request, ("bring",), over_the_list)            # one run
    print(f"seen: {json.dumps(seen)}")                                       # before it is judged
    assert seen == ["list", bring.HERE]

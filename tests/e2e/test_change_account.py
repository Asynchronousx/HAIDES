"""The account's name over the session in front, pressed (`js/change_account`, over `js/whose`): the accounts of its CLI,
and the session that goes on with the one chosen, in headless Chrome on the fake app with three accounts of Claude Code
and one of Codex (`tests.fakes.clis.carrying` after `whole`).

1. At rest it looks as the plain words do. Under the pointer the sign and the words take one colour; nothing moves. A
   session of a CLI with one account has plain words: no hand, no role.
2. Pressed: the accounts under it, left edges on one line, the one in use ticked, one signed out that says so and opens
   its sign-in. Esc closes; the keys open it too; a reader hears a button with the account's whole name.
3. A session at rest goes in one press: its row says «moving…» once and is one row all the while, at its place, with its
   name; then the words name the other account. Back again is the same act.
4. A session that waits for an answer asks for a second press, which the line says; left alone the line has its name
   again. What is refused is said in one line and the row is as it was.
5. The short form is the same control, and where the session's name needs all the room the sign alone is. At 100 and
   140 %, in every width of the window, nothing of the line is cut or overlaps.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_change_account.py [--shots DIR]
"""
import json

import pytest

from tests.e2e.pair_rig import run_pair, unfolded
from tests.e2e.pane_page import command, settle
from tests.e2e.settings_page import click
from tests.e2e.test_row_hover import VARS, channels, hexed
from tests.e2e.test_window import until

pytestmark = pytest.mark.browser
SCENES = ("whole", "tests.fakes.clis.carrying")
WHOSE, MENU = "#whose", ".popup-menu.accounts"
NOW = """(() => { const e = document.querySelector('#whose'); if (!e || !e.getClientRects().length) return null;
  const own = (x) => x && x.getClientRects().length ? x : null, c = getComputedStyle(e), r = e.getBoundingClientRect(),
    sign = own(e.querySelector('.cli-sign')), box = (q) => { const x = own(document.querySelector(q));
      if (!x) return null; const b = x.getBoundingClientRect(); return [b.left, b.right]; };
  return {text: [...e.children].filter((x) => own(x) && !x.matches('.cli-sign')).map((x) => x.textContent).join(''),
    sign: !!sign, ink: c.color, signInk: sign && getComputedStyle(sign).color, cursor: c.cursor,
    role: e.getAttribute('role'), said: e.getAttribute('aria-label'), open: e.getAttribute('aria-expanded'),
    at: [r.left, r.right], y: [r.top, r.bottom], tab: e.tabIndex, marks: box('#marks'), ctl: box('#controls .ctl'),
    shell: box('.tab-shell'), name: ((n) => n.clientWidth / n.scrollWidth)(document.querySelector('.tab-session .tab-text')),
    form: ['short', 'bare', 'opens'].filter((k) => e.classList.contains(k))}; })()"""
LINES = f"""(() => {{ const m = document.querySelector('{MENU}'); if (!m || m.hidden) return null;
  const r = m.getBoundingClientRect(), under = m.querySelector('.said-under:not(.over)');
  return {{under: under && under.textContent, at: [r.left, r.top, r.right, r.bottom],
    lines: [...m.querySelectorAll('.popup-line')].map((e) => ({{words: (e.querySelector('.popup-words') || e).textContent,
      tick: !!e.querySelector('.popup-end .icon'), aside: (e.querySelector('.popup-dim') || {{}}).textContent || '',
      said: e.getAttribute('aria-label'), lit: e.classList.contains('lit')}}))}}; }})()"""
ROWS = """window.__ade.state().rows.map((r) => [r.key, r.name, r.words, r.source ?? ''])"""
SEEN = """(window.__seen = [], window.__stop = new MutationObserver(() => 0), (function look() { const s = window.__ade.state();
  const mine = s.rows.filter((r) => r.name === window.__name); window.__seen.push([mine.length, mine.map((r) => r.words)
    .join(), s.view.selected]); requestAnimationFrame(look); })(), 1)"""
GUIDE, CODEX, CALM = "0000000d", "codex/00000007", "a list of open questions"
SAID = "(document.querySelector('.menu-msg, #keymenu .msg, #keymenu [role=status]') || {}).textContent || ''"


def line(words: str) -> str:
    """The entry of the open menu whose words begin so."""
    return f"[...document.querySelectorAll('{MENU} .popup-line')].find((e) => e.textContent.startsWith({json.dumps(words)}))"


async def press(person, words: str) -> None:
    """A real press on that entry."""
    at = await person.page.eval(f"(() => {{ const r = {line(words)}.getBoundingClientRect();"
                                " return [r.left + r.width / 2, r.top + r.height / 2]; })()")
    await point(person, at, press=True)


async def point(person, at, press: bool = False) -> None:
    """The pointer there, and a press when asked."""
    kinds = ("mouseMoved", "mousePressed", "mouseReleased") if press else ("mouseMoved",)
    for kind in kinds:
        extra = {} if kind == "mouseMoved" else {"button": "left", "clickCount": 1}
        await person.page.send("Input.dispatchMouseEvent", {"type": kind, "x": at[0], "y": at[1], **extra})


async def front(person, key: str) -> None:
    """The session in front, its line drawn."""
    await command(person.page, "select", {"session": key})
    await until(person.page, f"window.__ade.state().view.selected === {json.dumps(key)}")
    await settle(0.4)


ALONE = """(async () => { const { getState, setState } = await import('./js/store.js'), real = getState();
  setState({ ...real, sources: real.sources.filter((one) => one.id === '' || one.cli !== real.sources[0].cli) });
  await new Promise((done) => setTimeout(done, 100)); const e = document.querySelector('#whose');
  const seen = [e.textContent, e.getAttribute('role'), e.classList.contains('opens'), e.tabIndex];
  setState(real); return seen; })()"""                                       # its CLI has the one account left, others stay


CARD = """(() => { const e = document.querySelector('.pane-card'), n = e.querySelector('.pane-card-count'),
  t = e.querySelector('.pane-card-title'), d = document.querySelector('#sessions .row.selected .dot');
  return {title: e.hidden ? null : t.textContent, y: t.getBoundingClientRect().top,
    spins: getComputedStyle(t, '::before').animationName,
    n: n.hidden ? null : n.textContent, room: n.getBoundingClientRect().height, heard: n.getAttribute('aria-hidden'),
    dot: d && [d.className, getComputedStyle(d, '::before').animationName, getComputedStyle(d, '::before').color]}; })()"""
COUNTS = """(async () => { const { getState, setState } = await import('./js/store.js'), since = Date.now() - 1500, seen = [];
  const wait = (ms) => new Promise((done) => setTimeout(done, ms)), real = getState();
  const put = (card) => setState({ ...getState(), terminal: { ...real.terminal, card } });
  const card = { kind: 'attaching', title: 'Going on with Claude Code \u00b7 mine\u2026', lines: [],
    opens: false, control: null, since };
  for (let i = 0; i < 30; i++) { put({ ...card }); await wait(100);
    if ((getState().terminal.card || {}).since === since) seen.push([Date.now() - since, %s]); }  // no push of the app's between
  put(null); await wait(100); seen.push([0, %s]); setState(real); return seen; })()""" % (CARD, CARD)


async def looks(person, _app) -> dict:
    """The control at rest, pointed at, open, by keys; a session with nothing to press."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await page.viewport(1440, 900); await settle(1)
    seen["vars"], seen["rest"] = await page.eval(VARS), await page.eval(NOW)
    seen["touch"] = await page.eval("""(() => { const e = document.createElement('i'); e.style.color = 'var(--touch)';
      document.body.append(e); const c = getComputedStyle(e).color; e.remove(); return c; })()""")
    seen["alone"] = await page.eval(ALONE)
    middle = [sum(seen["rest"]["at"]) / 2, sum(seen["rest"]["y"]) / 2]
    await point(person, middle); await settle(0.4)
    seen["hover"] = await page.eval(NOW); await person.shot("switch-01-pointer")
    await point(person, middle, press=True); await until(page, LINES); await settle(0.3)
    seen["menu"], seen["open"] = await page.eval(LINES), await page.eval(NOW)
    await point(person, [seen["menu"]["at"][0] + 20, seen["menu"]["at"][1] + 60]); await settle(0.2)
    await person.shot("switch-02-menu")
    await person.key("Escape"); await settle(0.2)
    seen["closed"] = [await page.eval(LINES), (await page.eval(NOW))["open"]]
    await page.eval("(document.querySelector('#whose').focus(), 1)"); await settle(0.2)
    seen["keys"] = await page.eval("document.querySelector('#keymenu').innerText.replace(/\\s+/g, ' ')")
    await person.key("Enter"); await until(page, LINES)
    seen["by_keys"] = await page.eval(LINES)
    await person.key("Escape"); await person.key("Escape"); await settle(0.3)
    seen["back"] = await page.eval("!!document.activeElement.closest('#term')")
    await front(person, CODEX)
    seen["codex"] = await page.eval(NOW)
    await person.shot("switch-03-one-account")
    return seen


def test_the_words_are_a_control_and_open_the_accounts(tmp_path, request):
    """One page; what it saw printed first."""
    seen = run_pair(tmp_path, request, SCENES, looks)
    print(json.dumps(seen, indent=1, ensure_ascii=False))
    rest, hover, dim = seen["rest"], seen["hover"], seen["vars"]["--dim"]
    assert (rest["text"], rest["role"], rest["cursor"], rest["tab"]) == ("personal", "button", "pointer", 0)
    assert rest["said"] == "Claude Code, personal: change account" and rest["open"] == "false"
    assert hexed(channels(rest["ink"])) == hexed(channels(rest["signInk"])) == dim  # its CLI's sign beside it, in one tone
    assert hover["ink"] == seen["touch"] != rest["ink"] and hover["at"] == rest["at"]
    menu = seen["menu"]
    assert [(one["words"], one["tick"], one["aside"]) for one in menu["lines"]] == [
        ("personal", True, ""), ("work", False, ""), ("client", False, "signed out")]
    # Under the words, moved left by what it needs to stay in the window: its first press' words are long here.
    assert menu["at"][0] <= rest["at"][0] + 1 and rest["at"][1] - 1 < menu["at"][2] < 1440 - 5
    assert abs(menu["at"][0] - rest["at"][0]) <= 1 or menu["at"][2] > 1440 - 12  # no further left than it must
    assert 0 < menu["at"][1] - rest["y"][1] <= 8
    assert seen["open"]["open"] == "true"
    assert hexed(channels(seen["open"]["ink"])) == seen["vars"]["--text"]    # bright, as every control whose menu is open
    assert [one["said"] for one in menu["lines"]][::2] == ["personal, in use", "client, signed out: opens its sign-in"]
    assert seen["closed"] == [None, "false"] and seen["back"]
    assert "accounts" in seen["keys"] and [one["lit"] for one in seen["by_keys"]["lines"]] == [True, False, False]
    assert seen["alone"][1:] == ["img", False, -1], seen["alone"]            # one account: read whole, no control
    plain = seen["codex"]
    assert (plain["text"], plain["role"], plain["cursor"], plain["form"]) == ("Codex", "img", "auto", [])


async def goes(person, _app) -> dict:
    """One at rest there and back; one that asks; one refused; the sign-in."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await page.viewport(1440, 900); await settle(1)
    row = next(one for one in await page.eval(ROWS) if one[1] == CALM)
    seen["before"] = await page.eval(ROWS)
    await front(person, row[0])
    await page.eval(f"(window.__name = {json.dumps(CALM)}, {SEEN})")
    await click(person, WHOSE); await until(page, LINES); await press(person, "work")
    await until(page, f"({ROWS}).some((r) => r[2] === 'moving\u2026')"); await settle(0.1)
    seen["card"] = await page.eval(CARD)
    seen["moving"] = await page.eval(NOW); await person.shot("switch-04-moving")
    await until(page, f"(({ROWS}).find((r) => r[1] === window.__name) || [])[3] === 'claude@work'", 20); await settle(0.6)
    seen["after"], seen["there"] = await page.eval(ROWS), await page.eval(NOW)
    seen["selected"] = await page.eval("window.__ade.state().view.selected"); await person.shot("switch-05-there")
    await click(person, WHOSE); await until(page, LINES); await press(person, "personal")
    await until(page, f"(({ROWS}).find((r) => r[1] === window.__name) || [])[3] === ''", 20); await settle(0.6)
    seen["home"], seen["counts"] = await page.eval(NOW), await page.eval(COUNTS)
    seen["seen"] = await page.eval("window.__seen.map((one) => one.slice(0, 2)).filter((one, i, all) => !i || "
                                   "JSON.stringify(one) !== JSON.stringify(all[i - 1]))")

    asks = next(one for one in await page.eval(ROWS) if one[1] == "tidy the retry test")
    await front(person, asks[0]); await click(person, WHOSE); await until(page, LINES)
    seen["wide"], seen["words"] = (await page.eval(LINES))["at"], (await page.eval(NOW))["at"]
    await press(person, "work"); await settle(0.2)
    seen["first"] = await page.eval(LINES); await person.shot("switch-06-second-press")
    seen["unmoved"] = await page.eval(ROWS)
    await until(page, f"(({LINES}) || {{}}).under === null", 8)  # left alone
    await press(person, "work"); await press(person, "work")
    await until(page, f"(({ROWS}).find((r) => r[1] === 'tidy the retry test') || [])[3] === 'claude@work'", 20)
    seen["asked"] = await page.eval(ROWS)

    lost = next(one for one in await page.eval(ROWS) if one[1] == "sort the archive by year")
    return {**seen, "lost": lost, **await refused(person)}


async def refused(person) -> dict:
    """The other account's CLI refuses: the row stays, one line says why. A signed-out account opens its sign-in."""
    page, seen = person.page, {}
    await command(page, "rename", {"session": "0000000d", "label": "the archive of the guide"}); await settle(0.4)
    await front(person, GUIDE); await click(person, WHOSE); await until(page, LINES); await press(person, "work")
    armed = seen["armed"] = await page.eval(LINES)
    if armed:                                                                # it was at work: its second press
        await press(person, "work")
    await until(page, "document.body.innerText.includes('Not moved')", 20)
    seen["refusal"] = await page.eval("document.body.innerText.match(/Not moved[^\\n]*/)[0]")
    await person.shot("switch-07-refused"); await settle(0.4)
    seen["stays"] = next(one for one in await page.eval(ROWS) if one[0] == GUIDE)
    await click(person, WHOSE); await until(page, LINES); await press(person, "client")
    await until(page, "(window.__ade.state().terminal || {}).kind === 'login'", 10)
    return {**seen, "login": True}


def test_a_session_goes_on_with_the_account_that_is_chosen(tmp_path, request):
    """One page; what it saw printed first."""
    seen = run_pair(tmp_path, request, SCENES, goes)
    print(json.dumps(seen, indent=1, ensure_ascii=False))
    names = lambda rows: [one[1] for one in rows]
    assert names(seen["after"]) == names(seen["before"])                     # the same rows, at the same places
    assert seen["there"]["text"] == "work" and seen["selected"].startswith("claude@work/")
    assert (seen["moving"]["role"], seen["moving"]["form"]) == ("img", [])   # nothing to press meanwhile
    card = seen["card"]
    assert card["title"] == "Going on with Claude Code \u00b7 work\u2026" and card["spins"] == "pane-card-spin", card
    assert card["dot"][:2] == ["dot moving", "pane-card-spin"] and card["dot"][2] != "rgba(0, 0, 0, 0)"  # its row too
    *during, after = seen["counts"]
    for ms, one in during:                                                   # no number in the first two seconds
        late = {"" if n < 3 else f"{n} s" for n in (ms // 1000, max(0, ms - 150) // 1000)}  # as the second turns
        assert one["n"] in late and one["heard"] == "true" and one["room"] >= 14, (ms, one)
    assert {one["n"] for _, one in during} >= {"", "3 s", "4 s"} and len({one["y"] for _, one in during}) == 1  # still
    assert after[1]["n"] is None and after[1]["title"] is None
    assert seen["home"]["text"] == "personal"
    assert all(count == 1 for count, _ in seen["seen"]), seen["seen"]        # one row at every frame
    assert [words for _, words in seen["seen"]].count("moving\u2026") == 2   # once each way
    first = seen["first"]
    assert first["lines"][1]["words"] == "work" and first["under"] == (
        "«tidy the retry test» waits for your answer: it stops here and goes on with work. Press again."), first
    assert first["at"][:3] == seen["wide"][:3] and first["at"][3] > seen["wide"][3]  # it grows downwards alone
    assert seen["wide"][0] <= seen["words"][0] + 1 < seen["wide"][2]         # under the words, moved left to stay whole
    assert seen["unmoved"] == seen["asked"] or names(seen["unmoved"]) == names(seen["asked"])
    assert seen["armed"]["under"] == ("«the archive of the guide» and 1 helper are at work: they stop here, and only the "
                                      "session goes on with work. Press again.")  # said before
    assert seen["refusal"] == "Not moved: this conversation cannot be read. It is here as it was; try again in a moment."
    assert seen["stays"][3] == "" and seen["stays"][2] != "moving\u2026" and seen["login"]


async def widths(person, _app) -> dict:
    """Two widths of the bar at two zooms, in three windows, and the menu in each."""
    page, seen = person.page, {}
    await unfolded(person, GUIDE); await settle(1)
    for bar, zoom in ((240, 100), (336, 100), (240, 140), (336, 140)):
        await command(page, "widths", {"bar": bar}); await command(page, "zoom", {"percent": zoom})
        for width in (1920, 1440, 820):
            await page.viewport(width, 900); await settle(0.6)
            now = seen[f"{bar}-{zoom}-{width}"] = await page.eval(NOW)
            if now:
                await click(person, WHOSE); await until(page, LINES); await settle(0.2)
                now["menu"] = await page.eval(LINES)
                await person.shot(f"switch-08-{bar}-{zoom}-{width}"); await person.key("Escape"); await settle(0.2)
    return seen


def test_it_stands_in_every_width(tmp_path, request):
    """Never over a tab, a mark or a control; its menu whole in the window; the sign alone where the name needs the room."""
    seen = run_pair(tmp_path, request, SCENES, widths)
    print(json.dumps(seen, indent=1, ensure_ascii=False))
    for name, now in seen.items():
        width = int(name.rpartition("-")[2])
        if now is None:                                                      # no room for the sign either
            continue
        assert "opens" in now["form"] and now["said"] == "Claude Code, personal: change account", name
        assert now["ctl"] is None or now["at"][1] <= now["ctl"][0], name
        assert now["shell"] is None or now["at"][0] >= now["shell"][1], name
        if "menu" in now:
            left, _, right, _ = now["menu"]["at"]
            assert left >= 0 and right <= width and len(now["menu"]["lines"]) == 3, name
    whole = [name for name, now in seen.items() if now and not {"short", "bare"} & set(now["form"])]
    assert {"240-100-1920", "336-100-1920", "240-100-1440", "336-100-1440", "240-140-1920", "336-140-1920"} <= set(whole)
    # In the narrow window the session's name comes first (12 of its 19 letters at least): the sign alone where they need
    # the room, or nothing, for the accounts are in its row's menu and under the person icon too.
    assert all(now["name"] >= 12 / 19 for name, now in seen.items() if now and name.endswith("-820"))
    assert "bare" in seen["240-100-820"]["form"]

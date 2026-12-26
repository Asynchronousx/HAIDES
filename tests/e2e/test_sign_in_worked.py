"""What the window says of a sign-in that worked, in headless Chrome on the fake app (scenes `signed_out`, then
`login_ends_well`: Codex's login ends at the first byte typed into it, with its person signed in). The owner on 26
December: «When we sign in into an account, we have ZERO feedback […] a green advertisement in the bottom pane with the
ready icon (retro/minimal) to confirm the user that we've logged in. Green in palette with haides».

W1. The line at the bottom says «signed in to Codex» once the login has ended, after the family's check, both in the green
    of «ready» as a word takes it, readable on the ground (4.5:1), in both looks, with the quick commands closed and
    open; it is as high as the quick commands and its sign level with its words. A warning stays yellow, with no sign.
W2. It stays longer than a message's five seconds, for its person may be in the browser: the press that brings the window
    back leaves it, the next one takes it, and so does a key. The next message has neither its colour nor its sign.
W3. What a person copied is said in the same green, for five seconds.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_sign_in_worked.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_account_menu import IN_TERM, LOGIN                       # the pane's probes
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SCENES = ("whole", "tests.fakes.clis.signed_out", "tests.fakes.clis.login_ends_well")
GUIDE = "0000000d"                                                           # a row that attaches
SAID = "document.querySelector('#keymenu .said').textContent"                # the message line
WORDS = "signed in to Codex"                                                 # what it says then
SAY = "import('./js/keymenu.js').then((m) => (m[{!r}]({!r}), 1))"            # as a module of the page says it
LOOK = """(() => { const said = document.querySelector('#keymenu .said'), icon = said.querySelector('.icon'), root = getComputedStyle(document.documentElement);
  const c = document.createElement('canvas').getContext('2d', {willReadFrequently: true}), rgb = (v) => { c.fillStyle = v; c.fillRect(0, 0, 1, 1); return [...c.getImageData(0, 0, 1, 1).data].slice(0, 3); };
  const lit = (v) => rgb(v).map((x) => x / 255).map((x) => x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4).reduce((a, x, i) => a + x * [0.2126, 0.7152, 0.0722][i], 0);
  const against = (a, b) => { const [x, y] = [lit(a), lit(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
  const colour = getComputedStyle(said).color, words = document.createRange(); words.selectNodeContents(said.lastChild || said);
  const mid = (r) => (r.top + r.bottom) / 2, line = document.getElementById('keymenu').getBoundingClientRect();
  let under = said; while (getComputedStyle(under).backgroundColor === 'rgba(0, 0, 0, 0)') under = under.parentElement;  // the ground it is read on
  return {text: said.textContent, colour: rgb(colour), wanted: rgb(`color-mix(in srgb, ${root.getPropertyValue('--ready')} 85%, ${root.getPropertyValue('--text')})`),
    yellow: rgb(`color-mix(in srgb, ${root.getPropertyValue('--yellow')} 85%, ${root.getPropertyValue('--text')})`),
    reads: against(colour, getComputedStyle(under).backgroundColor), ground: rgb(getComputedStyle(under).backgroundColor),
    tint: rgb(`color-mix(in srgb, ${root.getPropertyValue('--ready')} 12%, ${root.getPropertyValue('--ground')})`),
    sign: icon && icon.dataset.icon, drawn: icon && icon.outerHTML, apart: icon && Math.abs(mid(icon.getBoundingClientRect()) - mid(words.getBoundingClientRect())),
    before: icon && icon.getBoundingClientRect().right <= words.getBoundingClientRect().left, high: line.height, low: innerHeight - line.bottom}; })()"""


async def signs_in(page, person) -> None:
    """Codex's login opened as every place of the page opens it, and ended by its person."""
    await page.eval("import('./js/account_login.js').then((m) => m.openLogin('codex'))")
    await until(page, f"{LOGIN} && {IN_TERM}", 10.0); await settle(0.3)
    await person.key("Enter"); await until(page, f"{SAID} === {json.dumps(WORDS)}", 10.0); await settle(0.3)


async def walk(person, _app) -> dict:
    """W1 to W3."""
    page, seen = person.page, {"looks": {}}
    await unfolded(person, GUIDE)
    for bar, style in (("asked", "retro"), ("always", "minimal")):           # each once: two ends of a sign-in
        assert (await command(page, "setting", {"name": "quick_commands", "value": bar}))["ok"]
        assert (await command(page, "style", {"value": style}))["ok"]        # the two hands of every sign
        await signs_in(page, person)
        seen["looks"][f"{bar} {style}"] = await page.eval(LOOK); await person.shot(f"signed-in-{style}")
        if bar == "asked":                                                   # W2
            await settle(5.4); seen["stays"] = await page.eval(SAID)         # longer than a message
            await page.eval("(window.dispatchEvent(new Event('focus')), 1)")  # the browser is left for the window
            await page.mouse(720, 450); await settle(0.1); seen["brought back"] = await page.eval(SAID)
            await settle(0.6); await page.mouse(720, 450); await settle(0.1); seen["pressed"] = await page.eval(SAID)
        else:
            await person.key("Shift"); await settle(0.1); seen["key"] = await page.eval(SAID)
    await page.eval(SAY.format("done", "path copied")); await settle(0.2); seen["copied"] = await page.eval(LOOK)  # W3
    await page.eval(SAY.format("say", "made-up warning")); await settle(0.2); seen["warned"] = await page.eval(LOOK)
    await page.eval(SAY.format("done", "path copied")); seen["goes"] = await until(page, f"!{SAID}", 6.5)
    return seen


def test_a_sign_in_that_worked_is_said_in_green(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, SCENES, walk)                         # one run
    print(json.dumps({**seen, "looks": {k: {**v, "drawn": len(v["drawn"] or "")} for k, v in seen["looks"].items()}}, ensure_ascii=False))
    for name, look in {**seen["looks"], "copied": seen["copied"]}.items():
        # Catches: no word at all; a yellow or a plain one; a green nobody can read, or on no ground of its own; a sign
        # that is missing or hangs.
        assert look["text"] == (WORDS if name != "copied" else "path copied") and look["sign"] == "check" and look["before"], (name, look)
        assert look["colour"] == look["wanted"] and look["reads"] >= 4.5 and look["apart"] <= 1.5, (name, look)
        assert look["ground"] == look["tint"], (name, look)
        assert look["high"] == 36 and look["low"] == 0, (name, look)         # as the quick commands' own line
    # Catches: one hand's drawing in the other's look.
    assert seen["looks"]["asked retro"]["drawn"] != seen["looks"]["always minimal"]["drawn"], seen["looks"]
    # Catches: an answer that is gone when its person comes back from the browser, or goes by the press that brings the
    # window back; one that never goes.
    assert (seen["stays"], seen["brought back"], seen["pressed"], seen["key"]) == (WORDS, WORDS, "", ""), seen
    # Catches: a warning that is green, or that has a sign, after a good word.
    assert seen["warned"]["colour"] == seen["warned"]["yellow"] and seen["warned"]["sign"] is None and seen["goes"], seen["warned"]

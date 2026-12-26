"""The start of New session is never out of sight (`js/new_box`, `js/new_values`, panel_new.css), in headless Chrome on
the fake app. No session is started; no coding CLI is run.

F1. (`five_accounts`) As the panel opens, with each of its lists open, with a prompt of six lines, and with a list open
    over that prompt: `esc close` and the start stand whole in the pane, together at the right end of their line. An open
    list shows three of its rows at least, whole. In a tall window, in a low one, at zoom 140 and 200, in a narrow pane.
F2. A list opens under its own line: the line that was pressed and all over it stay where they are; closed again,
    everything stands where it stood.
F3. (`folders`, a pane under 480 px) A long folder loses its middle, whole in its hint, and no value is drawn past the
    box; a line that is too short for two values breaks between them.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_new_session_foot.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.new_session_page import NEW, holds, press_folder, press_line  # the panel: a wait on it, its values
from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
SIZES = ((1440, 900, 100), (1440, 900, 140), (1920, 1152, 140), (1280, 720, 100), (1440, 600, 100), (1440, 900, 200),
         (740, 700, 100))                                                    # px, px, %
OPEN = "(document.dispatchEvent(new CustomEvent('ade:panel', {detail: 'new'})), 1)"  # `+`
SEEN = """(() => { const q = (s) => document.querySelector('#panel ' + s), r = (e) => e.getBoundingClientRect();
  const p = r(document.querySelector('#panel')), whole = (e) => { const b = r(e), x = b.left + b.width / 2, y = b.top + b.height / 2,
    top = document.elementFromPoint(x, y); return b.top >= p.top - 0.5 && b.bottom <= p.bottom + 0.5 && !!top && (e === top || e.contains(top)); };
  const go = q('.act.start'), esc = q('.act.cancel'), box = r(q('.new-box')), low = r(q('.new-low'));
  const rows = [...document.querySelectorAll('#panel :is(.folder-name, .choice-list .choice-btn, .model-line)')].filter((e) => e.offsetParent);
  return { start: whole(go), close: whole(esc), prompt: whole(q('.first-prompt')) || r(q('.first-prompt')).height > p.height / 3,
    together: Math.abs(r(esc).top + r(esc).height / 2 - r(go).top - r(go).height / 2) <= 1 && r(go).left - r(esc).right < 12 && box.right - r(go).right < 20,
    rows: rows.length, seen: rows.filter(whole).length, wide: [...document.querySelectorAll('#panel .choice-fold')].filter((e) => e.offsetParent)
      .every((e) => r(e).right <= box.right && r(e.lastElementChild).right <= r(e).right + 0.5), top: Math.round(box.top) }; })()"""
PLACES = """(() => Object.fromEntries([['top', '.new-top'], ['low', '.new-low'], ['prompt', '.prompt-box'], ['start', '.act.start']]
  .map(([name, what]) => [name, Math.round(document.querySelector('#panel ' + what).getBoundingClientRect().top)])))()"""


async def stands(person, _app) -> dict:
    """F1 at every size, then F2 at the first."""
    page, seen = person.page, {}                                             # the page; per step
    await unfolded(person, "0000000d")                                       # the manager, a session selected
    for width, height, percent in SIZES:
        await page.viewport(width, height); await command(page, "zoom", {"percent": percent}); await settle(0.6)
        await page.eval(OPEN); await holds(page, "p.lines.length > 2"); await settle(0.8)  # answered
        size = f"{width}x{height} at {percent}"; seen[size] = await page.eval(SEEN)
        await person.shot(f"new-session-{width}-{height}-{percent}")
        for words in ("", "six lines"):                                      # an empty prompt, then a long one
            if words:
                await page.eval("document.querySelector('.first-prompt').focus()")
                await page.send("Input.insertText", {"text": "\n".join(["a line of the prompt"] * 6)}); await settle(0.2)
                seen[f"{size}, {words}"] = await page.eval(SEEN)
            for name in ("in", "with", "model"):                             # each list, one after the other
                if (await page.eval(NEW))["open"] != name:
                    await page.eval(f"(document.querySelector('#panel .choice-fold[data-row={name}]').click(), 1)")
                await holds(page, f"p.open === '{name}'"); await settle(0.4)
                seen[f"{size}, {words} {name}"] = await page.eval(SEEN)
                await person.shot(f"new-session-{width}-{height}-{percent}-{words[:3]}{name}")
        await page.eval("(document.querySelector('.first-prompt').value = '', 1)")
        await person.key("Escape"); await person.key("Escape"); await until(page, "document.getElementById('panel').hidden")
    await page.viewport(1440, 900); await command(page, "zoom", {"percent": 100}); await settle(0.5)
    await page.eval(OPEN); await holds(page, "p.open === 'with'"); await page.eval("document.querySelector('.first-prompt').focus()")
    await person.key("Escape"); await settle(0.3); places = [await page.eval(PLACES)]
    for name in ("in", "with", "model"):                                     # F2: open, closed
        for _ in range(2):
            await press_line(person, name); await settle(0.3); places.append(await page.eval(PLACES))
    return {"sizes": seen, "places": places}


def test_the_start_is_in_sight_whatever_the_panel_holds(tmp_path, request):
    """F1 and F2, one run."""
    seen = run_pair(tmp_path, request, ("whole", "tests.fakes.clis.five_accounts"), stands)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for size, one in seen["sizes"].items():
        # Catches: a start under the pane's edge or under a list; its neighbour on another line; a value drawn over the frame.
        assert one["start"] and one["close"] and one["together"] and one["wide"], (size, one)
        # Catches: a list so low that nothing can be chosen in it, or one that pushes the prompt out.
        assert one["seen"] >= min(3, one["rows"]), (size, one)
        assert "six" in size or one["prompt"] or one["seen"] <= 3, (size, one)  # three rows go before the prompt
    rest, *steps = seen["places"]
    for name, opened, closed in zip(("in", "with", "model"), steps[::2], steps[1::2]):
        # Catches: a pressed word that moves from under the pointer; a panel that stands elsewhere after a look.
        assert opened["top"] == rest["top"] and closed == rest, (name, rest, opened, closed)
    assert (steps[4]["low"], steps[4]["prompt"]) == (rest["low"], rest["prompt"]), (rest, steps[4])  # `model`: over its list


async def cut(person, _app) -> dict:
    """F3: the long folder chosen, in a narrow pane."""
    page = person.page                                                       # the page
    await until(page, "window.__ade.state().panels.folders.length === 15")   # the scene's rows
    long = await page.eval("window.__ade.state().panels.folders.map((f) => f.shown).sort((a, b) => b.length - a.length)[0]")
    seen = {"long": long}
    for width in (740, 1440):
        await page.viewport(width, 900); await page.eval(OPEN); await holds(page, "p.open === null || true"); await settle(0.5)
        await press_folder(person, long); await settle(0.5)
        seen[width] = await page.eval("""(() => { const e = document.querySelector('#panel .choice-fold[data-row=in]');
          return { words: e.querySelector('.choice-value').textContent, hint: e.title, box: document.querySelector('.new-box').offsetWidth }; })()""")
        seen[width]["seen"] = await page.eval(SEEN)
        await person.shot(f"new-session-long-folder-{width}"); await person.key("Escape")
    return seen


def test_a_long_folder_loses_its_middle_there(tmp_path, request):
    """F3, one run."""
    seen = run_pair(tmp_path, request, ("folders",), cut)
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value
    narrow, wide = seen[740], seen[1440]
    # Catches: a folder cut at its end, where two of them differ; one that nobody can read whole; the frame overrun.
    assert narrow["words"].startswith("~/") and "…" in narrow["words"] and narrow["words"][-3:] == seen["long"][-3:], narrow
    assert narrow["hint"] == wide["hint"] == seen["long"] and narrow["seen"]["wide"] and narrow["seen"]["start"], narrow

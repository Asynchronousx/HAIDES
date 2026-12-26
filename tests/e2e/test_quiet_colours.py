"""The quiet colours («colour says one thing», chosen on pictures). On the fake app with the scene `whole` (the guide:
two subagents in its strip; no layer installed) in headless Chrome, at two conditions (the page's defaults at 1440×900;
dark, Hack Nerd Font Mono 12 px, zoom 90 and round corners at 1920×1080), read with `getComputedStyle`: the labels
are bold words in the text colour with no fill, «n need you» orange in the normal weight, the pane has no outline and
a 1 px line under the line over the session, in the accent while the terminal has the keys (read there), the selected
row is the raised ground with a 2 px marker in the accent and its aura, its name bold, the strip's shown entry bold with
no fill (a layer's own parts are its own checks'). On the Diff tab nothing takes another colour. No session is started.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_quiet_colours.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command                                      # a command as a click sends it
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # «write the api guide»: its strip
PERSON = [("palette", {"name": "dark"}), ("font", {"family": "Hack Nerd Font Mono"}), ("size", {"px": 12}),
          ("zoom", {"percent": 90}), ("corners", {"value": "round"})]       # the settings in use
DRAWN = """(() => { const css = (s) => (e => e && getComputedStyle(e))(document.querySelector(s));
  const one = (s) => { const c = css(s); return c && {bg: c.backgroundColor, fg: c.color, weight: c.fontWeight,
    pad: c.paddingLeft, shadow: c.boxShadow}; };
  const pane = css('#pane'), tabs = css('#tabs'), strip = css('#strip');  // (no border: its colour is the text's)
  return {label: one('.label-sessions'), files: one('.label-files'), need: one('.label-need'),
    pane: [pane.borderTopWidth, pane.borderTopColor], under: [tabs.borderBottomWidth, tabs.borderBottomColor],
    strip: [strip.borderTopWidth, strip.borderTopColor], word: one('.tab.shown .tab-text'),
    row: one('#sessions .row.selected'), name: one('#sessions .row.selected .name'),
    second: one('#sessions .row.selected .line + .line'), dot: one('#sessions .row.selected .dot'),
    entry: one('#strip .entry.on'), tab: document.getElementById('pane').dataset.tab}; })()"""
STILL = "!document.getAnimations().some((a) => a instanceof CSSTransition)"  # no word on its way to a colour (120 ms)


ROLE = ("((name) => { const d = document.createElement('div'); d.style.color = `var(--${name})`; document.body.append(d); "
        "const c = getComputedStyle(d).color; d.remove(); return c; })")     # a role variable as the page draws it


async def roles(page) -> dict:
    """The role variables the palette set, as computed colours (the raised ground included)."""
    names = ("ground", "raised", "text", "dim", "line", "orange", "accent")  # the roles read here
    return {name: await page.eval(f"{ROLE}({name!r})") for name in names}   # rgb(...) each


async def drawn(page, tab: str) -> dict:
    """The parts as drawn, once the tab is `tab`, the strip drew and every word has its colour."""
    entry = "d.entry" if tab == "session" else "true"                        # the strip stands on the Session tab alone
    return await until(page, f"(d => d.tab === {tab!r} && {entry} && {STILL} && d)({DRAWN})", 15.0)  # every part drawn


async def both_tabs(person, seen: dict, condition: str) -> None:
    """The parts as drawn on each tab, the keys in the terminal at first."""
    page = person.page                                                       # the page
    await until(page, "(document.dispatchEvent(new CustomEvent('ade:focus', {detail: 'terminal'})), !!document.activeElement && !!document.activeElement.closest('#term'))", 15)  # the keys in the terminal, at both conditions
    seen[f"{condition}/session"] = await drawn(page, "session")              # the Session tab
    await command(page, "tab", {"tab": "diff"})                              # the Diff tab
    seen[f"{condition}/diff"] = await drawn(page, "diff")
    await command(page, "tab", {"tab": "session"})                           # back


async def checks(person, _app) -> dict:
    """Both tabs at both conditions."""
    page, seen = person.page, {}                                             # the page; what was found
    await unfolded(person, GUIDE)                                            # 1440×900, the guide selected
    seen["roles-1440"] = await roles(page)                                   # the built-in palette's roles
    await both_tabs(person, seen, "1440")                                    # the page's defaults
    for name, args in PERSON:                                                # the settings in use
        await command(page, name, args)                                      # as the panel sends them
    await page.viewport(1920, 1080)                                          # the person's window
    await until(page, "Math.abs(parseFloat(getComputedStyle(document.documentElement).getPropertyValue('--zoom')) - 0.9) < 0.001")
    seen["roles-1920"] = await roles(page)                                   # dark's roles
    await both_tabs(person, seen, "1920")                                    # the settings in use
    return seen                                                              # for the assertions


def expected(role: dict, big: bool) -> dict:
    """The values; `big` the settings in use (zoom 90). Written out here, never read from the page."""
    clear = "rgba(0, 0, 0, 0)"                                               # no fill
    return {"label": [clear, role["text"], "700", "0px"], "files": [clear, role["text"], "700"],
            "need": [clear, role["orange"], "400"], "pane": ["0px", role["text"]], "under": ["1px", role["accent"]],
            "word": [role["text"], "700"], "row": [role["raised"], (         # the accent's marker, then its aura, as computed
                "rgb(102, 217, 239) 2px 0px 0px 0px inset, color(srgb 0.4 0.85098 0.937255 / 0.6) 3px 0px 4px -1px inset"
                if big else "rgb(16, 184, 184) 2px 0px 0px 0px inset, color(srgb 0.0627451 0.721569 0.721569 / 0.6) "
                "3px 0px 4px -1px inset")],
            "name": [role["text"], "700"], "second": role["dim"], "dot": role["accent"],
            "entry": [clear, role["text"], "700"]}


def taken(d: dict) -> dict:
    """The drawn parts in the shape of `expected`."""
    one = lambda e, *keys: [e[k] for k in keys]                              # some values of one part
    return {"label": one(d["label"], "bg", "fg", "weight", "pad"), "files": one(d["files"], "bg", "fg", "weight"),
            "need": one(d["need"], "bg", "fg", "weight"), "pane": d["pane"], "under": d["under"],
            "word": one(d["word"], "fg", "weight"), "row": one(d["row"], "bg", "shadow"),
            "name": one(d["name"], "fg", "weight"), "second": d["second"]["fg"], "dot": d["dot"]["fg"],
            "entry": one(d["entry"], "bg", "fg", "weight")}


def test_the_quiet_colours(tmp_path, request):
    """At both conditions, on both tabs."""
    seen = run_pair(tmp_path, request, ("whole",), checks)                   # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    for condition, big in (("1440", False), ("1920", True)):                # the two conditions
        role = seen[f"roles-{condition}"]                                    # that palette's roles
        # Catches: a label with a fill, «n need you» bold, an outline, a coloured line under the tabs, an inverse row, a
        # filled strip entry (the person chose the quiet look).
        assert taken(seen[f"{condition}/session"]) == expected(role, big), condition
        # Catches: a tab told by a colour.
        diff = taken(seen[f"{condition}/diff"])                              # the Diff tab
        assert (diff["pane"], diff["word"]) == (["0px", role["text"]], [role["text"], "700"]), condition
        assert (diff["label"], diff["row"]) == (expected(role, big)["label"], expected(role, big)["row"]), condition
        # Guards: the strip's line, `line` 1 px.
        assert seen[f"{condition}/session"]["strip"] == ["1px", role["line"]]

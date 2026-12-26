"""The Sessions head made roomy (the person: «the bar got crowded. the needs you writing gets obscured and the / should
be substituted with a zoom lens»), in headless Chrome at 1440×900 on the fake app with the scene `head_need` (fourteen
rows, twelve need you). Every press is a real one; no session is started.

1. At the narrowest width the drag allows (240 px), at the default (360 px) and at the widest at this window (460 px),
   with 12, 2 and no session needing you: «n need you» keeps its number whole (nothing of it cut, inside the head);
   the controls drawn keep their 24 px boxes inside the head, the arrow at its right end. When the line is short the
   words go before the number (the box then shows the number alone, its title the full words); the oldest wait goes
   first, then the air between the parts, then the count, then the words, then the pencil, then the history's icon (the
   boxes' air before these: `test_head_room`); `+`, the lens, the robot and the arrow stay, all six at the default width; the label is never cut and keeps its letter gap; the
   arrow ends on the head's content edge, 12 px in.
2. At 360 px with 12 needing you (room for the words, not for the count beside them), the count gives way before the
   words: «12 need you» stays whole and the count goes.
4. With nobody needing you at 360 px, the label is 14 px (one pixel above the body) and leaves no room for the count
   beside it: the count sits in the label's hint (`14 sessions`), as it does at 240 px.
3. The filter's control is a lens: a drawing (no glyph), its title «Search the sessions (/)»; `/` in the list still
   opens the filter's line.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_head_roomy.py [--shots DIR]
"""
import json                                                                  # every value, printed
import re                                                                    # a wait's words

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_edit_mode import to_list                                 # the list's keys
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.head_need import CALM, WAITING                       # the scene's rows

pytestmark = pytest.mark.browser                                             # collected only with --e2e
HEAD = """(() => { const h = document.querySelector('#sessions .section-head'), r = h.getBoundingClientRect();
  const shown = (e) => !!e && e.getClientRects().length > 0 && e.getBoundingClientRect().width > 0;
  const inside = (b) => b.left >= r.left - 0.5 && b.right <= r.right + 0.5;
  const need = h.querySelector(':scope > .label-need'), wait = h.querySelector(':scope > .need-waited');
  const count = h.querySelector(':scope > .dim'), label = h.querySelector(':scope > .label-sessions');
  const ctls = [...h.querySelectorAll('.ctl')].filter(shown), last = ctls[ctls.length - 1].getBoundingClientRect();
  return {bar: Math.round(document.getElementById('bar').getBoundingClientRect().width),
    need: shown(need) ? {text: need.innerText.trim(), title: need.title, whole: need.scrollWidth <= need.clientWidth,
      inside: inside(need.getBoundingClientRect())} : null,
    wait: shown(wait) ? wait.innerText.trim() : null, count: shown(count) ? count.innerText.trim() : null,
    label: [label.innerText.trim(), label.scrollWidth <= label.clientWidth], hint: label.title,
    ctls: ctls.map((c) => [c.getAttribute('aria-label'), Math.round(c.getBoundingClientRect().width),
      Math.round(c.getBoundingClientRect().height), inside(c.getBoundingClientRect())]),
    end: Math.round(r.right - last.right), pad: parseFloat(getComputedStyle(h).paddingRight)}; })()"""  # the head as
# drawn: words, controls, its end, its right side
LENS = """(() => { const c = document.querySelector('#sessions .section-head .filter-ctl'); if (!c) return null;
  const svg = c.querySelector('svg.icon');
  return {text: c.textContent, title: c.title, label: c.getAttribute('aria-label'), icon: !!svg,
    strokes: svg ? svg.querySelectorAll('path, circle').length : 0}; })()"""    # the filter's control as drawn
LINE_OPEN = ("(l => !!l && !l.hidden && document.activeElement === document.querySelector('#sessions .filter-field'))"
             "(document.querySelector('#sessions .filter-line'))")         # the line open, its field with the keys
NARROW, DEFAULT, WIDE = 240, 360, 460                                        # the drag's floor; the sheet's; the cap here


async def at_width(person, width: int, name: str, kept: bool = True) -> dict:
    """The bar at `width` (sent as the drag sends it, unless it is the sheet's own), the head measured, a picture."""
    page = person.page                                                       # the page
    if kept:                                                                 # a width the person chose
        assert (await command(page, "widths", {"bar": width}))["ok"]
    await until(page, f"Math.round(document.getElementById('bar').getBoundingClientRect().width) === {width}", 5.0)
    await settle(0.6)                                                        # the head laid out at its new room
    await person.shot(f"head-roomy-{name}")                                  # the look, for the person
    return await page.eval(HEAD)                                             # as drawn


async def need_down_to(page, keys, need: int) -> None:
    """Stop `keys` (calm from the next read) and wait until the head is pushed with `need`."""
    for key in keys:                                                         # each row
        assert (await command(page, "stop", {"session": key}))["ok"]         # the scene's stop: calm
    await until(page, f"window.__ade.state().need_you === {need}", 10.0)     # pushed
    await settle(0.6)                                                        # drawn


async def checks(person, _app) -> dict:
    """Three rounds of three widths (12, 2 and no session needing you); the lens and `/`."""
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person)                                                   # the manager, the focus in the list
    await until(page, "window.__ade.state().need_you === 12 && !!window.__ade.state().waited", 10.0)  # all pushed
    await settle(0.8)                                                        # drawn
    seen["12@360"] = await at_width(person, DEFAULT, "01-12-default", kept=False)  # the sheet's own width
    seen["12@240"] = await at_width(person, NARROW, "02-12-narrowest")
    seen["12@460"] = await at_width(person, WIDE, "04-12-wide")
    await need_down_to(page, WAITING[:10], 2)                                # two need you
    seen["2@460"] = await at_width(person, WIDE, "05-2-wide", kept=False)
    seen["2@360"] = await at_width(person, DEFAULT, "06-2-default")
    seen["2@240"] = await at_width(person, NARROW, "07-2-narrowest")
    await need_down_to(page, WAITING[10:], 0)                                # nobody needs you
    seen["0@240"] = await at_width(person, NARROW, "08-0-narrowest", kept=False)
    seen["0@360"] = await at_width(person, DEFAULT, "09-0-default")
    seen["0@460"] = await at_width(person, WIDE, "10-0-wide")
    seen["lens"] = await page.eval(LENS)                                     # the filter's control
    await to_list(page); await person.key("/")                               # `/` in the list
    seen["slash"] = bool(await until(page, LINE_OPEN, 5.0))                  # the line opened, its field focused
    await person.shot("head-roomy-11-slash-opens-the-line")
    seen["rows"] = len(WAITING) + len(CALM)                                  # the count the head says
    return seen


def test_the_head_keeps_need_you_whole_and_searches_with_a_lens(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("head_need",), checks)               # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    controls = ["New session (n)", "Edit the list: rename and hide (m)", "History: the hidden sessions (h)",
                "Search the sessions (/)", "Which CLIs are listed (a)", "Hide the left bar"]  # the head's six, left to right
    left = [controls, [controls[0], *controls[3:5], "Edit the list, or its history", controls[5]]]  # all; dots for two of them
    wait = re.compile(r"^· \d+m$")                                           # `· 12m`: the oldest wait's words
    for case in ("12@240", "2@240", "12@360", "2@360", "12@460", "2@460"):  # narrowest first
        h, n = seen[case], case.split("@")[0]                                # as measured; how many need you
        # Catches: «n need you» cut (an ellipsis inside it, or pushed past the head's end) at a width the drag allows.
        assert h["need"] is not None and h["need"]["whole"] is True and h["need"]["inside"] is True, case
        assert h["need"]["text"] in (n, f"{n} need you"), case               # the number, whole, and maybe its words
        # Catches: the number alone with nothing saying what it counts.
        assert h["need"]["title"].startswith(f"{n} need you"), case
        # Catches: the wait kept while the words went (the wait goes first).
        assert h["need"]["text"] != n or h["wait"] is None, case
        assert h["wait"] is None or wait.match(h["wait"]), case
        # Catches: a control narrowed or pushed out by the words, the arrow away from the head's right end.
        assert [c[0] for c in h["ctls"]] in left and all(c[1:] == [24, 24, True] for c in h["ctls"]), case
        assert h["end"] == h["pad"], case
    for case in ("0@240", "0@360", "0@460"):                                 # nobody needs you: nothing said
        h = seen[case]                                                       # as measured
        assert h["need"] is None and h["wait"] is None \
            and h["count"] == (str(seen["rows"]) if case == "0@460" else None), case  # beside the label only where there is room: at 460 px; at 360 and 240 px it is in the label's hint
        assert h["hint"] == f"{seen['rows']} sessions", case                 # the count in the label's hint, at every width
        assert [c[0] for c in h["ctls"]] == (left[1] if case == "0@240" else controls) and all(c[1:] == [24, 24, True] for c in h["ctls"]), case
    # Catches: words given away where there is room: at the widest every word is drawn; at the default the words.
    for case in ("12@460", "2@460"):                                         # the widest width at this window
        n = case.split("@")[0]                                               # how many
        assert seen[case]["need"]["text"] == f"{n} need you" and seen[case]["wait"] is not None, case
        assert seen[case]["count"] == str(seen["rows"]), case
    for case in ("12@360", "2@360", "12@460", "2@460"):   # Catches: a control given away too soon
        assert [c[0] for c in seen[case]["ctls"]] == controls, case
    assert seen["12@360"]["need"]["text"] == "12 need you" and seen["2@360"]["need"]["text"] == "2 need you"
    # Catches: the words of «n need you» given away before the count (two bare numbers side by side, the words the
    # person could not read): where only one of the two fits, the count goes and the words stay. That it does not come
    # back at a bar narrower still: `test_head_once`.
    assert seen["12@360"]["need"]["text"] == "12 need you" and seen["12@360"]["count"] is None  # at 360 px the 14 px label leaves no room for the count: the words whole (task 98)
    assert seen["12@360"]["hint"] == f"{seen['rows']} sessions"              # the count in the label's hint
    # Catches: the quiet label cut where giving away the words and the count leaves room for it.
    for case in ("12@360", "12@240", "12@460", "2@240", "0@240"):            # quiet labels (whole: the others
        assert seen[case]["label"] == ["SESSIONS", True], case              # give way first)
    # Catches: a filter control still a typed `/`, an icon with no stroke, or words that do not say «search».
    assert seen["lens"] == {"text": "", "title": "Search the sessions (/)", "label": "Search the sessions (/)",
                            "icon": True, "strokes": seen["lens"]["strokes"]} and seen["lens"]["strokes"] >= 2
    # Catches: `/` that no longer opens the filter's line.
    assert seen["slash"] is True

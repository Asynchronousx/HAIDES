"""The folders of the filter's line, in headless Chrome at 1440×900 on the fake app. No session is started.

1. Scene `folders_offer` (eight own rows in four folders): the lens pressed draws, before the rows, one line a folder
   (its icon, its label, a dim ` · n sessions`; most sessions first, then by label; two `api` written with their
   parents; the long name cut with `…`, its count whole), then one small step, and no title; the field says «Filter
   by name, folder or state». Nothing of it in the accent. A word typed removes the offer; ⌫ brings it back.
2. A press on a folder's line draws it in the line (no placeholder), its rows alone renumbered from 1, the head
   `n of m`; a word narrows inside it; ⌫ in the empty field lets it go and the offer is back; a press on the folder in
   the line does the same; Esc closes all.
3. Keys: from the field ↓ ↓ ↵ chooses the second folder; ↓ past the last line selects the first row and ↑ from it
   comes back to the last line; from the list (the keys given to it) ↑ from the first row and ↵ choose the last one.
4. Scene `folders_many` (eight folders): six lines and the line `2 more folders`. Scene `hidden` (one folder): no offer; a
   folder chosen there (by the command) and let go cancels an armed hide-all although the same rows are drawn.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_filter_folders.py [--shots DIR]
"""
import json                                                                  # every value, printed

import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager; a head press
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.settings_page import click                                    # a real press on an element
from tests.e2e.test_edit_hide_all import armed, press                        # the head's hide-all, pressed; armed
from tests.e2e.test_edit_mode import PENCIL, SENT, TAKE, to_list             # the mode; every command sent; the list
from tests.e2e.test_window import until                                      # a page condition
from tests.fakes.scenes.folders_offer import ASLEEP, CAFE, OFFER, PINNED, PLAY_API, WORK_API  # the scene

pytestmark = pytest.mark.browser                                             # collected only with --e2e
LENS = ".filter-ctl"                                                         # the head's lens
DRAWN = """(() => { const q = (s) => [...document.querySelectorAll(s)], f = document.querySelector('#sessions .filter-field');
  const chip = document.querySelector('#sessions .filter-chip'), body = document.querySelector('#sessions .rows');
  const els = body ? [...body.querySelectorAll('.filter-folder, .filter-folders-more, .filter-folders-gap, .row')] : [];
  return {titles: q('#sessions .list-body > *').filter((e) => ['folders', 'sessions'].includes(e.textContent.trim()))
      .map((e) => e.textContent),
    lines: q('#sessions .filter-folder').map((e) => [e.querySelector('.name').textContent, e.querySelector('.where').textContent,
      e.querySelector('.icon').dataset.icon, e.classList.contains('chosen')]),
    more: q('#sessions .filter-folders-more').map((e) => e.textContent),
    order: els.map((e) => e.classList.contains('row') ? 'row' : e.className.split(' ')[0]).filter((c, i, a) => c !== a[i - 1]),
    rows: q('#sessions .row[data-key]').map((r) => [r.dataset.key, r.getAttribute('aria-posinset')]),
    count: document.querySelector('#sessions .section-head .dim').textContent,
    placeholder: f ? f.placeholder : null, field: f ? f.value : null,
    chip: chip && !chip.hidden ? [chip.querySelector('.icon').dataset.icon, chip.textContent, chip.title] : null,
    line: (l => l ? !l.hidden : null)(document.querySelector('#sessions .filter-line')),
    selected: window.__ade.state().view.selected, folder: window.__ade.state().view.only_folder}; })()"""
LOOK = """(() => { const probe = document.createElement('span'); probe.style.color = 'var(--accent)'; document.body.append(probe);
  const accent = getComputedStyle(probe).color; probe.remove();
  const els = [...document.querySelectorAll('#sessions :is(.filter-folder, .filter-folder *, .filter-chip, .filter-chip *)')];
  const long = [...document.querySelectorAll('#sessions .filter-folder .name')].find((n) => n.textContent.startsWith('made-up-folder'));
  return {accent: els.filter((e) => getComputedStyle(e).color === accent).length, cut: long ? long.scrollWidth > long.clientWidth : null,
    icon: (i => i ? [i.getBoundingClientRect().width, i.getBoundingClientRect().height] : null)(document.querySelector('#sessions .filter-folder .icon'))}; })()"""


async def drawn(page) -> dict:
    """The list and the line as drawn."""
    return await page.eval(DRAWN)                                            # one read


async def offer(person) -> dict:
    """The lens pressed; a word typed and taken back."""
    page, seen = person.page, {}                                             # the page; per case
    await press_head(person, LENS); await until(page, "!!document.querySelector('#sessions .filter-folder')", 5.0)
    seen["offer"], seen["look"] = await drawn(page), await page.eval(LOOK)    # the offer, its look
    await person.shot("folders-01-offer")
    await person.type("made"); await settle(0.8)                             # a word: the typed filter alone
    seen["typed"] = await drawn(page)
    for _ in range(4):
        await person.key("Backspace")
    await settle(0.8)
    seen["back"] = (await drawn(page))["lines"]                              # the offer again
    return seen


async def choose(person) -> dict:
    """A folder pressed; a word inside; ⌫ ⌫ ⌫; a folder pressed again, then its chip; Esc."""
    page, seen = person.page, {}                                             # the page; per case
    await page.eval(TAKE)                                                    # what was sent before
    await click(person, "#sessions .filter-folder", "café crème"); await until(page, "window.__ade.state().view.only_folder", 5.0)
    await settle(0.4); seen["chosen"] = await drawn(page)
    await person.shot("folders-02-folder")
    await person.type(ASLEEP[-2:]); await settle(0.8)                        # a word, inside the folder
    seen["inside"] = await drawn(page)
    for _ in range(3):                                                       # the word, then the folder
        await person.key("Backspace"); await settle(0.4)
    await settle(0.6); seen["let_go"] = await drawn(page)
    await click(person, "#sessions .filter-folder", "work/api"); await settle(0.8)
    await click(person, "#sessions .filter-chip"); await settle(0.8)         # «Show every folder»
    seen["chip"] = await drawn(page)
    await click(person, "#sessions .filter-folder", "play/api"); await settle(0.8)
    await person.key("Escape"); await settle(0.8)                            # all of it closed
    seen["esc"] = await drawn(page)
    seen["sent"] = [c for c in await page.eval(TAKE) if c[0].startswith("filter")]  # what reached the backend
    return seen


async def keys(person) -> dict:
    """↓ ↓ ↵ from the field; ↓ past the last line, ↑ back; from the list ↑ from the first row and ↵."""
    page, seen = person.page, {}                                             # the page; per case
    await person.key("/"); await until(page, "!!document.querySelector('#sessions .filter-folder')", 5.0)
    await person.key("ArrowDown"); await settle(0.2); await person.key("ArrowDown"); await settle(0.2)
    seen["second"] = [line[3] for line in (await drawn(page))["lines"]]      # the second line highlighted
    await person.key("Enter"); await settle(0.8)
    seen["entered"] = (await drawn(page))["folder"]
    await person.key("Escape"); await settle(0.6); await person.key("/"); await settle(0.6)
    for _ in range(5):                                                       # four lines, then the first row
        await person.key("ArrowDown"); await settle(0.2)
    await settle(0.6); seen["past"] = await drawn(page)
    await person.key("ArrowUp"); await settle(0.3)                           # back to the last line
    seen["up"] = [line[3] for line in (await drawn(page))["lines"]]
    await person.key("Escape"); await settle(0.6); await person.key("/"); await settle(0.6)
    for _ in range(5):                                                       # the first row selected again
        await person.key("ArrowDown"); await settle(0.2)
    await to_list(page); await settle(0.3)                                   # the keys in the list
    await person.key("ArrowUp"); await settle(0.3); await person.key("Enter"); await settle(0.8)
    seen["from_list"] = [(await drawn(page))["folder"], await page.eval("document.activeElement.className")]
    await person.key("Escape"); await settle(0.6)
    return seen


async def checks(person, _app) -> dict:
    """The offer, a folder chosen and let go, the keys."""
    await unfolded(person)                                                   # the manager, the focus in the list
    await person.page.eval(SENT)                                             # every command and its arguments
    return {**await offer(person), **await choose(person), **await keys(person)}


def test_the_folders_are_offered_chosen_and_let_go_by_press_and_keys(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("folders_offer",), checks)           # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    o = seen["offer"]                                                        # the lens pressed
    # Catches: no offer, an order by path, two `api` alike, a long count cut, the rows before it, the old words.
    assert o["titles"] == [] and [line[:3] for line in o["lines"]] == [
        [label, f" · {n}", "folder"] for label, n in OFFER] and o["more"] == []
    assert o["order"] == ["filter-folder", "filter-folders-gap", "row"]
    assert o["placeholder"] == "Filter by name, folder or state" and o["count"] == "8 of 8" and o["chip"] is None
    assert seen["look"] == {"accent": 0, "cut": True, "icon": [16, 16]}      # never the accent; cut; 16 px
    # Catches: an offer drawn under typed words, or not drawn again once they are taken back.
    assert seen["typed"]["lines"] == [] and seen["typed"]["titles"] == [] and len(seen["back"]) == 4
    c = seen["chosen"]                                                       # café crème pressed
    assert c["chip"] == ["folder", "café crème", "Show every folder"] and c["placeholder"] == "" and c["lines"] == []
    assert [r[1] for r in c["rows"]] == ["1", "2"] and ASLEEP in [r[0] for r in c["rows"]] and c["count"] == "2 of 8"
    assert seen["inside"]["rows"] == [[ASLEEP, "1"]] and seen["inside"]["count"] == "1 of 8"
    # Catches: ⌫ or the chip closing the line, or keeping the folder.
    for case in ("let_go", "chip"):
        assert (seen[case]["chip"], seen[case]["line"], len(seen[case]["lines"])) == (None, True, 4), case
    assert seen["esc"]["line"] is False and seen["esc"]["folder"] is None and seen["esc"]["chip"] is None
    assert [c for c in seen["sent"] if c[0] == "filter-folder"] == [
        ["filter-folder", {"folder": CAFE}], ["filter-folder", {}], ["filter-folder", {"folder": WORK_API}],
        ["filter-folder", {}], ["filter-folder", {"folder": PLAY_API}]] and seen["sent"][-1] == ["filter", {}]
    assert ["filter", {"text": "a8"}] in seen["sent"] and ["filter", {"text": ""}] in seen["sent"]  # inside, emptied
    # Catches: keys that never reach the offer, ↓ stuck in it, ↑ that never comes back, ↵ that opens a row.
    assert seen["second"] == [False, True, False, False] and seen["entered"] == "~/café crème"
    assert seen["past"]["selected"] == PINNED and not any(line[3] for line in seen["past"]["lines"])
    assert seen["up"] == [False, False, False, True] and seen["from_list"][0] == "~/play/api"


async def many(person, _app) -> dict:
    """Eight folders: the lens pressed."""
    await unfolded(person)                                                   # the manager
    await person.key("/"); await until(person.page, "!!document.querySelector('#sessions .filter-folder')", 5.0)
    return await drawn(person.page)                                          # six and the rest


def test_six_folders_at_most_and_the_others_counted(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("folders_many",), many)              # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: a seventh line, the rest not said, or said as the list's own `… n more`.
    assert len(seen["lines"]) == 6 and seen["more"] == ["2 more folders"]
    assert seen["order"] == ["filter-folder", "filter-folders-more", "filter-folders-gap", "row"]


async def one(person, _app) -> dict:
    """One folder: the lens pressed; then a folder chosen and let go by the command under an armed hide-all."""
    page, seen = person.page, {}                                             # the page; per case
    await unfolded(person)                                                   # the manager
    await person.key("/"); await settle(1.0)
    seen["one"] = await drawn(page)                                          # no offer
    path = await page.eval("window.__ade.state().rows[0].cwd")               # the one folder
    assert (await command(page, "filter-folder", {"folder": path}))["ok"]; await settle(0.6)
    await page.eval(PENCIL); await settle(0.4)                               # the edit mode
    await press(person); seen["armed"] = await armed(page)
    keys = (await drawn(page))["rows"]                                       # the rows drawn, red
    assert (await command(page, "filter-folder", {}))["ok"]; await settle(0.6)  # let go: the same rows
    seen["after"] = [await armed(page), (await drawn(page))["rows"] == keys]
    return seen


def test_one_folder_draws_no_offer_and_a_folder_let_go_cancels_an_armed_hide_all(tmp_path, request):
    """Every value read once, then judged."""
    seen = run_pair(tmp_path, request, ("hidden",), one)                     # one run
    print(f"seen: {json.dumps(seen, ensure_ascii=False)}")                   # every value, before any is judged
    # Catches: an offer of one folder; a second press that hides rows the person did not see red.
    assert seen["one"]["line"] is True and seen["one"]["lines"] == [] and seen["one"]["titles"] == []
    assert seen["armed"] is True and seen["after"] == [False, True]

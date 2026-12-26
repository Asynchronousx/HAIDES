"""The last lines at the window's foot stand on one line (style.css, `--foot-line`), in headless Chrome on the fake app:
the list's at the left (`… n more` of the tree, or its last file at the list's end) and, beside it, the terminal's last
row, or the words of the strip that sits under the terminal of a session with helpers. In windows of three heights, whose
terminals have another room over, at 100 % and at 140 %, with the quick commands closed, as at a first start. No session
is started.

1. In every one of them the two are apart by two pixels of the 100 % scale at the most. The list's stands at one height,
   with a strip and without: a session's first helper moves nothing at the left. It is no nearer the window's edge than
   the margin of 8 px, and no empty row is under it.
2. The list's own two forms, `… n more` and the last file, stand on the same line, so the last line does not hop while
   the list is scrolled to its end; the peek of the hidden bar has them there too.
3. The terminal keeps its rows: what is left over of the last is over the first.
4. With the Files section folded its head is on that line; a list of sessions with nothing below it ends there too.
5. A press on Diff in a session with helpers, whose strip goes with the terminal, moves nothing in the list.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_foot_line.py [--shots DIR]
"""
import pytest                                                                # the `browser` marker

from tests.e2e.pair_rig import run_pair, unfolded                            # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.test_files import click                                       # a real click on an element
from tests.e2e.test_native_lists import MANY                                 # the row whose folder has a long tree
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
GUIDE = "0000000d"                                                           # a session with helpers, in `whole`
HEIGHTS = (900, 893, 885)                                                    # px: another rest under whole rows in each
FOOT = """(() => { const own = (e) => e && e.getClientRects().length ? e : null, find = (s) => own(document.querySelector(s));
  const mid = (e) => { if (!own(e)) return null; const r = document.createRange(); r.selectNodeContents(e);
    const b = r.getBoundingClientRect(); return innerHeight - (b.top + b.bottom) / 2; };
  const last = (list) => { const b = find(list); if (!b) return null; const edge = b.getBoundingClientRect().bottom;
    const row = [...b.children].reverse().find((e) => e.getBoundingClientRect().bottom <= edge + 1);
    return row && Math.abs(row.getBoundingClientRect().bottom - edge) <= 1 ? mid(row.querySelector('.name') || row) : null; };
  const t = find('#term .xterm-screen').getBoundingClientRect(), box = find('#term'), rows = window.__ade.size().rows;
  const pad = getComputedStyle(box), room = box.clientHeight - parseFloat(pad.paddingTop) - parseFloat(pad.paddingBottom);
  return {term: innerHeight - t.bottom + t.height / rows / 2, strip: mid(find('#strip .entry .name') || find('#strip .entry')),
    more: mid(find('#files .tree > .list-more')), file: last('#files .tree > .list-body'), row: t.height / rows, rows,
    left: room - t.height, head: mid(find('#files .label-files')), sessions: mid(find('#sessions .rows > .list-more')),
    menu: !document.getElementById('keymenu').hidden}; })()"""               # px over the lower edge: a last line's middle
LINE = 20                                                                    # px of the 100 % scale: the bottom line (style.css)
END = "((b) => { b.scrollTop = b.scrollHeight; return 1; })(document.querySelector('#files .tree > .list-body'))"
LIST = """['#files .label-files', '#files .tree > .list-body', '#files .tree-line'].map((s) => {
  const r = document.querySelector(s).getBoundingClientRect(); return [r.left, r.top, r.bottom].map(Math.round); })"""  # its parts' places


def scale(name: str) -> float:
    """The scale of a reading, by its name."""
    return int(name.partition("-")[0]) / 100


async def in_front(person, key: str) -> None:
    """The row `key` in front, its files drawn, the keys in its terminal, no quick commands at the foot."""
    page = person.page
    await unfolded(person); await command(page, "select", {"session": key, "now": True})
    await until(page, "document.querySelectorAll('#files .tree-line').length > 1", 10.0)
    await command(page, "setting", {"name": "quick_commands", "value": "asked"})  # the fake app keeps them open
    await click(person, "#term"); await until(page, "document.getElementById('keymenu').hidden", 5.0); await settle(0.5)


async def at_each_size(person, seen: dict, width: int, heights: "tuple[int, ...]") -> None:
    """The foot at both zooms and at every height, the list where it begins and at its end."""
    page = person.page
    for zoom in (100, 140):
        await command(page, "zoom", {"percent": zoom})
        for height in heights:
            await page.viewport(width, height); await settle(0.6)
            seen[f"{zoom}-{height}"] = await page.eval(FOOT)
        await person.shot(f"foot-{zoom}")
        await page.eval(END); await settle(0.4); seen[f"{zoom}-end"] = await page.eval(FOOT)
        await person.shot(f"foot-{zoom}-end")


async def long_tree(person, _app) -> dict:
    """No helpers: the terminal's last row is the last line. Then Files folded, and the hidden bar's peek."""
    page, seen = person.page, {}
    await in_front(person, MANY); await at_each_size(person, seen, 1440, HEIGHTS)
    await command(page, "zoom", {"percent": 100}); await page.viewport(1440, 900); await settle(0.6)
    await click(person, "#files .label-files"); await settle(0.5); seen["folded"] = await page.eval(FOOT)
    await person.shot("foot-folded"); await click(person, "#files .label-files"); await settle(0.5)
    await command(page, "wing", {"wing": "bar", "shown": False}); await settle(0.6)
    await page.send("Input.dispatchMouseEvent", {"type": "mouseMoved", "x": 0, "y": 450})
    await until(page, "document.getElementById('bar').classList.contains('peek')", 5.0); await settle(0.6)
    seen["peek"] = await page.eval(FOOT); await person.shot("foot-peek")
    return seen


async def with_helpers(person, _app) -> dict:
    """The strip's words take the last row's place."""
    seen: dict = {}
    await in_front(person, GUIDE); await at_each_size(person, seen, 1440, (620, 613))
    return seen


async def to_diff(person, _app) -> dict:
    """The list before and after Diff takes the terminal's place, strip and all."""
    page, seen = person.page, {}
    await in_front(person, GUIDE); seen["session"] = await page.eval(LIST)
    await command(page, "tab", {"tab": "diff"}); await until(page, "document.getElementById('session-tab').hidden", 5.0)
    await settle(0.6); seen["diff"] = await page.eval(LIST); await person.shot("foot-diff")
    return seen


def test_the_list_stands_still_when_diff_is_pressed(tmp_path, request):
    """The list's parts at one place under the session's strip and beside the Diff."""
    seen = run_pair(tmp_path, request, ("whole",), to_diff)
    # Catches: the strip's height given to the list only while the terminal is there: it fell 48 px at every Diff.
    assert len(seen["session"]) == 3 and all(seen["session"]) and seen["diff"] == seen["session"], seen


def test_the_list_ends_on_the_terminals_last_row(tmp_path, request):
    """A long tree beside a terminal, at six sizes, folded, and in the peek."""
    seen = run_pair(tmp_path, request, ("crowd",), long_tree)
    sizes = {k: v for k, v in seen.items() if k[0] == "1"}                   # the six, and the two ends
    assert len(sizes) == 8 and not any(v["menu"] for v in seen.values()), seen
    for name, foot in sizes.items():
        line = foot["file" if name.endswith("end") else "more"]              # the list's last line
        # Catches: the list's last line on the window's edge, up to a whole row under the session's.
        assert line is not None and abs(line - foot["term"]) <= 2 * scale(name), (name, foot)
        assert abs(line - LINE * scale(name)) <= 1 and foot["strip"] is None, (name, foot)
        assert foot["term"] >= foot["row"] / 2 + 10 * scale(name), (name, foot)  # the margin that holds the grip
        # Catches: a row lost for it, or the rest of the last row left under it.
        assert 0 <= foot["left"] < foot["row"], (name, foot)
    assert len({round(v["left"]) for v in sizes.values()}) > 2, sizes         # the sizes do differ by it
    assert abs(seen["folded"]["head"] - seen["folded"]["term"]) <= 2, seen["folded"]
    peek = seen["peek"]                                                      # it keeps the place the list was left at
    assert abs((peek["file"] if peek["more"] is None else peek["more"]) - peek["term"]) <= 2, peek


def test_the_list_ends_on_the_strips_words_where_there_is_a_strip(tmp_path, request):
    """A session with helpers: the strip sits under the terminal, and the list's last line stands on the strip's words, at
    the height it has without a strip (the owner, 26 December: on the terminal's last line, over the strip, it left an
    empty row under the last file; before that it stood 6 px of the 140 % scale lower, on the window's edge)."""
    seen = run_pair(tmp_path, request, ("whole",), with_helpers)
    for name, foot in seen.items():
        line = foot["file"] if foot["more"] is None else foot["more"]        # its few files fit, or do not
        # Catches: the list's last line a strip's height up, with an empty row under it; one that follows the strip.
        assert foot["strip"] is not None and line is not None and abs(line - foot["strip"]) <= 2 * scale(name), (name, foot)
        assert abs(line - LINE * scale(name)) <= 1, (name, foot)             # as without a strip
        assert foot["term"] > foot["strip"] + foot["row"], (name, foot)      # the terminal ends above the strip


# The owner's case (open tasks 96 and 98): zoom 140, Liberation Mono, the owner's widths, a 1920 × 1150 window, the
# session with helpers in front (its strip at the foot). Read in the DOM: the last line of the terminal, the last line
# of the Files list, the list's lower edge against the window's, the strip's words, and the computed font sizes.
OWNER = {"percent": 140, "font": "Liberation Mono", "bar": 291, "file": 493, "shell": 506, "w": 1920, "h": 1150}
OWNER_LINES = """(() => { const own = (e) => (e && e.getClientRects().length ? e : null);
  const find = (s) => own(document.querySelector(s)), cs = (e) => getComputedStyle(e), root = cs(document.documentElement);
  const body = find('#files .tree > .list-body'), more = find('#files .tree > .list-more'), strip = find('#strip');
  const edge = body ? body.getBoundingClientRect().bottom : 0;
  const inside = body ? [...body.children].filter((e) => e.getClientRects().length && e.getBoundingClientRect().bottom <= edge + 1) : [];
  const last = inside[inside.length - 1], screen = find('#term .xterm-screen'), rows = window.__ade.size().rows;
  const words = find('#strip .entry .name') || find('#strip .entry'), wr = words && words.getBoundingClientRect();
  const font = (s) => { const e = document.querySelector(s); return e ? {px: parseFloat(cs(e).fontSize), weight: cs(e).fontWeight,
    text: e.textContent.trim().slice(0, 18)} : null; };                      // its size is set whether it is drawn or not
  return {w: innerWidth, h: innerHeight, rows, gutter: parseFloat(root.getPropertyValue('--gutter')),
    cli_bottom: screen ? screen.getBoundingClientRect().bottom : null,
    cli_mid: screen ? screen.getBoundingClientRect().bottom - screen.getBoundingClientRect().height / rows / 2 : null,
    cli_row: screen ? screen.getBoundingClientRect().height / rows : null,
    last_row: last ? {bottom: last.getBoundingClientRect().bottom, mid: (last.getBoundingClientRect().top + last.getBoundingClientRect().bottom) / 2,
      text: last.textContent.trim().slice(0, 30)} : null,
    body_edge: edge, kids: body ? body.children.length : 0,
    more: more ? {shown: !!own(more), bottom: more.getBoundingClientRect().bottom,
      mid: (more.getBoundingClientRect().top + more.getBoundingClientRect().bottom) / 2, text: more.textContent.trim().slice(0, 30)} : null,
    strip: strip ? {top: strip.getBoundingClientRect().top, bottom: strip.getBoundingClientRect().bottom,
      mid: (wr.top + wr.bottom) / 2} : null, margin: parseFloat(root.getPropertyValue('--s8')),
    bar_foot: parseFloat(cs(document.getElementById('bar')).paddingBottom),
    keymenu_hidden: document.getElementById('keymenu').hidden,
    topbar: [...document.querySelectorAll('#topbar *')].filter((e) => !e.children.length && e.textContent.trim()
      && e.getClientRects().length).slice(0, 30).map((e) => [e.textContent.trim().slice(0, 14), parseFloat(cs(e).fontSize)]),
    font: {label_sessions: font('.label-sessions'), label_files: font('.label-files'), tab: font('#tabs .tab'),
      whose: font('#whose'), pane_title: font('#pane-title'), name_above: font('.name-above'),
      file_path: font('.file-head > .path'), name: font('#sessions .row .name'), subtext: font('#sessions .row .line + .line'),
      file_row: font('#files .tree-line'), term: font('#term .xterm'), size: root.getPropertyValue('--size'),
      zoom: root.getPropertyValue('--zoom'), s12: root.getPropertyValue('--s12'), s16: root.getPropertyValue('--s16')}};
})()"""


OWNER_SCENES = ("whole", "tests.fakes.clis.drawn_mine")                      # Claude Code on two accounts, «work» and «mine», a session under «mine»
LOOKS = ("by_cli", "off", "logo")                                           # «Sessions»: its headings, off, the CLI's sign


async def owners_case(person, _app) -> dict:
    """The owner's window (tasks 96 and 98): GUIDE in front (its helpers draw the strip), the owner's font, zoom, widths and
    window, the account «mine» folded as the owner's layout has it, then each look of «Sessions» in turn. One dump for each look."""
    page, seen = person.page, {}
    await in_front(person, GUIDE)                                            # the row in front, its files drawn
    await command(page, "font", {"family": OWNER["font"]})                   # Liberation Mono, as in Settings
    await command(page, "widths", {"bar": OWNER["bar"], "file": OWNER["file"], "shell": OWNER["shell"]})
    await command(page, "zoom", {"percent": OWNER["percent"]})               # 140 %
    await page.viewport(OWNER["w"], OWNER["h"]); await settle(0.8)           # the owner's window, drawn again
    await command(page, "setting", {"name": "sessions", "value": "by_cli"}); await settle(0.5)  # headings per account
    assert (await command(page, "group-set", {"group": "cli:claude@mine", "folded": True}))["ok"]  # «mine» folded, as owned
    await settle(0.5)
    for look in LOOKS:
        if look != "by_cli":
            await command(page, "setting", {"name": "sessions", "value": look}); await settle(0.8)
        seen[look] = await page.eval(OWNER_LINES)                            # the dump of this look
        await person.shot("owner-case" if look == "by_cli" else f"owner-case-{look}")  # the picture of task 98
    return seen


def owner_problems(look: str, seen: dict) -> list:
    """Every way the owner's window misses the rule at one look of «Sessions»; none is hidden behind the first."""
    more = seen["more"]                                                      # the `… n more` line, when it is drawn
    shown = bool(more and more["shown"])
    files_mid = more["mid"] if shown else seen["last_row"]["mid"]            # the list's last line: its text's middle
    files_end = more["bottom"] if shown else seen["last_row"]["bottom"]      # where the list ends: its box's bottom
    font, found = seen["font"], []
    # Catches: the list's last line off the strip's words beside it (the text's middles: the boxes differ in height).
    if abs(files_mid - seen["strip"]["mid"]) > 2:
        found.append((look, "list line vs the strip's words", files_mid, seen["strip"]["mid"]))
    # Catches: the list on the window's lower edge, or an empty row under its last file (the owner, twice).
    if not seen["margin"] - 0.5 <= seen["h"] - files_end < 2 * seen["margin"]:
        found.append((look, "list vs window edge", seen["h"] - files_end, seen["margin"]))
    # Catches: a head, a tab, a name or a path larger than the names and file names beside it (task 98). The two labels
    # may stand one pixel above them, at this zoom (decided 26 December); no other head may.
    beside = [one["px"] for one in (font["name"], font["file_row"]) if one]
    content = min(beside) if beside else None
    extra = float(font["zoom"])                                              # one pixel of the zoom, the labels' room
    for key in ("label_sessions", "label_files", "tab", "whose", "pane_title", "name_above", "file_path"):
        room = extra if key.startswith("label_") else 0                      # the labels: one pixel more than the text
        if font[key] is None or content is None or font[key]["px"] > content + room + 0.05:  # 0.05: rounding of a computed size
            found.append((look, key, font[key], content))
    # Catches: a subtext that is not the size of the names it stands under.
    if font["subtext"] and font["name"] and font["subtext"]["px"] != font["name"]["px"]:
        found.append((look, "subtext", font["subtext"], font["name"]))
    return found


def test_the_owners_case_the_list_ends_on_the_strips_words(tmp_path, request):
    """Tasks 96 and 98 at the owner's settings, one CLI on two accounts, and each look of «Sessions» («by_cli», off, the
    CLI's sign). Every check is read before the test fails, so one run shows them all."""
    seen = run_pair(tmp_path, request, OWNER_SCENES, owners_case)
    problems = [one for look in LOOKS for one in owner_problems(look, seen[look])]
    assert not problems, (problems, seen)


async def said_over_a_hidden_menu(person, _app) -> dict:
    """No helpers (`MANY`): the key menu hidden, then the attribute a message puts on it (`data-said`, js/keymenu.js), which
    lifts the terminal over it (centre.css). The list is measured, not judged: a message moves nothing at the left."""
    page, seen = person.page, {}
    await in_front(person, MANY)                                             # no helpers: no strip under the terminal
    seen["quiet"] = await page.eval(FOOT)                                    # before the message
    await page.eval("document.getElementById('keymenu').setAttribute('data-said', '')"); await settle(0.4)
    seen["said"] = await page.eval(FOOT)                                     # over the hidden menu: lifted
    await person.shot("foot-said")
    return seen


def test_a_message_over_a_hidden_key_menu_lifts_the_terminal(tmp_path, request):
    """Task 96, the terminal's lift over a hidden key menu (`--lift`, style.css), in a session without a strip: the scene
    `crowd` has the row `MANY`. The list is not lifted with it: for as long as the message stands, the two are apart."""
    seen = run_pair(tmp_path, request, ("crowd",), said_over_a_hidden_menu)
    quiet, said = seen["quiet"], seen["said"]
    assert not quiet["menu"] and not said["menu"], seen                      # the menu hidden in both states
    line = quiet["more"] if quiet["more"] is not None else quiet["file"]     # the list's last line: its «more» line when cut
    assert line is not None and abs(line - quiet["term"]) <= 2, seen         # aligned before the message
    # Catches: no lift at all (the message not over the hidden menu, or the rule not applied), or one that leaves the last
    # row half under the message's line, 36 px high.
    assert abs(said["term"] - quiet["term"] - 26) <= 1 and said["term"] - 8 >= 36, seen

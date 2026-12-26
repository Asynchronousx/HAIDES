"""The groups in the session list as they stand (the person: «quite useful to group sessions by type directly onto the
left bar»), on the sessions of five CLIs and six accounts (`tests.fakes.clis.five_accounts`), by real presses and keys
in headless Chrome.

- An open group is a line and its sessions a step to the right; folded, the line alone, with the dot of the one that asks
  most and «needs you» in the heading's words; the one in front is hidden with the others and the line says so. The numbers
  count every session, drawn or not, and so does «… n more».
- A press folds and opens; one on «needs you» opens the session that waits; the keys stay where they were.
- ← and → fold and unfold the selected session's group, ↑ and ↓ go over what is drawn; Alt+↑ and Alt+↓ go into a group,
  through it and out of it, one place at a time.
- The menus: a session's, with the second list, and a line's. The name's field: ↵, Esc, a press elsewhere, and the keys
  back in the terminal.
- A narrowed list draws the names as words over the rows found; an account shown alone keeps the groups as they are.

    .venv/bin/python -m pytest -q --e2e tests/e2e/test_groups_line.py
"""
import pytest                                                                # the `browser` marker

from tests.e2e.cdp import ALT                                                # a modifier
from tests.e2e.groups_page import SCENES, drawn, group, keys, press, pushed  # the list, line by line
from tests.e2e.pair_rig import press_head, run_pair, unfolded                # the fake app, Chrome, the manager
from tests.e2e.pane_page import command, settle                              # a command from the page; a pause
from tests.e2e.sessions_menu_page import MENU, TO_LIST                       # the menu's entries; the keys to the list
from tests.e2e.test_window import until                                      # a page condition

pytestmark = pytest.mark.browser                                             # collected only with --e2e
FIELD = "(f => f ? [f.value, f.selectionStart, f.selectionEnd, document.activeElement === f] : null)" \
        "(document.querySelector('#sessions .group-field'))"                 # the field: its text, what is selected
HOLDS = "(e => e.closest('#term, .pane-card') ? 'pane' : e.closest('#sessions') ? 'list' : '')(document.activeElement)"
ENTRY = """(w => { const e = [...document.querySelectorAll('.popup-menu .popup-line')].find((l) =>
  (l.querySelector('.popup-words') || l).textContent === w);
  const b = e.getBoundingClientRect(); return [b.left + 10, b.top + b.height / 2]; })(%r)"""  # an entry's middle
STAND = "JSON.stringify(window.__ade.state().rows.map((r) => [r.key, r.in_group]))"  # who is where
FRONT = "(e => [e.classList.contains('front'), e.ariaLabel])(document.querySelector('.group-line'))"  # over the one in front
MORE = "Number((document.querySelector('#sessions .list-more').textContent.match(/\\d+/) || [0])[0])"  # «… n more»


async def choose(page, words: str) -> None:
    """A press on an entry of the open menu."""
    x, y = await page.eval(ENTRY % words)                                    # where it is
    for kind in ("mouseMoved", "mousePressed", "mouseReleased"):             # onto it, pressed, released
        extra = {} if kind == "mouseMoved" else {"button": "left", "clickCount": 1}
        await page.send("Input.dispatchMouseEvent", {"type": kind, "x": x, "y": y, **extra})


async def in_group(page, key: str) -> "str | None":
    """The group a session is in, as pushed."""
    return await page.eval(f"window.__ade.state().rows.find((r) => r.key === {key!r}).in_group || null")


def test_a_line_folds_opens_and_says_who_needs_you(tmp_path, request):
    # Catches: a folded group that hides who waits, or shows a session of its own, the one in front too, or does not say that
    # it is inside; numbers that jump; a press that moves the
    # keys; «needs you» that opens nobody; a dot that is not the most urgent one's.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)                                           # thirty sessions, two pinned
        id = await group(page, order[4], order[5], name="Release")           # one works, one is ready
        look = (await drawn(page))[3:9]
        assert look == [["row", 4, order[3]], ["line", "Release", 2, "", "open"], ["in", 5, order[4]],
                        ["in", 6, order[5]], "end", ["row", 7, order[6]]]    # a line, its two, the step
        await press(page, id); await until(page, "!!document.querySelector('.group-line.folded')")  # nobody looked yet
        assert await page.eval("document.querySelector('.group-line .dot').className") == "dot ready"  # over «working»
        await press(page, id); await until(page, "!document.querySelector('.group-line.folded')")
        await command(page, "select", {"session": order[5]})                 # one of its own in front: looked at
        await until(page, f"window.__ade.state().view.selected === {order[5]!r}")
        before = await page.eval(HOLDS)
        await press(page, id)                                                # folded
        await until(page, "!!document.querySelector('.group-line.folded')")
        look = (await drawn(page))[4:8]
        assert look[:2] == [["line", "Release", 2, "", "folded"], ["row", 5, order[6]]]  # the one in front hidden too
        assert await page.eval(FRONT) == [True, "Release, 2 sessions, the one in front inside"]  # its line says it
        assert await page.eval(HOLDS) == before                              # the keys where they were
        await command(page, "select", {"session": order[0]})                 # another in front
        await until(page, f"!({FRONT})[0]")                                  # the line stands over it no more
        assert (await drawn(page))[4:6] == [["line", "Release", 2, "", "folded"], ["row", 5, order[6]]]
        await command(page, "move", {"session": order[0], "into": id})       # one that waits goes in
        await until(page, "document.querySelector('.group-need').textContent === 'needs you'")
        await command(page, "move", {"session": order[1], "into": id})       # and another
        await until(page, "document.querySelector('.group-need').textContent === '2 need you'")
        assert await page.eval("document.querySelector('.group-line').getAttribute('aria-label')") \
            == "Release, 4 sessions, 2 need you, the one in front inside"
        await command(page, "select", {"session": order[2]})                 # nobody of the group in front
        await until(page, f"window.__ade.state().view.selected === {order[2]!r}")
        await press(page, id, ".group-need")                                 # who waits
        await until(page, f"[{order[0]!r}, {order[1]!r}].includes(window.__ade.state().view.selected)")  # opened
        assert [one[4] for one in await drawn(page) if one[0] == "line"] == ["folded"]  # and the group as it was
        await press(page, id, ".group-count")                                # anywhere else: open again
        await until(page, "!document.querySelector('.group-line.folded')")
        assert len(await keys(page)) == len(order)                           # everybody
    run_pair(tmp_path, request, SCENES, checks)


def test_the_hint_under_the_list_counts_the_sessions_of_a_folded_group(tmp_path, request):
    # Catches: sessions left out of «… n more» because their group is folded; a line counted as one.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        last = await group(page, order[-3], order[-2], order[-1], name="Last")  # at the end of a list that scrolls
        await command(page, "select", {"session": order[2]})
        await settle()
        more = await page.eval(MORE)
        await command(page, "group-set", {"group": last, "folded": True})
        await until(page, f"!!document.querySelector('.group-line.folded[data-key=\"{last}\"]')")
        await settle()
        assert more > 3 and await page.eval(MORE) == more                    # as many sessions further down
    run_pair(tmp_path, request, SCENES, checks)


def test_the_keys_go_over_what_is_drawn_fold_unfold_and_move_one_place_at_a_time(tmp_path, request):
    # Catches: ↓ that selects a session nobody sees, with the lens open too; → that opens nothing under it; a step of
    # Alt+↓ that jumps over a whole open group, or stops at its edge; the reader told nothing.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        id = await group(page, order[4], order[5], name="Release", folded=True)
        await command(page, "select", {"session": order[3]})
        await page.eval(TO_LIST)
        await until(page, f"window.__ade.state().view.selected === {order[3]!r}")
        await person.key("ArrowDown"); await person.key("ArrowDown")         # on the folded one's line, then after it
        await until(page, f"window.__ade.state().view.selected === {order[6]!r}")
        await person.key("ArrowUp"); await person.key("ArrowUp")
        await until(page, f"window.__ade.state().view.selected === {order[3]!r}")
        await person.key("ArrowDown"); await person.key("ArrowDown")
        await until(page, f"window.__ade.state().view.selected === {order[6]!r}")
        await press_head(person, ".filter-ctl")                              # the lens, nothing typed: the same
        await until(page, "window.__ade.state().view.filter !== null")
        await person.key("ArrowUp")
        await until(page, f"window.__ade.state().view.selected === {order[3]!r}")
        await person.key("Escape")
        await until(page, "window.__ade.state().view.filter === null")
        await page.eval(TO_LIST)
        await person.key("ArrowRight")                                       # the next folded one under it
        await until(page, "!!document.querySelector('.group-line:not(.folded)')")
        await person.key("ArrowLeft")                                        # in no group: nothing
        await settle()
        assert (await drawn(page))[4][4] == "open"
        name = await page.eval(f"window.__ade.state().rows.find((r) => r.key === {order[3]!r}).name")
        stands, many = [], len(order)                                        # where Alt+↓ takes it
        for words in (f"{name}, into «Release», place 4 of {many}", f"{name}, place 5 of {many}",
                      f"{name}, place 6 of {many}", f"{name}, out of «Release», place 6 of {many}"):
            await person.key("ArrowDown", ALT)
            await until(page, f"document.getElementById('told').textContent === {words!r}")  # heard
            stands.append(((await pushed(page)).index(order[3]), await in_group(page, order[3])))
        assert stands == [(3, id), (4, id), (5, id), (5, None)]              # in, through it, out
        await person.key("ArrowUp", ALT)                                     # in again, from under it
        await until(page, f"window.__ade.state().rows.find((r) => r.key === {order[3]!r}).in_group === {id!r}")
        await person.key("ArrowLeft")                                        # its own group folded, itself with it
        await until(page, "!!document.querySelector('.group-line.folded')")
        assert (await drawn(page))[3:5] == [["line", "Release", 3, "", "folded"], ["row", 4, order[6]]]
        await person.key("ArrowDown")                                        # from its line, not from the top
        await until(page, f"window.__ade.state().view.selected === {order[6]!r}")
        await command(page, "select", {"session": order[3]})                 # opened from elsewhere: it unfolds nothing
        await until(page, f"window.__ade.state().view.selected === {order[3]!r} && ({FRONT})[0]")
        await person.key("ArrowUp")
        await until(page, f"window.__ade.state().view.selected === {order[2]!r}")
    run_pair(tmp_path, request, SCENES, checks)


def test_no_step_crosses_the_border_of_the_pins(tmp_path, request):
    # Catches: a pinned session stepped into a group that is not pinned, or a loose one into a pinned group.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)                                           # the first two are pinned
        id = await group(page, order[2], order[3], name="Release")           # right under them
        await command(page, "select", {"session": order[1]})
        await page.eval(TO_LIST)
        await until(page, f"window.__ade.state().view.selected === {order[1]!r}")
        before = await page.eval(STAND)
        await person.key("ArrowDown", ALT)                                   # the border
        await settle()
        assert await page.eval(STAND) == before
        await command(page, "group-set", {"group": id, "pinned": True})      # on top now
        await until(page, "window.__ade.state().groups[0].pinned")
        under = (await pushed(page))[4]                                      # the first that is not
        await command(page, "select", {"session": under})
        await until(page, f"window.__ade.state().view.selected === {under!r}")
        before = await page.eval(STAND)
        await person.key("ArrowUp", ALT)                                     # the border again
        await settle()
        assert await page.eval(STAND) == before
    run_pair(tmp_path, request, SCENES, checks)


def test_the_menus_and_the_field_of_a_name(tmp_path, request):
    # Catches: an entry that is missing or aims at another; a new group whose name cannot be typed at once; keys that never come back to the terminal.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        await press(page, order[2])                                          # opened: its terminal has the keys
        await until(page, f"{HOLDS} === 'pane'")
        await press(page, order[4], button="right")                          # a session in no group
        entries = await until(page, MENU)
        assert entries[:5] == ["Pin", "Rename", "Copy the resume command", "Add to a group", "Hide"]
        await choose(page, "Add to a group")                                 # the second list
        assert await until(page, MENU) == ["New group"]                      # there is none yet
        await choose(page, "New group")
        value, start, end, typing = await until(page, FIELD)                 # its name, whole, to type over
        assert (start, end, typing) == (0, len(value), True) and value
        await page.send("Input.insertText", {"text": "Payments"})
        await person.key("Enter")
        await until(page, "window.__ade.state().groups[0].name === 'Payments'")
        assert await page.eval(FIELD) is None and await page.eval(HOLDS) == "pane"  # the terminal has the keys again
        id = await page.eval("window.__ade.state().groups[0].id")
        await press(page, order[6], button="right")                          # another one
        await until(page, MENU)
        await choose(page, "Add to a group")
        assert await until(page, MENU) == ["Payments", "|", "New group"]
        await choose(page, "Payments")
        await until(page, "document.getElementById('told').textContent === 'grouped with «Payments»'")
        assert await in_group(page, order[6]) == id and await page.eval(FIELD) is None  # not a new one: no field
        await press(page, order[6], button="right")                          # now in it
        entries = await until(page, MENU)
        assert entries[:4] == ["Rename", "Copy the resume command", "Take out of the group", "Hide"]
        await choose(page, "Take out of the group")
        await until(page, "document.getElementById('told').textContent === 'out of «Payments»'")
        assert await in_group(page, order[6]) is None
        assert (await pushed(page)).index(order[6]) == (await pushed(page)).index(order[4]) + 1  # right after it
    run_pair(tmp_path, request, SCENES, checks)


def test_the_menu_of_a_line_and_a_name_kept_or_not(tmp_path, request):
    # Catches: a name lost by a press elsewhere, or kept by Esc; a pin that pins one session; sessions lost with a group.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        id = await group(page, order[4], name="Payments")
        await press(page, id, button="right")                                # the line's own
        assert await until(page, MENU) == ["Rename", "Pin", "Ungroup"]
        await choose(page, "Rename")
        await until(page, FIELD)
        await page.send("Input.insertText", {"text": "nothing"})
        await person.key("Escape")                                           # the name it had
        assert await page.eval(FIELD) is None and (await drawn(page))[4][1] == "Payments"
        await press(page, id, button="right")
        await until(page, MENU)
        await choose(page, "Rename")
        await until(page, FIELD)
        await page.send("Input.insertText", {"text": "Money"})
        await press(page, order[2])                                          # a press elsewhere keeps it
        await until(page, "window.__ade.state().groups[0].name === 'Money'")
        await press(page, id, button="right")
        await until(page, MENU)
        await choose(page, "Pin")
        await until(page, "window.__ade.state().groups[0].pinned")
        assert (await pushed(page)).index(order[4]) == 0                     # on top, pinned last
        await press(page, id, button="right")
        assert await until(page, MENU) == ["Rename", "Unpin", "Ungroup"]
        await choose(page, "Ungroup")
        await until(page, "!document.querySelector('.group-line')")
        assert len(await keys(page)) == len(order)                           # nobody lost
    run_pair(tmp_path, request, SCENES, checks)


def test_in_the_edit_mode_a_line_has_its_arrows_and_a_press_on_its_name_opens_the_field(tmp_path, request):
    # Catches: a group that cannot be moved without a drag; a field opened outside the mode; a trash on a group; no way
    # back when only a group was moved.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        order = await pushed(page)
        id = await group(page, order[4], order[5], name="Release")
        await press(page, id, ".group-name")                                 # outside the mode: one press folds
        await until(page, "!!document.querySelector('.group-line.folded')")
        await settle(0.7)                                                    # and one a while later opens
        await press(page, id, ".group-name")
        await until(page, "!!document.querySelector('.group-line:not(.folded)')")
        assert await page.eval(FIELD) is None                                # no field (a double press: `test_list_hands.py`)
        arrows = "[...document.querySelectorAll('.group-line .row-move')].filter((e) => e.getClientRects().length).length"
        assert await page.eval(arrows) == 0                                  # drawn in the mode alone
        await press_head(person, ".pencil")
        await until(page, "!!document.querySelector('#sessions.editing')")
        assert await page.eval(arrows) == 2
        assert await page.eval("document.querySelectorAll('.group-line .row-act, .group-line .row-pin').length") == 0
        moved = await page.eval("window.__ade.state().rows.some((r) => r.placed)")  # none by the scene
        assert not moved and await page.eval("document.querySelector('.order-back').hidden")
        await press(page, id, '.row-move[data-step="1"]')                    # one place down
        await until(page, f"window.__ade.state().rows[4].key === {order[6]!r}")
        await until(page, f"document.getElementById('told').textContent === 'Release, place 6 of {len(order)}'")
        await until(page, "!document.querySelector('.order-back').hidden")   # «newest first» can put it back
        await press(page, id, '.row-move[data-step="-1"]')                   # and up again
        await until(page, f"window.__ade.state().rows[4].key === {order[4]!r}")
        await press(page, id, ".group-name")                                 # its field
        assert (await until(page, FIELD))[0] == "Release"
        await person.key("Escape")
        assert (await drawn(page))[4][4] == "open"                           # never folded meanwhile
    run_pair(tmp_path, request, SCENES, checks)


def test_a_narrowed_list_draws_the_names_as_words_and_one_account_keeps_the_groups(tmp_path, request):
    # Catches: a match hidden by a folded group; a word that folds something; a count of sessions that are not shown.
    async def checks(person, app):
        page = person.page
        await unfolded(person)
        rows = await page.eval("window.__ade.state().rows.map((r) => [r.key, r.source || null, r.name])")
        id = await group(page, rows[3][0], rows[5][0], rows[4][0], name="Release", folded=True)  # two of one account
        assert rows[3][1] == rows[5][1] != rows[4][1]
        await command(page, "filter", {"text": rows[5][2]})                  # a whole name: one row
        await until(page, "!!document.querySelector('.group-line.plain')")
        assert (await drawn(page))[:3] == [["line", "Release", 0, "", "word"], ["in", 1, rows[5][0]], "end"]
        await press(page, id)                                                # a word: nothing
        await settle()
        assert await page.eval("window.__ade.state().groups[0].folded") is True
        await command(page, "filter", {})
        await until(page, "!document.querySelector('.group-line.plain')")
        await command(page, "filter-source", {"source": rows[5][1]})         # its account alone
        await until(page, "window.__ade.state().view.hidden_sources.length > 0")
        await settle()
        assert [one for one in await drawn(page) if one[0] == "line"] == [["line", "Release", 2, "", "folded"]]
    run_pair(tmp_path, request, SCENES, checks)

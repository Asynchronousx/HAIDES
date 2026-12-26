"""The pages of the drawer: who types into which shell, the tail a page is sent first and its
bound, the selection that shows another session's shell, and the `shell` command as the table runs it (a person's:
refused to the control endpoint). The `keys` command never reaches a shell.
"""
import asyncio                                                               # one loop per test

from ade.model.settings import SHELL_TAIL_BYTES                              # the tail's bound
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # who asks
from tests.usecases.shell_rig import KEYS, ShellRig                          # the rig with its shells

OUTSIDE = Caller(Via.CONTROL, "made-up-caller")                              # an outside caller


async def owned(rig, sink, page) -> None:
    """The page pressed in the drawer and its widget wrote the tail of the last reset it was sent."""
    rig.shells.report(page, "input", True)                                   # the owner
    rig.shells.acknowledge(page, sink.frames("reset")[-1]["n"])              # the tail written


def test_the_owning_page_types_into_the_shown_shell_and_no_other(tmp_path):
    # Catches: bytes of a page that does not own the drawer written, or bytes reaching another session's shell.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        one, page_one = await rig.joined()                                   # page 1
        two, page_two = await rig.joined()                                   # page 2
        await rig.shown(KEYS[1], one)                                        # row 2's shell
        await rig.shown(KEYS[0], one)                                        # row 1's, shown now
        await owned(rig, one, page_one)                                      # page 1 owns it
        rig.shells.acknowledge(page_two, two.frames("reset")[-1]["n"])       # page 2 wrote the tail too
        rig.shells.type_in(page_two, b"made-up from page two")               # not the owner
        rig.shells.type_in(page_one, b"made-up from page one")               # the owner
        return [p.fed for p in rig.shell_ptys()]
    assert asyncio.run(body()) == [[], [b"made-up from page one"]]           # row 2's nothing; row 1's the owner's


def test_output_goes_to_the_pages_and_a_bounded_tail_cut_at_a_line_feed(tmp_path):
    # Catches: an unbounded tail (a build printing for an hour), or a replay that starts in the middle of a line.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        sink, _ = await rig.joined()                                         # a page
        await rig.shown(KEYS[0], sink)                                       # a shell, shown
        before = len(sink.text())                                            # what came so far
        line = b"made-up line of output number 0000\r\n"                     # 36 bytes
        for _ in range(SHELL_TAIL_BYTES // len(line) + 500):                 # past the bound
            rig.shell_ptys()[0].emit(line)                                   # printed
        late, _ = await rig.joined()                                         # a page that joins now
        return len(sink.text()) - before, late.text()
    live, tail = asyncio.run(body())                                         # one run
    assert live == (SHELL_TAIL_BYTES // 36 + 500) * 36                       # every byte reached the open page
    assert 0 < len(tail) <= SHELL_TAIL_BYTES == 256 * 1024                   # bounded
    assert tail.startswith(b"made-up line") and len(tail) % 36 == 0          # whole lines from its first


def test_another_selection_shows_its_own_shell_and_keeps_the_first_running(tmp_path):
    # Catches: a selection that ends the shell it leaves, or shows that shell's text for another session.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        sink, _ = await rig.joined()                                         # a page
        await rig.shown(KEYS[0], sink)                                       # row 1's shell
        rig.shell_ptys()[0].emit(b"made-up text of row one\r\n")             # its output
        await rig.shown(KEYS[1], sink)                                       # row 2's shell
        rig.shell_ptys()[1].emit(b"made-up text of row two\r\n")             # its output
        await rig.selected(KEYS[0])                                          # back to row 1
        resets = len(sink.frames("reset"))                                   # one per change shown
        tail = sink.got[-2][1]                                               # the last tail sent
        return [p.closed for p in rig.shell_ptys()], resets, tail, rig.hub.state()["shell"]
    closed, resets, tail, part = asyncio.run(body())                         # one run
    assert closed == [False, False] and resets == 5                          # both running; join, 1, none, 2, 1
    assert tail == b"made-up text of row one\r\n" and part["running"] is True and part["session"] == KEYS[0]


def test_the_shell_command_shows_hides_toggles_and_is_refused_where_it_must_be(tmp_path):
    # Catches: a toggle that does not toggle, a show with nothing selected, or an outside caller reaching a shell.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        sink, _ = await rig.joined()                                         # a page
        await rig.sessions.poll_once()                                       # listed, nothing selected
        none = await rig.table.call("shell", {}, PAGE_CALLER)                # nothing selected
        outside = await rig.table.call("shell", {"shown": True}, OUTSIDE)    # the control endpoint
        await rig.selected(KEYS[0])                                          # a row
        answers = [await rig.table.call("shell", args, PAGE_CALLER) for args in
                   ({"shown": True}, {"shown": False}, {}, {})]               # shown, hidden, toggled twice
        return none, outside, [a["ok"] and a["result"]["shell"] for a in answers], len(rig.shell_ptys())
    none, outside, shown, count = asyncio.run(body())                        # one run
    assert none == {"ok": False, "error": "shell: no session is selected"}
    assert outside["ok"] is False and "person" in outside["error"]           # refused before its handler
    assert shown == [True, False, True, False] and count == 1                # one shell, shown as asked
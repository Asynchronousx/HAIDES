"""Two shells of one session side by side (`usecases/shell`, `usecases/shell_slot`, `model/shell_pair`): each place
has its own pages, size, tail and acknowledgement, so a byte typed in one never reaches the other; at most two a
session, `SHELLS_MAX` for all; hide and show keep both, their places and the focus. On the fakes: every pty records
what it was given, and no program is run.
"""
import asyncio                                                               # one loop per test

import pytest                                                                # a refusal raised

from ade.model.view import pick_worktree                                     # a worktree picked in Files
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # who asks
from tests.usecases.shell_rig import KEYS, ShellRig, Sink                    # the rig with its shells

OUTSIDE = Caller(Via.CONTROL, None, "made-up-caller")                 # a script of the person\'s
FULL = "shell: two shells run for this session already: ✕ or `exit` in one of them, then open another"
BOUND = "shell: 12 shells run already: `exit` in one, or hide its session, to free one"  # the frozen words


async def pair_page(rig) -> "tuple[Sink, int, Sink, int]":
    """One page with both of its sockets: the first place's (the frozen `join`) and the second's (`join_slot`)."""
    zero, one = Sink(), Sink()                                               # what each socket is sent
    return zero, rig.shells.join(zero), one, rig.shells.join_slot(one, 1)    # both joined


async def owned(rig, sink, page) -> None:
    """The page pressed in that place's widget and wrote the tail of the last reset that place sent."""
    rig.shells.report(page, "input", True)                                   # the owner of that place
    rig.shells.acknowledge(page, sink.frames("reset")[-1]["n"])              # its tail written


async def two_shells(rig, key: str = KEYS[0]) -> "tuple[Sink, int, Sink, int]":
    """A page with both sockets, `key` selected, the drawer shown (the first shell), then the «+» (the second)."""
    zero, p0, one, p1 = await pair_page(rig)                                 # both sockets of one page
    await rig.shown(key, zero)                                               # the `shell` command: the first
    await rig.shells.open_beside()                                           # the «+»: the second
    await rig.clock.advance(0)                                               # the pages follow
    return zero, p0, one, p1                                                 # for the case


def test_bytes_typed_in_each_place_reach_only_its_own_shell(tmp_path):
    # Catches: a byte typed in one of two shells written into the other (the gate of the pair), or two places that
    # share a page number so that the frozen `type_in` cannot tell them apart.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        zero, p0, one, p1 = await two_shells(rig)                            # two shells of row 1
        await owned(rig, zero, p0)                                           # the first place, owned and written
        await owned(rig, one, p1)                                            # the second place, owned and written
        rig.shells.type_in(p0, b"made-up typed left")                        # into the first
        rig.shells.type_in(p1, b"made-up typed right")                       # into the second
        return p0 != p1, [p.fed for p in rig.shell_ptys()], [p.opened.argv[1:] for p in rig.shell_ptys()]
    distinct, fed, lines = asyncio.run(body())                               # one run
    assert distinct is True and lines == [("-l",), ("-l",)]                  # two login shells, two page numbers
    assert fed == [[b"made-up typed left"], [b"made-up typed right"]]        # each its own bytes only


def test_each_shell_is_told_the_size_of_its_own_widget(tmp_path):
    # Catches: one size told to both ptys (the right half's shell drawn at the whole drawer's width, or the reverse).
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        zero, p0, one, p1 = await two_shells(rig)                            # two shells
        await owned(rig, zero, p0)                                           # owners: their sizes are taken
        await owned(rig, one, p1)                                            # both
        rig.shells.resize(p0, 70, 20)                                        # the left widget's grid
        rig.shells.resize(p1, 64, 20)                                        # the right widget's grid
        return [p.sizes[-1] for p in rig.shell_ptys()]
    assert asyncio.run(body()) == [(70, 20), (64, 20)]                       # each its own


def test_a_places_bytes_wait_for_that_places_reset_to_be_acknowledged(tmp_path):
    # Catches: for the second place, the widget's answers to the second shell's tail written into it, or an
    # acknowledgement of the first place opening the second.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        zero, p0, one, p1 = await two_shells(rig)                            # two shells
        await owned(rig, zero, p0)                                           # the first place written
        rig.shells.report(p1, "input", True)                                 # the second owned, not acknowledged
        rig.shells.type_in(p1, b"\x1b[24;1R")                                # an answer to its tail: dropped
        rig.shells.acknowledge(p1, zero.frames("reset")[-1]["n"] + 7)        # a number that is not its reset's
        rig.shells.type_in(p1, b"made-up early")                             # dropped too
        rig.shells.acknowledge(p1, one.frames("reset")[-1]["n"])             # its own reset's tail written
        rig.shells.type_in(p1, b"made-up keys")                              # typed after it
        return [p.fed for p in rig.shell_ptys()]
    assert asyncio.run(body()) == [[], [b"made-up keys"]]                    # only what came after its own ack


def test_a_third_shell_is_refused_in_words_and_the_bound_counts_every_shell(tmp_path):
    # Catches: a third shell beside two, a refusal not said in the drawer, or a pair counted once against the bound
    # of twelve (thirteen ptys of the person's login shell).
    async def body():
        rig = ShellRig(tmp_path, rows=8)                                     # eight rows
        zero, _, _, _ = await two_shells(rig, KEYS[0])                       # two shells of row 1
        with pytest.raises(RuntimeError) as full:                            # a third
            await rig.shells.open_beside()                                   # the «+» once more
        await rig.clock.advance(0)                                           # pushed
        note = rig.hub.state()["shell"]["note"]                              # said in the drawer
        for key in KEYS[1:5]:                                                # four more rows, two shells each: ten
            await rig.shown(key, zero)                                       # the first
            await rig.shells.open_beside()                                   # the second
        await rig.shown(KEYS[5], zero)                                       # row 6, one shell: eleven
        await rig.shown(KEYS[6], zero)                                       # row 7, one shell: twelve
        with pytest.raises(RuntimeError) as bound:                           # the eighth row's first
            await rig.shown(KEYS[7], zero)                                   # refused by `shell`
        await rig.shown(KEYS[5], zero)                                       # back to row 6: one runs, none starts
        with pytest.raises(RuntimeError) as again:                           # a thirteenth by its «+»
            await rig.shells.open_beside()                                   # refused too
        return str(full.value), note, str(bound.value), str(again.value), sum(not p.closed for p in rig.shell_ptys())
    full, note, bound, again, live = asyncio.run(body())                     # one run
    assert full == note == FULL                                              # the third, said
    assert bound == again == BOUND and live == 12                            # the bound counts both of each pair


def test_a_shells_own_exit_beside_another_leaves_it_the_width_and_the_last_closes_the_drawer(tmp_path):
    # Catches: the drawer closed (or a half left empty) when one of two exits; a drawer left open on no shell.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        await two_shells(rig)                                                # two shells, the second focused
        await rig.clock.advance(5)                                           # they ran a while
        rig.shell_ptys()[1].end(0)                                           # the second's `exit`
        await rig.clock.advance(0)                                           # the pages follow
        after_one = rig.hub.view.shell, rig.hub.state()["shell"]             # the drawer, the part
        rig.shell_ptys()[0].end(0)                                           # the first's `exit`
        await rig.clock.advance(0)                                           # the pages follow
        ended = [e for e in rig.log.events if e[0] == "shell.ended"]         # logged
        return after_one, rig.hub.view.shell, rig.hub.state()["shell"], ended
    (shown, part), closed, last, ended = asyncio.run(body())                 # one run
    assert shown is True and part["slots"] == [0] and part["focus"] == 0     # the first takes the width and the keys
    assert part["running"] is True and part["add_words"] == "Open a second shell beside this one"  # «+» again
    assert closed is False and last["slots"] == [] and last["running"] is False  # the last one closed the drawer
    assert ended == [("shell.ended", {"session": KEYS[0], "code": 0})] * 2   # both, with their fields


def test_a_hidden_or_deleted_session_ends_both_of_its_shells(tmp_path):
    # Catches: the second shell of a session left running after its session left the list (a login shell nobody
    # can see or end).
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        zero, _, _, _ = await two_shells(rig, KEYS[0])                       # two shells of row 1
        await rig.shown(KEYS[1], zero)                                       # row 2's first
        await rig.shells.open_beside()                                       # and its second
        assert (await rig.table.call("hide", {"session": KEYS[0]}, OUTSIDE))["ok"]  # row 1 hidden from outside
        await rig.sessions.poll_once()                                       # a whole read
        hidden = [p.closed for p in rig.shell_ptys()]                        # row 1's two ended
        rig.cli.entries = [entry for entry in rig.cli.entries if entry["id"] != KEYS[1]]  # row 2 gone (deleted)
        await rig.sessions.poll_once()                                       # a whole read
        return hidden, [p.closed for p in rig.shell_ptys()]
    hidden, deleted = asyncio.run(body())                                    # one run
    assert hidden == [True, True, False, False] and deleted == [True] * 4    # each session's two, together


def test_hide_and_show_keep_both_shells_in_their_places_with_the_focus(tmp_path):
    # Catches: a hide that ends a shell (hide is not close), a show that starts a new one, places swapped, the focus
    # lost; another session's shells drawn for this one.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        zero, p0, _, _ = await two_shells(rig, KEYS[0])                      # two shells, the second focused
        rig.shells.report(p0, "input", True)                                 # the person typed in the first
        await rig.clock.advance(0)                                           # pushed
        focus = rig.hub.state()["shell"]["focus"]                            # recorded
        await rig.shells.show(False)                                         # hidden
        await rig.shells.show(True)                                          # shown again
        await rig.clock.advance(0)                                           # pushed
        again = rig.hub.state()["shell"]                                     # the same two?
        await rig.selected(KEYS[1])                                          # another session: none of its own
        other = rig.hub.state()["shell"]                                     # its part
        await rig.selected(KEYS[0])                                          # back
        back = rig.hub.state()["shell"]                                      # the two again
        return focus, again, other, back, [p.closed for p in rig.shell_ptys()]
    focus, again, other, back, closed = asyncio.run(body())                  # one run
    assert focus == 0 and closed == [False, False]                           # the focus followed; none ended
    assert (again["slots"], again["focus"]) == ([0, 1], 0) == (back["slots"], back["focus"])  # same places, same keys
    assert other["slots"] == [] and other["running"] is False and other["session"] == KEYS[1]  # its own: none


def test_end_slot_ends_one_shell_as_the_backends_end_does(tmp_path):
    # Catches: a «✕» that only hangs up (a shell that ignores the hang-up runs on, unseen), an end not logged, or the
    # drawer left open when the last one ends; a late «✕» on an empty place ending something else.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        await two_shells(rig)                                                # two shells
        right = rig.shell_ptys()[1]                                          # the second's pty
        right.survives_hangup = True                                         # a job that ignores the hang-up
        await rig.shells.end_slot(KEYS[0], 1)                                # the «✕» of the second, pressed twice
        await rig.clock.advance(0)                                           # pushed
        one = rig.hub.view.shell, rig.hub.state()["shell"]                   # the first takes the width
        with pytest.raises(RuntimeError) as late:                            # a second «✕» on the same place
            await rig.shells.end_slot(KEYS[0], 1)                            # nothing runs there
        await rig.shells.end_slot(KEYS[0], 0)                                # the last one
        await rig.clock.advance(0)                                           # pushed
        events = [e for e in rig.log.events if e[0] == "shell.ended"]        # logged
        return (right.closed, right.signalled), one, str(late.value), rig.hub.view.shell, events
    right, (shown, part), late, closed, events = asyncio.run(body())         # one run
    assert right == (True, True)                                             # ended by the signals after the hang-up
    assert shown is True and (part["slots"], part["focus"]) == ([0], 0)      # the other takes the width and the keys
    assert late == "shell: no shell runs in that place of this session: nothing ended"
    assert closed is False and [e[1]["session"] for e in events] == [KEYS[0]] * 2  # the drawer closed; two ends


def test_the_second_starts_in_the_folder_files_shows_at_its_own_start(tmp_path):
    # Catches: the «+» starting in another folder than the first's rule (the folder Files shows when it starts).
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        rig.fs.add_dir("/home/user/project-1-wt")                            # a second worktree on the fake disk
        zero, _, _, _ = await pair_page(rig)                                 # both sockets
        await rig.shown(KEYS[0], zero)                                       # the first, in the session's folder
        rig.hub.apply(lambda view: pick_worktree(view, KEYS[0], "/home/user/project-1-wt"))  # Files shows another
        await rig.shells.open_beside()                                       # the «+»
        return [p.opened.cwd for p in rig.shell_ptys()]
    assert asyncio.run(body()) == ["/home/user/project-1", "/home/user/project-1-wt"]  # each at its own start


def test_a_row_that_changes_its_key_keeps_both_of_its_shells(tmp_path):
    # Catches: for a pair, a woken row's second shell lost with its old key, or its places mixed up.
    sid = "00000000-0000-4000-8000-0000000000b2"                             # the conversation
    async def body():
        from tests.usecases.rig import entry                                 # list entries
        rig = ShellRig(tmp_path, entries=[entry("000000b2", sessionId=sid), entry(KEYS[2])])  # two rows
        await two_shells(rig, "000000b2")                                    # two shells of the first
        rig.cli.entries = [entry("000000c2", sessionId=sid), entry(KEYS[2])]  # woken under a new key
        await rig.sessions.poll_once()                                       # a whole read
        await rig.clock.advance(0)                                           # the shells' turn
        await rig.selected("000000c2")                                       # the row under its new key
        return rig.hub.state()["shell"], [p.closed for p in rig.shell_ptys()]
    part, closed = asyncio.run(body())                                       # one run
    assert part["slots"] == [0, 1] and part["running"] is True and closed == [False, False]  # both followed


def test_the_two_commands_are_the_persons_and_reach_the_shells(tmp_path):
    # Catches: an outside caller opening or ending the person's shells, or a command that does not reach them.
    async def body():
        rig = ShellRig(tmp_path)                                             # three rows
        zero, _, _, _ = await pair_page(rig)                                 # both sockets
        await rig.shown(KEYS[0], zero)                                       # the first
        refused = [await rig.table.call("open-shell", {}, OUTSIDE),          # the «+» from outside
                   await rig.table.call("end-shell", {"slot": 0}, OUTSIDE)]   # the «✕» too
        opened = await rig.table.call("open-shell", {}, PAGE_CALLER)         # the page's «+»
        ended = await rig.table.call("end-shell", {"slot": 0}, PAGE_CALLER)  # the page's «✕», the selected row
        await rig.clock.advance(0)                                           # pushed
        return refused, opened, ended, [p.closed for p in rig.shell_ptys()], rig.hub.state()["shell"]["slots"]
    refused, opened, ended, closed, slots = asyncio.run(body())              # one run
    assert all(a["ok"] is False and "person" in a["error"] for a in refused)  # refused before the handlers
    assert opened["ok"] is True and opened["result"]["shell"] is True        # the view, the drawer shown
    assert ended["ok"] is True and closed == [True, False] and slots == [1]  # the first ended; the second alone

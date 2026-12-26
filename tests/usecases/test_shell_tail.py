"""A shell's last output by the grids it was drawn on (`usecases.shell_tail`), and what a page is sent of it when the
shell is shown again (`usecases.shell_slot`)."""
import asyncio                                                               # one loop per test

from ade.model.settings import SHELL_TAIL_BYTES                              # the bound
from ade.usecases.shell_tail import GRIDS_MAX, Tail                          # under test
from tests.usecases.shell_rig import KEYS, ShellRig                          # the rig with its shells

WIDE, NARROW = (100, 12), (45, 12)                                           # a pane, and with a file beside it


def test_what_was_drawn_stays_with_the_grid_it_was_drawn_on():
    # Catches: bytes of a wide pane given out as a narrow one's, or a part begun for a grid nothing was drawn on.
    tail = Tail(*WIDE)                                                       # opened wide
    assert tail.parts() == []                                                # nothing yet
    tail.add(b"one "), tail.add(b"two "), tail.sized(*WIDE), tail.add(b"three ")  # the same grid told again
    tail.sized(*NARROW), tail.add(b"four ")                                  # narrower
    tail.sized(60, 12), tail.sized(*NARROW), tail.add(b"five ")              # wider and back, nothing drawn between
    tail.sized(*WIDE)                                                        # nothing drawn since
    assert tail.parts() == [(WIDE, b"one two three "), (NARROW, b"four five ")]  # two


def test_the_oldest_goes_first_with_its_grid_and_never_in_the_middle_of_a_line():
    # Catches: a bound for each part (a dragged edge keeps eight times as much), or half a line at the top of a shell.
    tail, line = Tail(*WIDE), b"made-up line of output number 0000\r\n"      # 36 bytes
    tail.add(line * 10), tail.sized(*NARROW)                                 # the first part
    for _ in range(SHELL_TAIL_BYTES // len(line) + 500):                     # past the bound
        tail.add(line)
    (grid, drawn), = tail.parts()                                            # one is left
    assert grid == NARROW and 0 < len(drawn) <= SHELL_TAIL_BYTES             # the last one's, bounded
    assert drawn.startswith(b"made-up line") and len(drawn) % len(line) == 0  # whole lines from its first
    tail.sized(*WIDE), tail.add(line * 100)                                  # the bound counts both
    assert sum(len(one) for _grid, one in tail.parts()) <= SHELL_TAIL_BYTES and tail.parts()[1] == (WIDE, line * 100)


def test_an_edge_dragged_all_day_keeps_a_few_grids_and_every_byte():
    # Catches: a page that takes a hundred grids one after the other to show a shell, or bytes lost with their grid.
    tail = Tail(*WIDE)                                                       # opened
    for n in range(30):                                                      # thirty widths
        tail.sized(50 + n, 12), tail.add(b"%02d " % n)                       # something drawn on each
    parts = tail.parts()                                                     # what is kept
    assert len(parts) == GRIDS_MAX and parts[-1] == ((79, 12), b"29 ")       # the last ones, as they were
    assert b"".join(drawn for _grid, drawn in parts) == b"".join(b"%02d " % n for n in range(30))  # every byte, in order
    assert parts[0] == ((72, 12), b"".join(b"%02d " % n for n in range(23)))  # the oldest joined


def test_a_shell_shown_again_is_sent_the_grid_of_each_part(tmp_path):
    # Catches: a shell that was narrower for a while drawn again on one grid alone (its cursor rows away from its prompt),
    # or a grid said where the whole tail was drawn on the one the pages have.
    async def body():
        rig, sent = ShellRig(tmp_path), []                                   # three rows; what came after each reset
        sink, page = await rig.joined()                                      # a page
        rig.shells.report(page, "input", True), rig.shells.resize(page, *WIDE)  # the owner, wide
        await rig.shown(KEYS[0], sink)                                       # row 1's shell
        shell = rig.shell_ptys()[0]                                          # its terminal
        for size in (WIDE, NARROW, WIDE):                                    # a file opened beside it, closed again
            rig.shells.resize(page, *size), shell.emit(b"%d " % size[0])     # drawn on each
            await rig.selected(KEYS[1]), await rig.selected(KEYS[0])         # another session, and back
            last = max(n for n, (_, what) in enumerate(sink.got) if isinstance(what, dict) and what["type"] == "reset")
            sent.append([(what.get("cols") or what["type"]) if kind == "frame" else what for kind, what in sink.got[last + 1:]])
        return sent
    alone, narrower, back = asyncio.run(body())                              # three times
    assert alone == [b"100 ", "tail"]                                        # as it always was
    assert narrower == [100, b"100 ", 45, b"45 ", "tail"]                    # each on its own
    assert back == [100, b"100 ", 45, b"45 ", 100, b"100 ", "tail"]          # the grid of now as well

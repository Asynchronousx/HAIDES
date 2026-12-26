"""What a terminal kept by the backend calls the session it shows (`usecases/held_view`), in the title of its window or
in its reports, and when that is another session. In the order of the real programs, read by read.
Would catch: a row that is given the name, or the conversation, of another session.
"""
import base64                                                                # a report's arguments

import pytest                                                                # the tables

from ade.usecases import held_view                                           # one of its readers, counted
from tests.usecases.held_view_rig import World, says                         # a view over a pty that runs nothing

T, W = "\x1b]2;{} | w\x07", "\x1b]2;w\x07"                                   # a window with a session's name, and none
WORKS, RESTS = "\x1b]7501;state=working\x07", "\x1b]7501;state=idle\x07"


@pytest.fixture
def world():
    """A view that is open, no page on it."""
    return World()


def test_the_name_in_a_windows_title_is_told_once(world):
    """A sign in it turns ten times a second, and the name stays; it is no word of what the program does."""
    # Catches: every row read again ten times a second; a new session told as started before it has said a word.
    world.view._name_in = lambda title: title.partition(" ")[2]
    told = lambda: sum(what == "changed" for what, _ in world.done)
    for title, name, changes in (("w", "", 0), ("a one", "one", 1), ("b one", "one", 1), ("c t\u202ewo", "two", 2),
                                 ("w", "", 3)):                              # made safe before it is read
        world.pty.emit(f"\x1b]2;{title}\x07".encode())
        assert (world.view.name, told()) == (name, changes)
    assert not world.view.news.is_set()


@pytest.mark.parametrize("reads, name, left, begun, changes", [
    ([T.format("one"), W, RESTS, WORKS, T.format("one")], "one", 1, True, 5),  # a new one
    ([T.format("one"), W + RESTS + WORKS + T.format("one")], "one", 1, True, 2),  # and all at once
    ([T.format("one"), W + T.format("one")], "one", 1, False, 2),            # one of that name is picked, or a copy
    ([T.format("one"), W + T.format("two") + WORKS], "two", 1, False, 2),    # one that is at work
    ([T.format("one") + WORKS + W + T.format("two")], "two", 1, False, 1),   # what the one before did is no sign
    ([T.format("one"), WORKS, T.format("two"), RESTS + WORKS], "two", 0, False, 3),  # it is called otherwise
    ([WORKS, T.format("one"), WORKS], "one", 0, False, 2),                   # the first one of the terminal
    ([T.format("one"), W, WORKS, RESTS, T.format("one"), W], "", 2, False, 5),  # and it has gone again
    ([T.format("one"), WORKS, W + "\x1b]9;a notice\x07"], "", 1, False, 3),  # a notice says nothing of what it does
    ([T.format("one"), W, "\x1b]9;4;3\x07"], "", 1, True, 3),                # and a progress bar does
    ([T.format("one"), WORKS, W, WORKS], "", 1, True, 4),                    # it says the same, of another session
    ([T.format("one"), "\x1b]2;\x07"], "", 1, False, 2),                     # a window without any title
    ([T.format("one"), W.replace("2;", "0;") + T.format("two")], "two", 1, False, 2),  # a title written the other way
])
def test_another_session_in_its_window(world, reads, name, left, begun, changes):
    """A name that goes is one session less, however short it is gone; what works then before it has a name was begun
    there. Each step is told once."""
    # Catches: a copy taken for the session it was made of; one picked in the terminal taken for a new one.
    world.view._name_in = lambda title: title.rpartition(" | ")[0]
    for read in reads:
        world.pty.emit(read.encode())
    assert (world.view.name, world.view.left, world.view.begun) == (name, left, begun)
    assert sum(what == "changed" for what, _ in world.done) == changes


def test_another_session_in_its_reports(world):
    """A CLI that names it there says a state without a name for another one. A part of it has a name of its own."""
    # Catches: a row that opens the conversation from before, and one called like a subagent, or taken for another's.
    title = base64.b64encode("Mend \u202ethe bill".encode()).decode()        # made safe, as any word of a program is
    seen = []
    for word in (f"state=working:title={title}", "id=sub:state=blocked:kind=permission", "id=sub:state=clear",
                 f"state=done:title={title}", "state=idle", "state=working", "state=clear"):
        world.pty.emit(says(word))
        seen.append((world.view.name, world.view.left, world.view.begun))
    named = ("Mend the bill", 0, False)
    assert seen == [named] * 4 + [("", 1, False), ("", 1, True), ("", 1, True)]
    world.pty.emit(says(f"state=done:title={title}"))
    world.pty.emit(b"\x1b]2;w\x07" + says(f"state=done:title={title}") + says("state=idle"))  # in one read, in order
    assert (world.view.name, world.view.left, world.view.begun) == ("", 2, False)


def test_each_part_of_a_read_is_looked_at_once(world, monkeypatch):
    """However many names and states it holds."""
    # Catches: a window that stands still while a program in it has turned its sign a thousand times.
    seen, apply = [], held_view.switches.apply
    monkeypatch.setattr(held_view.switches, "apply", lambda now, found: seen.append(len(found)) or apply(now, found))
    world.pty.emit((T.format("one") + "\x1b[?2004h" + WORKS + "\x1b[?2004l").encode() * 100)
    assert sum(seen) == 400


def test_a_name_that_is_taken_back_between_two_steps_is_no_change(world):
    """A CLI may name its session only while it works: the name stands until there is another."""
    # Catches: every row read and pushed again at each step of a turn.
    for word in ("id=0a0a:state=working", "id=0a0a:state=clear", "id=0a0a:state=working", "id=0b0b:state=working"):
        world.pty.emit(says(word))
        assert world.view.named == (("0a0a", "0b0b") if "0b0b" in word else ("0a0a",))
    assert [state for what, state in world.done if what == "changed"] == ["working", "working"]

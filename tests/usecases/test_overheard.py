"""A terminal that is listened to (`usecases/overheard`): to its program and to the app it is the pty it wraps."""
import asyncio                                                               # its open is a coroutine

from ade.model.terminal.program_resume import TOKEN_NAME                     # the variable with its token
from ade.usecases.overheard import Overheard                                 # under test
from tests.fakes.clock import FakeClock                                      # time by hand
from tests.fakes.pty_bridge import FakePty                                   # a pty that runs nothing
from tests.unit.model.test_cli_check_heard import PID, TOKEN, says, signed   # what a program says


def listened() -> "tuple[Overheard, FakePty, FakeClock]":
    """One that is open, with the made-up token, and the two it is made of."""
    pty, clock = FakePty(), FakeClock()
    pty.pid = PID                                                            # its program
    ear = Overheard(pty, clock)
    ear.on_output(lambda data: None), ear.on_exit(lambda code: None)
    asyncio.run(ear.open(("madeup",), "/work", {TOKEN_NAME: TOKEN}, 80, 24))
    return ear, pty, clock


def test_who_answers_a_program_hears_it_first():
    """The app's own reader has every byte, as it came, before anything else is done with it."""
    # Catches: a program that waits a quarter of a second for its answer and is answered later in a check than in the
    # app: a no that nobody would see in the window.
    pty, order = FakePty(), []
    ear = Overheard(pty, FakeClock())
    ear.on_output(lambda data: order.append((data, ear.heard.asked)))        # what was known when it was handed on
    asyncio.run(ear.open(("madeup",), "/work", {}, 80, 24))
    pty.emit(b"\x1b]7501;"), pty.emit(b"?\x07hello")                         # a question in two pieces
    assert order == [(b"\x1b]7501;", False), (b"?\x07hello", False)] and ear.heard.asked


def test_everything_else_is_the_terminals_own():
    """Its size, what is typed, its program's number and its end go through; how it ended is kept as well."""
    # Catches: a program that is never told its size in a check, or one whose end nobody hears.
    pty, ended = FakePty(), []
    pty.pid = PID
    ear = Overheard(pty, clock := FakeClock())
    ear.on_exit(ended.append)
    asyncio.run(ear.open(("madeup", "-x"), "/work", {"A": "1"}, 80, 24))
    ear.resize(81, 24), ear.feed_pty(b"answer")
    assert (pty.opened.argv, pty.opened.cwd, pty.opened.env) == (("madeup", "-x"), "/work", {"A": "1"})
    assert pty.sizes == [(81, 24)] and pty.fed == [b"answer"] and ear.pid == PID and ear.ran
    asyncio.run(clock.advance(3.0))
    pty.end(7)
    assert ended == [7] and (ear.code, ear.over - ear.began) == (7, 3.0)


def test_the_moments_are_those_of_the_first_letter_and_of_what_was_new():
    """A sequence draws nothing. New is another state, and the first word to read; the same state again is not, nor is
    more to read."""
    # Catches: «something to read after 0.1 s», said of a program that had only switched to its own screen; «opened»,
    # said of one that wrote why it cannot run, a second after its start, and ended.
    ear, pty, clock = listened()
    began, new = ear.began, []
    for data in (b"\x1b[?1049h", says("state=idle").encode(), b"Ready", says("state=idle").encode(), b"More",
                 says("state=working").encode()):
        asyncio.run(clock.advance(1.0))
        pty.emit(data)
        new.append(ear.spoke - began)
    assert (ear.drew - began, new, ear.heard.letters) == (3.0, [0.0, 2.0, 3.0, 3.0, 3.0, 6.0], 9)


def test_a_way_back_is_held_against_this_terminals_token():
    """The one its program was given, by this clock, from the program itself."""
    # Catches: a right line refused, or one of another terminal taken.
    ear, pty, _ = listened()
    pty.strangers.add(99)                                                    # a command it runs
    pty.emit(signed(pid="99").encode()), pty.emit(signed().encode())
    assert [way.pid for way in ear.heard.ways] == [PID] and "process 99" in ear.heard.refused[0]

"""A session's terminal kept by the backend (`usecases/held_view`), over a pty that runs nothing: the order of what is
done with each read, what a page is given when it comes, what stays when it goes. A program in a real terminal is in
`tests/usecases/test_held_traps.py`.
"""
import asyncio                                                               # the calls that wait
import base64                                                                # a report's arguments
import hashlib                                                               # and its checksum

import pytest                                                                # the tables

from ade.adapters.pty_bridge import PtyClosed                                # a program that has ended
from ade.model.terminal.program_resume import is_token                       # what a program may be given
from ade.usecases import held_view                                           # one of its readers, broken on purpose
from ade.usecases.held_view import HeldView                                  # under test
from ade.usecases.redraw import BOUND_S                                      # a program that never draws a screen
from tests.fakes.clock import FakeClock                                      # a clock that waits
from tests.fakes.log import FakeLog                                          # what is said
from tests.fakes.pty_bridge import FakePty                                   # a pty that runs nothing
from tests.usecases.held_view_rig import LINE, World, says                   # a view over it, and what happened

STATUS = b"\x1b]7501;?:states=idle"                                          # how the answer to the status starts
ASKED = b"\x1b]7501;?\x07\x1b[c"                                             # the two questions of a real one
DEVICE = b"\x1b[?62;22c"                                                     # the answer to the second


def resumes_as(token: str, now: float, pid: int = 77) -> bytes:
    """A report of how to come back, as the program signs it."""
    argv = ",".join(base64.b64encode(one.encode()).decode() for one in ("/made/bin/madeup", "--session", "ses_9"))
    body = f"pid={pid}:time={int(now)}:argv={argv}"
    return f"\x1b]7577;{body}:mac={hashlib.sha256(f'{body}:{token}'.encode()).hexdigest()}\x07".encode()


@pytest.fixture
def world():
    """A view that is open, no page on it."""
    return World()


def test_it_runs_its_line_with_the_variables_given(world):
    """The line, its folder, its variables, the terminal's token and no other, at the size given; the log has none of
    its words. The next terminal has another token."""
    # Catches: a prompt or a token in the log, a variable of the app's own in the program, one token for all: a program
    # in one terminal could then speak for a session in another.
    opened, other = world.pty.opened, World().pty.opened
    token = opened.env["OSC7577_TOKEN"]
    assert (opened.argv, opened.cwd, opened.env) == (LINE.argv, "/made/w", {"A": "1", "OSC7577_TOKEN": token})
    assert is_token(token) and token != other.env["OSC7577_TOKEN"]
    assert (opened.cols, opened.rows) == (120, 40)
    assert world.view.alive and world.log.events == [
        ("held.open", {"session": "0a", "pid": None, "cols": 120, "rows": 40})]


def test_a_program_that_does_not_start(monkeypatch):
    """The pty's own refusal reaches the caller, and nothing is said to run."""
    # Catches: a row that says «working» over a folder that is gone.
    pty, view = FakePty(), None

    async def refused(*_args):                                               # as a folder that is gone
        raise FileNotFoundError("/made/w")
    monkeypatch.setattr(pty, "open", refused)
    view = HeldView("0a", pty, FakeClock(), FakeLog(), lambda: None, lambda: None)
    with pytest.raises(FileNotFoundError):
        asyncio.run(view.start(LINE, {}, 80, 24))
    assert not view.alive


# The answers

def test_both_questions_get_one_write_the_status_first(world):
    """The two questions of one read: one write, the status before the device, before the page sees a byte of them."""
    # Catches: an answer that comes after the page's drawing, or after the device's: a program that then never says what
    # it is doing (measured on a real one: 0 of 6 runs with an answer a third of a second late).
    world.show()
    world.done.clear()
    world.pty.emit(b"text" + ASKED + b"more")                                # in the middle of a drawing
    (first, written), (second, drawn) = world.done                           # two things, in this order
    assert (first, second) == ("write", "page") and drawn == b"text" + ASKED + b"more"
    assert written.startswith(STATUS) and written.endswith(b"\x07" + DEVICE)  # closed as the question was


@pytest.mark.parametrize("at", range(1, len(ASKED)))
def test_a_question_cut_between_two_reads_is_answered_once(world, at):
    """The same two, cut at each byte: each answer once, the status first, and out as soon as its question is whole,
    without waiting for the second read."""
    # Catches: an answer lost at the edge of a read, or given twice: the second would be typed into the program.
    world.pty.emit(ASKED[:at])
    early = b"".join(data for what, data in world.done if what == "write")   # what the first read got
    world.pty.emit(ASKED[at:])
    writes = [data for what, data in world.done if what == "write"]
    assert b"".join(writes).count(b"7501") == 1 and b"".join(writes).endswith(DEVICE)
    assert early.startswith(STATUS) == (at >= ASKED.index(b"\x1b[c"))        # out as soon as it was whole


def test_the_backend_answers_with_and_without_a_page(world):
    """No page, a page, a page gone again: the same answer each time, and nothing is ever written unasked."""
    # Catches: a session that waits for ever because its window is closed.
    for step in (lambda: None, world.show, lambda: asyncio.run(world.view.close())):  # three moments
        step()
        before = len([1 for what, _ in world.done if what == "write"])
        world.pty.emit(b"just text \x1b[1;31mred\x1b[m\r\n" + says("state=working"))  # no question
        assert len([1 for what, _ in world.done if what == "write"]) == before
        world.pty.emit(b"\x1b[6n")                                           # one
        assert [data for what, data in world.done if what == "write"][before:] == [b"\x1b[1;1R"]


def test_an_answer_to_a_program_that_has_ended_is_dropped(world):
    """It asked, and ended before the answer: nothing fails, and the page still draws its last bytes."""
    # Catches: an exception in the loop's reader, that leaves the last words of a program unread.
    world.show()

    def closed(_data):                                                       # the real pty's refusal
        raise PtyClosed("the pty is not open: nothing was written")
    world.pty.feed_pty = closed
    world.pty.emit(ASKED)
    assert world.done[-1] == ("page", ASKED)
    assert [kind for kind, _ in world.log.events] == ["held.open"]           # and its reading goes on


# What it says

def test_its_state_is_kept_and_told(world):
    """A report changes the state and is told once; one that says the same, or a drawing, is not told."""
    # Catches: a list drawn again at every byte of a busy program.
    world.pty.emit(says("state=working:app=madeup"))
    world.pty.emit(b"drawing" * 100)
    world.pty.emit(says("state=working:app=madeup"))                         # the same again
    world.pty.emit(says("state=blocked:kind=permission:app=madeup"))
    assert [state for what, state in world.done if what == "changed"] == ["working", "blocked"]
    assert (world.view.said.state, world.view.said.kind) == ("blocked", "permission")


def test_a_rest_after_work_is_told_once_it_has_stood(world):
    """At rest for an instant between two steps: the row never says it. At the end of the turn it does, half a second
    later and once, in the last word that was said. A question and a failure are told at once, a rest after them too."""
    # Catches: a person called for a turn that goes on; a row that says «working» for ever; a question shown late.
    told = lambda: [state for what, state in world.done if what == "changed"]
    for word, passes in (("working", 0), ("idle", 0.2), ("working", 0.6), ("idle", 0.3), ("done", 0.1)):
        world.pty.emit(says(f"state={word}"))
        world.advance(passes)
    assert told() == ["working"]
    world.advance(0.1)                                                       # half a second after its first rest
    assert told() == ["working", "done"] and world.view.used == world.clock.monotonic()
    world.advance(60)
    assert told() == ["working", "done"]
    for word in ("working", "blocked:kind=permission", "idle", "working", "error"):
        world.pty.emit(says(f"state={word}"))
    assert told()[2:] == ["working", "blocked", "idle", "working", "error"]
    world.pty.emit(says("state=working") + says("state=clear"))              # it takes back all it said
    world.pty.emit(says("state=working"))
    world.pty.emit(says("state=clear"))
    assert world.view.said.state == "working"
    world.advance(0.5)
    assert world.view.said is None and told()[-1] is None and world.view.spoken  # it has spoken, and took it back


@pytest.mark.parametrize("words", [(("idle", 0.3), ("working", 0.1), ("idle", 0.4)),
                                   (("idle", 0.1), ("done", 0.1), ("working", 0.1), ("idle", 0.4)),
                                   (("done", 0.4), ("working", 0.0), ("done", 0.4))], ids=str)
def test_each_rest_has_to_stand_by_itself(world, words):
    """A rest begins anew after each word of work: what the one before it had waited does not count."""
    # Catches: an old wait that ends in the middle of the next rest, and tells it after a tenth of a second.
    world.pty.emit(says("state=working"))
    for word, passes in words:
        world.pty.emit(says(f"state={word}"))
        world.advance(passes)
    assert world.view.said.state == "working"
    world.advance(0.1)                                                       # half a second after the last rest began
    assert world.view.said.state == words[-1][0]


def test_a_sign_in_that_the_cli_does_itself_is_not_told(world):
    """Said as it starts and taken back a moment later: no row says it, and the view has not spoken until then."""
    # Catches: an orange row and a sound for nothing; a session opened again that loses what it said last.
    told = lambda: [(one.state, one.kind) if (one := world.view.said) else None, world.view.spoken]
    world.pty.emit(says("state=blocked:kind=auth"))
    world.advance(2.9)
    assert world.done == [] and told() == [None, False] and not world.view.news.is_set()
    world.pty.emit(says("state=idle"))                                       # it is signed in
    assert told() == [("idle", None), True] and world.view.news.is_set()
    world.advance(60)
    assert world.done == [("changed", "idle")]


def test_a_sign_in_that_stands_is_told(world):
    """After three seconds, also in the middle of a turn. What comes meanwhile goes by its own rule: work, a question at
    once, a rest after half a second."""
    # Catches: a person who is never told that the CLI waits for them; a rest told late, or a sign-in early, by the wait
    # of the word before.
    word = lambda: world.view.said and (world.view.said.state, world.view.said.kind)
    world.pty.emit(says("state=blocked:kind=auth"))
    world.advance(3)
    assert word() == ("blocked", "auth")
    for then, passes, tells in (("working", 0, ("working", None)), ("idle", 0.4, ("working", None)),
                                ("blocked:kind=auth", 2.9, ("working", None)), ("idle", 0.4, ("working", None)),
                                ("idle", 0.1, ("idle", None)), ("blocked:kind=auth", 1, ("idle", None)),
                                ("blocked:kind=permission", 0, ("blocked", "permission")),
                                ("blocked:kind=auth", 2.9, ("blocked", "permission")),
                                ("blocked:kind=auth", 0.1, ("blocked", "auth"))):
        world.pty.emit(says(f"state={then}"))
        world.advance(passes)
        assert word() == tells, (then, passes)


def test_a_rest_that_has_not_stood_is_the_last_word_all_the_same():
    """The program ends right after its last word, the app closes it, or the app itself is about to end: nobody waits,
    and nothing is told later."""
    # Catches: a turn that ended and is never told; a row that says «working» of a session at rest for days.
    for last, how, said in (("done", "ends", "done"), ("idle", "ends", None), ("done", "hung", "done"),
                            ("idle", "hung", "idle"), ("idle", "settled", "idle")):
        world = World()
        world.pty.emit(says("state=working"))
        world.pty.emit(says(f"state={last}"))
        assert world.view.said.state == "working"                            # not yet
        if how == "ends":
            world.pty.end(0)
        elif how == "hung":
            asyncio.run(world.view.hang_up())
        else:
            world.view.settle()
        assert (world.view.said and world.view.said.state) == said, (last, how)
        count = len(world.done)
        world.advance(60)
        world.view.settle()
        assert len(world.done) == count, (last, how)                         # and it is told once


def test_how_it_comes_back_is_kept_and_told(world):
    """A report signed with this terminal's token is kept and told; the same signed with another's is no report."""
    # Catches: a session that cannot be opened again; the id of another session, printed by any text on the screen.
    world.pty.emit(resumes_as(world.pty.opened.env["OSC7577_TOKEN"], world.clock.now()))
    assert [one.argv for one in world.view.resumes.kept] == [("/made/bin/madeup", "--session", "ses_9")]
    assert world.done == [("changed", None)]
    other = World()
    other.pty.emit(resumes_as("another-terminal-has-this-token", other.clock.now()))
    assert (other.view.resumes.kept, other.done) == ((), [])


def test_only_its_own_program_says_how_it_comes_back(world):
    """What a command of the program signs, which has the token too, is dropped. The program that a small script started
    speaks for it, until the script's own word comes."""
    # Catches: a row that goes over to a session which a command of its CLI has opened.
    token, now = world.pty.opened.env["OSC7577_TOKEN"], world.clock.now()
    kept = lambda: [one.pid for one in world.view.resumes.kept]              # who is believed
    world.pty.pid, world.pty.strangers = 70, {81}
    world.pty.emit(resumes_as(token, now, 81))
    assert (kept(), world.done) == ([], [])                                  # and nobody is told
    world.pty.emit(resumes_as(token, now, 77))
    assert kept() == [77]
    world.pty.emit(resumes_as(token, now, 70))
    assert kept() == [70]
    world.pty.emit(resumes_as(token, now + 1, 77))
    assert kept() == [70]                                                    # it needs nobody in its place


def test_its_end_takes_back_what_only_a_running_one_can_say(world):
    """A program that ends while it works or waits says so no longer; what it had finished stays. The pane is told."""
    # Catches: «needs you» on a session that is gone.
    world.show()
    world.pty.emit(says("state=blocked:kind=question"))
    world.pty.end(3)
    assert (world.view.said, world.view.alive, world.view.code, world.view.pid) == (None, False, 3, None)
    assert world.done[-2:] == [("over", 3), ("changed", None)]
    done = World()
    done.pty.emit(says("state=done"))
    done.pty.end(0)
    assert done.view.said.state == "done"                                    # it did finish


def test_a_fault_in_the_reading_ends_the_reading_alone(world, monkeypatch):
    """A reader that fails: the program's bytes go on to the page and the person's to the program; its state is not
    known any more, and the log has the kind of the fault, none of the bytes."""
    # Catches: a terminal that freezes because of one report nobody expected; a state that stands still for ever.
    world.show()
    world.pty.emit(says("state=working"))
    monkeypatch.setattr(held_view.status, "apply", lambda *_: 1 / 0)         # broken
    world.pty.emit(b"a secret")
    world.pty.emit(b"more")
    assert [data for what, data in world.done if what == "page"][-2:] == [b"a secret", b"more"]
    assert world.view.said is None and world.done.count(("changed", None)) == 1  # «open», said once
    assert world.log.events[1:] == [("held.deaf", {"session": "0a", "error": "ZeroDivisionError"})]  # once
    world.view.feed_pty(b"x")
    assert world.pty.fed[-1] == b"x"                                         # it is still a terminal


def test_a_reading_that_fails_at_once_is_told(world, monkeypatch):
    """Before the program has said a word: its row must hear that no word will come."""
    # Catches: the last word of an earlier run, shown for ever as the one of now.
    monkeypatch.setattr(held_view.status, "apply", lambda *_: 1 / 0)         # broken from the start
    world.pty.emit(says("state=done"))
    assert world.view.deaf and world.done.count(("changed", None)) == 1
    world.show()                                                             # and a page still gets a screen of it
    world.advance(BOUND_S)
    assert world.pty.sizes == [(119, 40), (120, 40)]


# A page comes and goes

def test_a_page_that_comes_gets_the_modes_first_then_a_repaint(world):
    """The other screen, the mouse and the paste, before anything the program draws; no frame that was begun. At the
    same size the program is told one column less, and once it has drawn a whole screen the size it has."""
    # Catches: a dead mouse and a pasted text sent line by line, a page frozen by an old `?2026h`, an empty page: a
    # program that is told the size it has draws nothing.
    world.pty.emit(b"\x1b[?1049h\x1b[?2004h\x1b[?1003h\x1b[?1006h\x1b[?2026hdrawn")  # as three real ones do
    world.show()
    page = b"".join(data for what, data in world.done if what == "page")
    assert page.startswith(b"\x1b[?1049h") and b"2026" not in page           # the screen first
    assert all(switch in page for switch in (b"\x1b[?2004h", b"\x1b[?1003h", b"\x1b[?1006h"))
    assert world.pty.sizes == [(119, 40)]                                    # one column off
    world.advance(BOUND_S / 2)
    world.pty.emit(b"\x1b[2;3H|")                                            # a sign that turns
    assert world.pty.sizes == [(119, 40)]                                    # not both at once
    world.pty.emit(b"\x1b[H\x1b[2J")
    assert world.pty.sizes == [(119, 40), (120, 40)]                         # and back


@pytest.mark.parametrize("size, told", [((100, 30), [(100, 30)]), ((0, 0), [(119, 40), (120, 40)]),
                                        ((120, 0), [(119, 40), (120, 40)]), ((5000, 40), [(119, 40), (120, 40)])])
def test_the_size_a_page_comes_with(world, size, told):
    """Another size: told, and enough. A box that is not laid out yet has none: the last one stays, drawn anew."""
    # Catches: a program drawn for no columns at all because its window was hidden.
    world.pty.emit(b"drawn")
    world.show(*size)
    world.advance(BOUND_S)
    assert world.pty.sizes == told and world.view.size == told[-1]


def test_a_size_told_during_the_repaint_is_the_one_that_stays(world):
    """The person drags the window while the view comes: the last size is theirs. A hidden window has none: it stays."""
    # Catches: a program that draws for the old size after the page has another, or for a window of nought.
    world.show()
    world.view.resize(90, 20)
    world.advance(1)
    assert world.pty.sizes[-1] == (90, 20) == world.view.size
    told = len(world.pty.sizes)
    world.view.resize(0, 0)                                                  # and then hides it
    assert len(world.pty.sizes) == told and world.view.size == (90, 20)


def test_one_column_wide(world):
    """The narrowest terminal is told one column more: less is no terminal."""
    # Catches: a size of nought, which the kernel takes and programs do not.
    narrow = World(size=(1, 40))
    narrow.pty.emit(b"drawn")
    narrow.show(1, 40)
    narrow.advance(BOUND_S)
    assert narrow.pty.sizes == [(2, 40), (1, 40)]


def test_what_goes_on_when_the_page_goes(world):
    """The pane lets go: nothing is closed or signalled, the program is read and its state kept, the size stays, and no
    byte goes to the page that left."""
    # Catches: a session ended by looking at another one.
    world.show(100, 30)
    assert world.view.shown and asyncio.run(world.view.close()) is None      # it runs on
    world.done.clear()
    world.pty.emit(b"drawing" + says("state=done"))
    assert world.done == [("changed", "done")] and not world.view.shown
    assert not (world.pty.closed or world.pty.signalled) and world.view.size == (100, 30)


def test_it_ends_by_a_hang_up_and_no_signal(world):
    """The one end the app gives it: its program hears that the terminal is gone, and is not signalled."""
    # Catches: a program's children, and the server it started, ended with its window.
    assert asyncio.run(world.view.hang_up()) == world.pty.close_code
    assert world.pty.hung_up and not world.pty.signalled and not world.view.alive


# Typed, and not sent

def test_text_that_waits_is_known(world):
    """From the first letter to Enter; the program's own state does not change it."""
    # Catches: a view closed with a person's words in its line.
    assert not world.view.unsent
    world.view.feed_pty(b"hel")
    assert world.view.unsent and world.pty.fed == [b"hel"]                   # unchanged on its way
    world.view.feed_pty(b"\x1b[D")                                           # an arrow
    assert world.view.unsent                                                 # still there
    world.pty.emit(says("state=idle"))
    world.view.feed_pty(b"lo\r")
    assert not world.view.unsent


def test_an_answer_to_its_question_is_no_text(world):
    """While it waits for a person their keys choose in its question: they neither begin a text nor send the one that
    was typed before."""
    # Catches: a prompt half written when the question came, taken for sent because the question was answered.
    world.view.feed_pty(b"half a prompt")
    world.pty.emit(says("state=blocked:kind=permission"))
    world.view.feed_pty(b"\r")                                               # yes
    assert world.view.unsent                                                 # the prompt still waits
    other = World()
    other.pty.emit(says("state=blocked:kind=permission"))
    other.view.feed_pty(b"y")
    assert not other.view.unsent


def test_whether_a_person_has_sent_something_in_it(world):
    """A line of theirs, or the first message that its start handed over: for good, whatever the program says."""
    # Catches: a silent program's work that nobody is asked about, for the app has forgotten that it was given any.
    world.view.feed_pty(b"\r")                                               # a line of its menu
    assert not world.view.sent
    world.view.feed_pty(b"hello\r")
    assert world.view.sent and not world.view.unsent
    other = World()
    assert not other.view.sent
    other.view.prompted = True                                               # its source says so
    assert other.view.sent


def test_keys_for_a_program_that_has_ended(world):
    """Refused, as by any pty: the caller is told that nothing was written, and nothing is said to wait."""
    # Catches: «typed» told of a key nobody got.
    world.pty.end(0)
    with pytest.raises(PtyClosed):
        world.view.feed_pty(b"x")
    assert not world.view.unsent


def test_when_something_last_happened_to_it(world):
    """A page that comes, a key, a page that goes, another state: each is a use. A drawing is none."""
    # Catches: a session closed as unused the moment the person looks away from it, or never, for a clock ticks in it.
    def after_a_minute(act):                                                 # done a minute later
        world.advance(60)
        act()
        return world.view.used == world.clock.monotonic()
    assert after_a_minute(world.show) and after_a_minute(lambda: world.view.feed_pty(b"x"))
    assert after_a_minute(lambda: world.pty.emit(says("state=idle")))
    assert not after_a_minute(lambda: world.pty.emit(b"\x1b[Htick"))
    assert after_a_minute(lambda: asyncio.run(world.view.close()))


def test_an_enter_is_over_once_its_turn_begins(world):
    """At rest, in the middle of a turn, and where a whole turn comes in one read."""
    # Catches: an order typed behind words that the file menu's Enter left there; one that waits for ever after a turn
    # that nobody saw begin.
    world.pty.emit(says("state=idle"))
    world.view.feed_pty(b"fix @mod\r")
    world.pty.emit(b"the menu is gone")
    assert world.view.stirred and not world.view.unsent
    world.pty.emit(says("state=working"))
    assert not world.view.stirred
    world.view.feed_pty(b"see @mod\r")                                       # over work that goes on
    world.pty.emit(says("state=working") + b"more")
    world.pty.emit(says("state=idle"))
    assert world.view.stirred
    world.pty.emit(says("state=working") + says("state=idle"))
    assert not world.view.stirred


def test_each_time_it_begins_to_work_is_counted(world):
    # Catches: a line that a person entered over one turn, taken for one of the next.
    for said in ("idle", "working", "working", "blocked:kind=permission", "working", "idle", "working"):
        world.pty.emit(says(f"state={said}" if ":" not in said else "state=blocked:kind=permission"))
    assert world.view.works == 2

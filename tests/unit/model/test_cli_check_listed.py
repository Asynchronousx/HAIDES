"""What the check of a coding CLI says of one that lists its sessions itself (`model/cli_check/listed`): the yes, each
kind of no, and what would change it. The facts are made up here; `tests/usecases/test_check_listed.py` takes them from
a program that runs.
"""
from dataclasses import replace                                              # one fact changed

import pytest                                                                # the tables

from ade.model.cli_check import listed as tells                              # under test
from ade.model.cli_check.findings import SAYS, STARTS, Opened, Printed       # the facts of every CLI
from ade.model.cli_check.heard import Heard, Said                            # what a list said so far
from ade.model.cli_check.listed import WHAT, Act, Begun, Look, New, Read, heard  # and of one that has a list
from ade.model.cli_description import parse                                  # a file
from ade.model.held.entry import KINDS                                       # what a row waits for
from ade.model.path_form import WINDOWS                                      # another system's paths
from ade.model.row import Row                                                # a session
from ade.model.session import WAITING_UNSAID                                 # it waits, and nobody says for what
from tests.unit.model.test_cli_check_examples import OTHERS, whole           # all the examples, as one file
from tests.unit.model.test_cli_check_findings import no, yes                 # how a finding is looked at

FULL = parse(whole(without=OTHERS), "madeup")                                # a file with every line
ONE = Row(key="a1", kind="background", cwd="/work", started_at=0, id="a1", session_id="a1", name="Mend it", pid=7,
          state="idle", status="idle", waiting_for=None, raw={})             # a session that rests, and runs
SAID = Heard(said=(Said("idle"), Said("working"), Said("done")), title="Mend it", letters=1)
DONE = Opened(("madeup", "start"), Heard(letters=2, screen="a1\n"), 0.1, 0.3, True, 0)  # a start that went well
SHOWN = Opened(("madeup", "attach", "a1"), Heard(letters=40, screen="Mend it"), 0.1, 1.2)
GONE = replace(SHOWN, ended=True, code=1, lived=0.1, heard=Heard(letters=9, screen="there is no session a1\n"))
STOP, DELETE = (Printed(("madeup", verb, "a1"), 0) for verb in ("stop", "delete"))
BEGUN = Begun(DONE, New(Read(), Read((ONE,)), "/work"))


def test_the_lines_are_twelve_and_the_first_two_are_its_own():
    """Every one a CLI of the other kind has too goes by the same words, so that one page tells of both."""
    # Catches: two names for one thing a person gets; a line that the check never tells.
    assert len(WHAT) == len(set(WHAT)) == 12 and set(tells.NEEDED) < set(WHAT)
    assert SAYS in WHAT and STARTS not in WHAT                               # none is started in the terminal shown


def test_a_list_is_read_whole_or_a_reason_is_given():
    """The CLI's own words where it failed; the entry that is none, beside how many there are."""
    # Catches: «cannot be read», of a list with twenty entries and one wrong word in it.
    yes(tells.lists(FULL, Read((ONE,), took=0.14)), "`madeup sessions` listed 1 in 0.1 s.", "([sessions] list)")
    yes(tells.lists(FULL, Read()), "listed none in 0.0 s.")
    yes(tells.lists(FULL, Read(took=3.2)), "listed none in 3.2 s, and it is asked for every 2 seconds")
    no(tells.lists(FULL, Read(why="`madeup sessions` failed with exit code 3: nobody is signed in")),
       "exit code 3: nobody is signed in. To change it: print all of them as one JSON answer")
    no(tells.lists(FULL, Read((ONE,), ("its `state` is «paused», and `states` does not say what that means", "x"))),
       "was read, and 2 of its 3 entries cannot be read: its `state` is «paused»", "HAIDES starts no session")


def test_a_start_ends_and_the_list_has_the_session():
    """The one that is new in that folder is the one that was started, as in the app."""
    # Catches: a yes for a line that opened a session somewhere, which the app then never finds.
    def begins(prompted: bool = False, before: Read = Read(), described=FULL, begun: "Begun | None" = BEGUN):
        """What is said of a start that went so."""
        return tells.begins(described, before, begun, prompted)
    yes(begins(), "([sessions] start): `madeup start` ended after 0.3 s, and its list had it as a1")
    yes(begins(True), "([sessions] prompt)")
    other = replace(ONE, key="b2", cwd="/elsewhere")
    yes(begins(begun=replace(BEGUN, new=New(Read(), Read((other, ONE)), "/work"))), "had it as a1")  # and another began
    there = New(Read(), Read((replace(ONE, cwd="C:/Work"),)), "c:/work", WINDOWS)  # one folder, where case is none
    yes(begins(begun=replace(BEGUN, new=there)), "had it as a1")
    no(begins(begun=replace(BEGUN, opened=replace(DONE, code=2, heard=Heard(screen="no room\n")))),
       "ended after 0.3 s with the code 2, its last words: «no room»", "run the same line in a terminal")
    no(begins(begun=replace(BEGUN, opened=Opened(("madeup", "start"), why="[Errno 13] Permission denied"))),
       "Permission denied")
    no(begins(begun=replace(BEGUN, opened=replace(DONE, ended=False, code=None, lived=30.0,
                                                  heard=Heard(screen="Do you trust this folder?\n")))),
       "was still open after 30 s, its last words: «Do you trust this folder?»", "the session goes on by itself")
    for after, words in ((Read(), "its list had no new session in /work"),
                         (Read((other,)), "the new one in /elsewhere, and it was started in /work"),
                         (Read((ONE, replace(ONE, key="b2"))), "had 2 new sessions in /work"),
                         (Read(why="`madeup sessions` printed no JSON"), "and then `madeup sessions` printed no JSON")):
        no(begins(begun=replace(BEGUN, new=New(Read(), after, "/work"))), "ended with the code 0", words)


def test_a_start_that_was_not_tried_says_why():
    """A list that cannot be read keeps the app from starting any; so does a file without the line."""
    # Catches: a person's own sessions counted as new ones, since the list before the start was not known.
    untried = tells.begins(FULL, Read(bad=("it is no object",)), None, False)
    assert not untried.works and "not tried, since its list cannot be read" in untried.line
    least = replace(FULL, sessions=replace(FULL.sessions, start=None))
    no(tells.begins(least, Read(), None, False), "no line is named that starts one without a prompt",
       'give a --prompt, or name one: [sessions] start = ["start"]')
    no(tells.begins(replace(least, sessions=replace(least.sessions, prompt=None)), Read(), None, False),
       "no line is named that starts one. To change it: name one: [sessions]")


def test_what_the_list_says_of_a_session_is_kept_word_by_word():
    """Each state when it is another, for what it waits, its name; no entry is no word, and a reason if there is one."""
    # Catches: a state said twice for as long as it stands; a session called gone because another entry was wrong.
    told = heard(Heard(), "a1", Read((ONE,)))
    assert told == Heard(said=(Said("idle"),), title="Mend it", letters=1)
    assert heard(told, "a1", Read((ONE,))) == told                           # the same again
    waits = replace(ONE, state="blocked", waiting_for=KINDS["question"], name=None)
    told = heard(told, "a1", Read((waits,), ("another's",)))
    assert told.said == (Said("idle"), Said("blocked", "question")) and told.title == "Mend it" and told.lost == ()
    assert heard(told, "a1", Read((replace(waits, waiting_for=WAITING_UNSAID),))).said[-1] == Said("blocked")
    assert heard(told, "a1", Read()).lost == () and heard(told, "a1", Read()).said == told.said
    assert heard(told, "a1", Read(bad=("no word",))).lost == ("1 of its 1 entries cannot be read: no word",)


def test_the_list_says_what_a_session_is_doing():
    """The states in their order; one that only rests while it works at a prompt is a no, and one that is left out."""
    # Catches: a yes for the worst list there is, the one that says «at rest» of every session.
    yes(tells.says(SAID, False, True), "its list said idle, working, done; «Mend it» is what it calls the session.")
    rests = replace(SAID, said=(Said("idle"),), title="")
    yes(tells.says(rests, False, False), "its list said idle; the states of a turn are seen with --prompt.")
    for ends in ("done", "blocked", "error"):                                # the turn was over before it was asked
        yes(tells.says(replace(SAID, said=(Said(ends),)), False, True), f"said {ends}")
    for word in ("idle", "stopped"):
        no(tells.says(replace(SAID, said=(Said(word),)), False, True), f"said {word}, and never that it was at work")
    no(tells.says(rests, True, False), "said idle, and then had the session no more", "one that does not run too")
    no(tells.says(replace(SAID, lost=("1 of its 1 entries cannot be read: its `state` is «odd»",)), False, True),
       "said idle, working, done, and then 1 of its 1 entries cannot be read", "correct that entry")


def test_the_list_says_when_a_session_waits_for_a_person():
    """What for, where it says so."""
    # Catches: a no for a CLI that does call the person, or a yes for one that nothing was asked of.
    asks = replace(SAID, said=(Said("working"), Said("blocked", "permission")))
    yes(tells.waits(asks, True), "([sessions] reason): its list said that it waits for a permission.")
    yes(tells.waits(replace(asks, said=(Said("blocked"),)), True), "and not what for: a word that means permission")
    no(tells.waits(SAID, True), "nothing made it wait in this turn, or its list did not say so")
    no(tells.waits(SAID, False), "no turn was tried", "give a --prompt")


def test_a_session_is_opened_whatever_was_done_to_it():
    """The first time, after its window had been closed, after it had been stopped: the first that fails is told."""
    # Catches: a session that opens once and never again, called a yes because of the first time.
    looks = tuple(Look(SHOWN, after, True) for after in ("", "after its window had been closed", "after a stop"))
    yes(tells.again(looks), "`madeup attach a1` opened it, and again after its window had been closed and after a "
                            "stop, with the prompt on its screen.")
    yes(tells.again((replace(looks[0], shown=None),)), "`madeup attach a1` opened it.")
    yes(tells.again((looks[0], replace(looks[1], shown=False))), "the prompt is not on its screen: look whether")
    no(tells.again((looks[0], Look(GONE, "after a stop", False))),
       "([sessions] attach): after a stop, `madeup attach a1` ended after 0.1 s with the code 1, its last words: "
       "«there is no session a1»", "one that was stopped too")
    no(tells.again((Look(replace(SHOWN, drew_after=None, lived=10.0)),)),
       ": `madeup attach a1` runs, and there was nothing to read in 10 s")


@pytest.mark.parametrize("before, after, words", [
    (ONE, Read(), "its list had it no more"),                                # the session was the window
    (ONE, Read(why="`madeup sessions` printed no JSON"), "closed `madeup sessions` printed no JSON"),
    (ONE, Read((replace(ONE, pid=None),)), "it did not run any more"),
    (replace(ONE, pid=None), Read((replace(ONE, pid=None, state="stopped"),)), "it did not run any more"),
    (replace(ONE, state="blocked"), Read((replace(ONE, state="done"),)), "it waited for a person when its window was "
                                                                         "closed, and its list said done after that"),
])
def test_a_session_that_is_carried_by_its_window_is_a_no(before, after, words):
    """The app closes the window whenever a person looks at another session."""
    # Catches: a night's work that ends with a click on another row, and a check that has called it a yes.
    no(tells.goes_on(before, Look(SHOWN), after), words)


def test_a_session_goes_on_without_its_window():
    """It runs, or did not run before either; without a window nothing can be said of it."""
    # Catches: a no for a session that had ended its turn meanwhile, or that did not run in the first place.
    works, ends = replace(ONE, state="working"), Read((replace(ONE, state="done"),))
    yes(tells.goes_on(works, Look(SHOWN), ends), "and said done.")
    rests = replace(ONE, pid=None, state="stopped")
    yes(tells.goes_on(rests, Look(SHOWN), Read((rests,))), "still after its window had been closed, and said stopped")
    assert "not tried, since its window did not open" in tells.goes_on(ONE, Look(GONE), Read((ONE,))).line


def test_its_last_output_is_read():
    """What it printed last is quoted; nothing at all is a no only where something had been said."""
    # Catches: a line that ends well and prints nothing, called a yes; a new session's silence, called a fault.
    line = ("madeup", "output", "a1")
    yes(tells.reads(Printed(line, 0, "Mend it\nall mended\n\n"), True),
        "`madeup output a1` printed it, and last «all mended».")
    yes(tells.reads(Printed(line, 0, " \n"), False), "printed nothing, as nothing has been said in it yet")
    no(tells.reads(Printed(line, 0, " \n"), True), "printed nothing. To change it: print what the session showed last")
    no(tells.reads(Printed(line, 1, "there is no session a1"), True), "ended with the code 1: «there is no session a1»")
    no(tells.reads(None, True), "no line is named that prints it", '[sessions] output = ["output", "{id}"]')


def test_a_stop_is_seen_in_the_list():
    """The session is there afterwards, and names no process."""
    # Catches: a line that ends with 0 and stops nothing; a stop after which a person never finds the session again.
    rests = replace(ONE, pid=None, state="stopped")
    yes(tells.stops(True, ONE, Act(STOP, Read((rests,)))), "`madeup stop a1` ended its work, and its list said stopped")
    no(tells.stops(True, ONE, Act(STOP, Read((ONE,)))),
       "ended with the code 0, and its list names the process 7 for it still")
    no(tells.stops(True, ONE, Act(STOP, Read())), "and then its list had it no more", "keep it in the list")
    no(tells.stops(True, ONE, Act(STOP, Read(bad=("no word",)))), "and then 1 of its 1 entries cannot be read: no word")
    no(tells.stops(True, ONE, Act(replace(STOP, code=1, text="busy"), Read((ONE,)))), "ended with the code 1: «busy»")
    no(tells.stops(True, replace(ONE, pid=None), None), "HAIDES stops only what runs", '[sessions] process = "pid"')
    no(tells.stops(False, ONE, None), "no line is named that ends its work", '[sessions] stop = ["stop", "{id}"]')


def test_a_delete_is_seen_in_the_list():
    """The session is there no more."""
    # Catches: a line that ends with 0 and deletes nothing: the row a person deleted is back two seconds later.
    yes(tells.deletes(ONE, Act(DELETE, Read((replace(ONE, key="b2"),)))), "`madeup delete a1` took it out of the list.")
    no(tells.deletes(ONE, Act(DELETE, Read((ONE,)))), "ended with the code 0, and then its list had it still")
    no(tells.deletes(ONE, Act(DELETE, Read(why="`madeup sessions` printed no JSON"))), "and then `madeup sessions`")
    no(tells.deletes(ONE, Act(replace(DELETE, code=1, text="it runs"), Read((ONE,)))), "with the code 1: «it runs»")
    no(tells.deletes(ONE, None), "no line is named that takes it out of the list", '[sessions] delete = ["delete", ')


def test_a_program_that_is_not_there_says_so_once():
    """The first line says it, the others were not tried."""
    # Catches: a check that stops after one line, or that repeats one reason twelve times.
    found = tells.none_of(FULL)
    assert tuple(one.what for one in found) == WHAT and not any(one.works for one in found)
    assert "there is no program `madeup` on the PATH here" in found[0].line and "install it" in found[0].line
    assert all("not tried, since it does not run" in one.line for one in found[1:])

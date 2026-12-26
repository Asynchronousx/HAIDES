"""What the check of a coding CLI says of what was seen (`model/cli_check/findings`): the yes, each kind of no, and what
would change it. The facts are made up here; `tests/usecases/test_check_cli.py` takes them from a program that runs.
"""
from dataclasses import replace                                              # one fact changed

import pytest                                                                # the tables

from ade.model.cli_check import findings as tells                            # under test
from ade.model.cli_check.examples import EXAMPLES                            # every key of a file
from ade.model.cli_check.findings import WHAT, Back, Finding, Kept, Opened, Printed  # the facts
from ade.model.cli_check.heard import Heard, Said                            # what a program said
from ade.model.cli_description import IdFile, parse                          # a file
from ade.model.terminal.program_resume import Resume                         # a way back
from tests.unit.model.test_cli_check_examples import whole                   # all the examples, as one file

LISTS = parse(whole(), "madeup")                                             # every ability there is, an id by its list
REPORTS = parse(whole().replace(EXAMPLES["id.from"], 'from = "report"').replace(EXAMPLES["id.list"], ""), "madeup")
KEEPS = replace(REPORTS, ids=replace(REPORTS.ids, file=IdFile("sessions.jsonl", "id", "title")))
BARE = parse('name = "bare"\nlabel = "Bare"\nprogram = "bare"\nversions = []\n[lines]\nstart = []\n', "bare")
TURN = Heard(asked=True, said=(Said("idle"), Said("working"), Said("done")), title="Mend it", letters=200,
             screen="Mend it\nready\n")
RUNS = Opened(("madeup", "--tells"), TURN, 0.25, 3.0)                        # a session as it should go
ENDED = replace(RUNS, ended=True, code=2, lived=0.1, heard=Heard(letters=9, screen="Usage\nno such option --tells\n"))
AGAIN = Back("ab12", "ab12", replace(RUNS, line=("madeup", "--session", "ab12")), "done")  # and opened again


def no(finding: Finding, *words: str) -> None:
    """It is a no, with each of these in its line, and it says what would change it."""
    assert not finding.works and finding.change, finding.line
    for word in words:
        assert word in finding.line, finding.line


def yes(finding: Finding, *words: str) -> None:
    """It is a yes, with each of these in its line and nothing to change."""
    assert finding.works and not finding.change, finding.line
    for word in words:
        assert word in finding.line, finding.line


def test_a_line_reads_as_a_sentence():
    """The answer first, what a person gets, by which protocol, what was seen, and what would change it."""
    # Catches: a table for machines, where a maker looks for a reason.
    assert Finding("its models", False, "none", "print one", "[models]").line == \
        "no   its models ([models]): none. To change it: print one."
    assert Finding("its models", True, "two").line == "yes  its models: two."


def test_it_starts():
    """A program that runs and shows something; one that never ran, ended, or shows nothing says which."""
    # Catches: a program that ended at once, taken for one that runs; its own words for the reason kept back.
    yes(tells.starts(RUNS), "`madeup --tells`, with something to read after 0.2 s")
    no(tells.starts(ENDED), "ended after 0.1 s with the code 2, its last words: «no such option --tells»")
    no(tells.starts(replace(ENDED, heard=Heard())), "with the code 2, without a word")
    no(tells.starts(replace(RUNS, drew_after=None, lived=10.0)), "nothing to read in 10 s")
    no(tells.starts(Opened(("madeup",), why="[Errno 8] Exec format error")), "Exec format error")


def test_it_says_what_it_is_doing():
    """Its states in their order; without one, what it did instead."""
    # Catches: a yes for a CLI that says it rests and nothing else while it works at a prompt.
    yes(tells.says(RUNS, True), "OSC 7501", "was answered at once, and said idle, working, done", "«Mend it»")
    yes(tells.says(replace(RUNS, heard=Heard(said=(Said("idle"),))), False), "it said idle", "seen with --prompt")
    no(tells.says(replace(RUNS, heard=Heard(said=(Said("idle"), Said("done")))), True), "never that it was at work")
    no(tells.says(replace(RUNS, heard=Heard(), lived=10.0), False), "it said nothing in 10 s", "state=idle")
    no(tells.says(replace(RUNS, heard=Heard(progress=True)), False), "only a progress bar")
    no(tells.says(replace(RUNS, heard=Heard(lost=("state=busy",))), False), "«state=busy» counts for nothing")
    long = replace(RUNS, heard=replace(TURN, said=TURN.said[:2]), lived=180.0)
    yes(tells.says(long, True), "still at work after 180 s")                 # a long turn is no fault
    early = replace(RUNS, heard=Heard(said=(Said("blocked", "auth"),)))      # it waits before it can work
    yes(tells.says(early, True), "it said blocked")
    assert "not tried" in tells.says(ENDED, True).seen                       # it had no time to say anything


def test_it_says_when_it_waits():
    """What it waits for; without a turn nothing is claimed of it."""
    # Catches: «no» to a CLI that was never made to ask anything, with no word of that.
    asks = lambda kind: replace(RUNS, heard=replace(TURN, said=(Said("working"), Said("blocked", kind))))
    yes(tells.waits(asks("permission"), True), "waits for a permission")
    yes(tells.waits(asks("question"), True), "waits for an answer")
    yes(tells.waits(asks(None), True), "not what for", "kind=permission")
    no(tells.waits(RUNS, False), "no turn was tried", "give a --prompt")
    no(tells.waits(RUNS, True), "did not say so", "state=blocked")
    assert "not tried" in tells.waits(ENDED, True).seen


def test_it_is_drawn_again():
    """A part of its letters is enough, for a turn draws many screens; a program that ended was not asked."""
    # Catches: an empty pane for every page that comes back; a no after a long turn because one screen is less than ten.
    yes(tells.drawn(RUNS, 50), "SIGWINCH")
    no(tells.drawn(RUNS, 49), "it drew 49 letters, and before 200")
    no(tells.drawn(RUNS, 0), "it drew no letters")
    yes(tells.drawn(replace(RUNS, heard=replace(TURN, letters=90_000)), 100))
    assert "not tried" in tells.drawn(ENDED, 0).seen


def test_it_is_opened_again():
    """By the line of its file, on the same session; another one, or a program that ends, is said as it is."""
    # Catches: a yes for a line that opens a new, empty session each time.
    yes(tells.again(REPORTS, RUNS, AGAIN, False), "OSC 7577", "`madeup --session ab12` opened it again", "said idle")
    yes(tells.again(REPORTS, RUNS, replace(AGAIN, shown=True), True), "with the prompt on its screen")
    yes(tells.again(REPORTS, RUNS, replace(AGAIN, shown=False), True), "the prompt is not on its screen")
    no(tells.again(REPORTS, RUNS, replace(AGAIN, now="cd34"), False), "was to open ab12, and it opened cd34")
    no(tells.again(REPORTS, RUNS, replace(AGAIN, now=None), False), "it opened another one")
    no(tells.again(REPORTS, RUNS, replace(AGAIN, opened=ENDED), False), "no such option", "seen with --prompt")
    assert "--prompt" not in tells.again(REPORTS, RUNS, replace(AGAIN, opened=ENDED), True).change
    assert "not tried" in tells.again(REPORTS, ENDED, None, False).seen


def test_it_is_found_in_the_file_it_keeps():
    """That is said where the program told nothing; what it told counts, and is named, where it did."""
    # Catches: a CLI that is told to send what it never needs to send; a yes that names the wrong part of it.
    told = replace(RUNS, heard=replace(TURN, ways=(Resume(41, ("madeup", "--session", "ab12")),)))
    yes(tells.again(KEEPS, RUNS, AGAIN, True), "the file it keeps", "`madeup --session ab12` opened it again")
    assert "OSC 7577" in tells.again(KEEPS, told, AGAIN, True).line
    no(tells.again(KEEPS, RUNS, None, True),
       "not one session alone has its name in sessions.jsonl, below the account's", "write `madeup --session '{id}'`")


def test_why_a_session_has_no_way_back():
    """Each way a session is known again fails in its own way."""
    # Catches: «it cannot be opened again», where one wrong argument in the file is all that is wrong.
    way = Resume(41, ("madeup", "-s", "ab12"))
    told = replace(RUNS, heard=replace(TURN, ways=(way,)))
    no(tells.again(REPORTS, RUNS, None, False), "it told no way back", "write `madeup --session '{id}'`", "--prompt")
    no(tells.again(REPORTS, told, None, True), "it told `madeup -s ab12`, and its file has `madeup --session '{id}'`")
    wrong = replace(RUNS, heard=replace(TURN, refused=("its checksum is wrong",)))
    no(tells.again(REPORTS, wrong, None, True), "does not count: its checksum is wrong")
    no(tells.again(replace(REPORTS, resume=None), RUNS, None, True), "no line is named", EXAMPLES["lines.resume"])
    no(tells.again(LISTS, RUNS, None, True), "the list it prints", "`madeup list`", "«Mend it»")
    untitled = replace(RUNS, heard=replace(TURN, title=""))
    no(tells.again(LISTS, untitled, None, True), "it told no title", "title=")
    no(tells.again(BARE, RUNS, None, True), "nothing says what", "[id]")
    no(tells.again(BARE, told, None, True), "it told `madeup -s ab12` (OSC 7577), and no file says so")


def test_it_goes_on():
    """Its server started or not, ended with the window or not, the session in it or not."""
    # Catches: a yes for a CLI whose server is there and whose session is not, or waits for somebody who is not told.
    yes(tells.goes_on(LISTS, RUNS, Kept(True, "", True), AGAIN), "its server ran already")
    yes(tells.goes_on(LISTS, RUNS, Kept(False, "", True), AGAIN), "its server was started")
    no(tells.goes_on(BARE, RUNS, None, AGAIN), "no server is named", 'running = "is running"')
    no(tells.goes_on(LISTS, RUNS, Kept(why="no room"), AGAIN), "does not run: no room", "print «is running»")
    no(tells.goes_on(LISTS, RUNS, Kept(True), AGAIN), "ended with the window", "setsid")
    no(tells.goes_on(LISTS, RUNS, Kept(True, "", True), None), "not found again", "can be opened again")
    asked = replace(AGAIN, before="blocked")
    no(tells.goes_on(LISTS, RUNS, Kept(True, "", True), asked), "waited for a person", "state=blocked")
    still = replace(asked, opened=replace(RUNS, heard=Heard(said=(Said("blocked", "permission"),))))
    yes(tells.goes_on(LISTS, RUNS, Kept(True, "", True), still))
    assert "not tried" in tells.goes_on(LISTS, ENDED, Kept(True), None).seen


def test_its_other_lines():
    """The view of its sessions, its models, who is signed in: named or not, and how each ended."""
    # Catches: who is signed in told by name; a failed line that is told as «none».
    yes(tells.view(LISTS, replace(RUNS, line=("madeup", "overview"))), "`madeup overview` opened it")
    no(tells.view(LISTS, ENDED), "no such option"), no(tells.view(BARE, None), EXAMPLES["lines.overview"])
    no(tells.view(LISTS, replace(RUNS, drew_after=None)), "nothing to read")
    printed = Printed(("madeup", "models", "--json"), 0, "a@b.c")
    found = LISTS.models.read('{"models": [' + ", ".join(
        f'{{"slug": "m{n}", "hidden": false, "efforts": ["low"]}}' for n in range(5)) + "]}")
    yes(tells.models(LISTS, printed, found), "gave 5: m0, m1, m2 and others, some with efforts")
    no(tells.models(LISTS, printed, ()), "printed none that can be read", "a JSON answer")
    given = Printed(("madeup", "open", "1"), 0, "")                          # a session given its model first
    yes(tells.models(LISTS, printed, found, given, found[0]), "given to a session before it was opened", "m0 is set")
    no(tells.models(LISTS, printed, found, replace(given, code=1, text="no")), "ended with the code 1: «no»")
    yes(tells.models(replace(LISTS, models=replace(LISTS.models, listed=())), None, ()), "a person names")
    for form, words in (("table", "a head with the names of the columns"), ("lines", "one model on each line")):
        no(tells.models(replace(LISTS, models=replace(LISTS.models, form=form)), printed, ()), words)
    no(tells.models(LISTS, replace(printed, code=3), ()), "ended with the code 3: «a@b.c»")
    no(tells.models(LISTS, replace(printed, code=None, text=""), ()), "did not end in time")
    no(tells.models(BARE, None, ()), 'read = "lines"')
    yes(tells.signed(LISTS, printed), "says that somebody is")
    assert "a@b.c" not in tells.signed(LISTS, printed).line                  # never who
    yes(tells.signed(LISTS, replace(printed, code=1)), "nobody is", "`madeup login` signs in")
    no(tells.signed(LISTS, replace(printed, code=7)), "ended with the code 7"), no(tells.signed(BARE, None), "status")


def test_a_program_that_is_not_there_is_told_once():
    """Every line is there still, in its order: the first with the reason."""
    # Catches: nine times the same reason, or a check with lines missing.
    found = tells.absent(BARE)
    assert tuple(one.what for one in found) == WHAT and not any(one.works for one in found)
    no(found[0], "there is no program `bare` on the PATH here")
    assert all("not tried" in one.seen for one in found[1:])


@pytest.mark.parametrize("hostile", ["\x1b]52;c;aGk=\x07", "\x1b[2J", "\u202e"])
def test_what_a_program_says_is_never_passed_on_as_it_came(hostile):
    """Its words, its line and its own printed text go through a terminal of the person's."""
    # Hostile: a program whose last words, session id or list switch something in the terminal the check is typed in.
    # What must hold: no character of that kind in any line of the check.
    bad = f"x{hostile}y"
    lines = (tells.starts(replace(ENDED, line=("madeup", bad), heard=Heard(screen=bad))),
             tells.models(LISTS, Printed(("madeup", bad), 1, bad), ()), tells.signed(LISTS, Printed((bad,), 9, bad)),
             tells.goes_on(LISTS, RUNS, Kept(why=bad), None), tells.absent(replace(BARE, program=bad))[0])
    for one in lines:
        assert one.line.isprintable(), ascii(one.line)

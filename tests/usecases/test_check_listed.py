"""The check of a coding CLI that lists its sessions itself, over one that runs (`usecases/check_listed`): the made-up
CLI with that description says yes on every line; with one ability switched off, no on that line. No session but the
check's own is touched, and none of it is left.
"""
import asyncio                                                               # a check that is ended in the middle
import re                                                                    # seconds, however many
import subprocess                                                            # what a person runs beside it

import pytest                                                                # one case for each ability

from ade.model.cli_check import rest                                         # its waits
from ade.model.cli_check.findings import AGAIN, GOES_ON, MODELS, SAYS, SIGNED, VIEW, WAITS, Finding  # shared lines
from ade.model.cli_check.listed import BEGINS, DELETES, LISTS, OF_ONE, READS, STOPS, WHAT  # and its own
from ade.model.cli_description import Description                            # what a file says
from ade.usecases import check_listed                                        # how long a start may take
from tests.usecases.check_rig import Seen, checked, every, file, quick       # one of them, over the program
from tests.usecases.held_rig import SOON_S, MadeUp, held, until              # the program

ASKS, WORKS = "permission 0.1", "work 0.1"                                   # a turn that waits for a yes, or ends


def lists(*lines: "tuple[str, str]") -> Description:
    """The example's file for such a CLI, with each of these texts in it as another one."""
    return file("madeup-lists", *lines)


def without(line: str) -> Description:
    """The example's file without this line of it."""
    return lists((line + "\n", ""))


CASES = {                                                                    # name → its file, prompt and variables;
    #                                                                          the lines that then say no
    "whole": (lists(), ASKS, {}, set()),
    "no approval": (lists(), WORKS, {}, {WAITS}),
    "no prompt": (lists(), None, {}, {WAITS}),
    "no state": (lists(), ASKS, {"MADEUP_LACKS": "states"}, {SAYS, WAITS}),
    "none that was stopped opens": (lists(), ASKS, {"MADEUP_LACKS": "attach"}, {AGAIN}),
    "it ends with its window": (lists(), ASKS, {"MADEUP_LACKS": "server"}, {GOES_ON, READS, STOPS, DELETES}),
    "no start": (without('start = ["start"]'), None, {}, {BEGINS, *OF_ONE}),
    "no line for a prompt": (without('prompt = ["start", "--", "{prompt}"]'), ASKS, {}, {BEGINS, *OF_ONE}),
    "no output": (without('output = ["output", "{id}"]'), ASKS, {}, {READS}),
    "no stop": (without('stop = ["stop", "{id}"]'), ASKS, {}, {STOPS}),
    "no process": (without('process = "pid"'), ASKS, {}, {STOPS}),
    "no delete": (without('delete = ["delete", "{id}"]'), ASKS, {}, {DELETES}),
    "a stop that stops nothing": (lists(('stop = ["stop"', 'stop = ["output"')), ASKS, {}, {STOPS}),
    "a stop that deletes": (lists(('stop = ["stop"', 'stop = ["delete"')), ASKS, {}, {STOPS, DELETES}),
    "a delete that deletes nothing": (lists(('delete = ["delete"', 'delete = ["output"')), ASKS, {}, {DELETES}),
    "a state that has no meaning": (lists(), "clear", {}, {BEGINS, *OF_ONE}),
    "a start that stays open": (lists(('start = ["start"]', 'start = ["overview"]')), None, {}, {BEGINS, *OF_ONE}),
    "no overview": (without('overview = ["overview"]'), ASKS, {}, {VIEW}),
    "no models": (without('[models]\nlist = ["models"]\nread = "lines"\nmodel = ["--model", "{model}"]'), ASKS, {},
                  {MODELS}),
    "no status": (without('status = ["login", "status"]'), ASKS, {}, {SIGNED}),
    "it fails": (lists(), ASKS, {"MADEUP_FAILS": "3"}, set(WHAT)),
    "it is not there": (lists(('program = "madeup"', 'program = "madeup-2"')), ASKS, {}, set(WHAT)),
}


@pytest.fixture(scope="module")
def seen() -> "dict[str, Seen]":
    """Every case, over."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(rest, "BEGINS_S", 2.0)                                 # one that says nothing of its turn
        patch.setattr(check_listed, "START_S", 5.0)                          # of a start that never ends
        return every(CASES, WHAT)


@pytest.mark.parametrize("name", CASES)
def test_an_ability_that_is_switched_off_is_a_no_on_its_line(seen, name):
    """And on that one alone, beside those that need it. With all of them, every line is a yes."""
    # Catches: a check that says yes to what the app would not do, or blames the wrong part of a CLI.
    said = seen[name].found
    assert {what for what, finding in said.items() if not finding.works} == CASES[name][3], \
        "\n".join(finding.line for finding in said.values())


def test_what_was_seen_is_told(seen):
    """In the words of a person: each line that was run, with its id, and what its list said then."""
    # Catches: a yes or a no that nobody can follow, or try again by hand.
    whole = seen["whole"].found
    id = whole[BEGINS].seen.rpartition(" ")[2]                               # as its list has it
    assert "listed none in" in whole[LISTS].seen and "`madeup start -- 'permission 0.1'` ended" in whole[BEGINS].seen
    assert whole[SAYS].seen.endswith("blocked; «permission 0.1» is what it calls the session")
    assert "waits for a permission" in whole[WAITS].seen and whole[GOES_ON].seen.endswith("and said blocked")
    assert whole[AGAIN].seen == (f"`madeup attach {id}` opened it, and again after its window had been closed and "
                                 "after it had been stopped, with the prompt on its screen")
    assert whole[READS].seen == f"`madeup output {id}` printed it, and last «permission 0.1»"
    assert whole[STOPS].seen == f"`madeup stop {id}` ended its work, and its list said stopped"
    assert whole[DELETES].seen == f"`madeup delete {id}` took it out of the list"
    fails = seen["it fails"].found
    assert "exit code 3: nobody is signed in; run `madeup login`" in fails[LISTS].seen
    assert "code 3, its last words: «nobody is signed in; run `madeup login`»" in fails[VIEW].seen
    assert re.search(r"after \d+ s, its last words: «madeup",                # 5, or more on a busy computer
                     seen["a start that stays open"].found[BEGINS].seen)
    assert "its `doing.now` is «clear»" in seen["a state that has no meaning"].found[BEGINS].seen
    assert seen["a stop that deletes"].found[DELETES].seen == "not tried, since its list has it no more"


def test_nothing_is_typed_and_nothing_of_the_app_is_written(seen):
    """Its windows are only looked at; the app's folders are not even made."""
    # Catches: a check that answers a question of the CLI for a person, or that leaves a session in the app's list.
    for name, one_of_them in seen.items():
        assert not [fact for fact in one_of_them.facts if "typed" in fact or "sent" in fact or "cut" in fact], name
        assert not one_of_them.app, name


def test_what_was_found_is_what_runs(seen):
    """Its list, its start, its stop: each is a line of the program that was found, by its path."""
    # Catches: a check of another program of that name, one the app itself would never start.
    assert seen["whole"].ran == {seen["whole"].program}
    for name, one_of_them in seen.items():
        assert one_of_them.ran <= {one_of_them.program}, name


def test_its_windows_are_closed_and_what_is_left_is_said(seen):
    """The session is deleted by the CLI's own line; where that does nothing, or is not named, the person is told which
    one is theirs to delete. The CLI's own programs go on."""
    # Catches: a list that grows by one session with every check, and nobody who knows where they come from.
    for name, one_of_them in seen.items():
        assert one_of_them.alive == [] and one_of_them.check.running == (), name
        left, stays = one_of_them.check.left, name in ("no delete", "a delete that deletes nothing")
        assert bool(left) == one_of_them.check.keeps == (stays or name == "a state that has no meaning"), (name, left)
        assert not stays or left[0].endswith(one_of_them.found[BEGINS].seen.rpartition(" ")[2]), left
    assert "may still be in its list" in seen["a state that has no meaning"].check.left[0]
    assert seen["whole"].server == "server is running\n"


def started(made: MadeUp, prompt: str) -> str:
    """A session that a person has started beside the check, in its folder: its id."""
    return subprocess.run([made.program, "start", "--", prompt], cwd=made.work, env=made.variables(), text=True,
                          capture_output=True, timeout=SOON_S, check=True).stdout.splitlines()[-1]


def instead(made: MadeUp, *lines: str) -> Description:
    """The example's file for another program: a small script that does these lines first, then what the CLI does."""
    script = made.program.with_name("madeup-2")
    script.write_text("\n".join(("#!/bin/sh", *lines, 'exec madeup "$@"', "")), encoding="utf-8")
    script.chmod(0o755)
    return lists(('program = "madeup"', 'program = "madeup-2"'))


async def over(check) -> "dict[str, Finding]":
    """The whole of one check."""
    found = {finding.what: finding async for finding in check.findings()}
    await check.end()
    return found


def test_the_sessions_of_the_person_are_left_alone(monkeypatch):
    """One that was there before the check, in the same folder, and one that comes while it runs are there afterwards
    as they were, and neither is taken for what the check has left."""
    # Catches: a check that stops, or deletes, the work of a person who only wanted to see what works.
    quick(monkeypatch)

    async def test(made):
        own, found = [started(made, "permission")], {}                       # it waits for its person
        check = checked(made, lists(), ASKS)
        async for finding in check.findings():
            found[finding.what] = finding
            if finding.what == BEGINS:                                       # it is known by now which is the check's
                own.append(started(made, "question"))
        await check.end()
        assert all(finding.works for finding in found.values()), [finding.line for finding in found.values()]
        assert "listed 1 in" in found[LISTS].seen and check.left == ()
        assert [(id, state) for id, state, _ in made.listed()] == [(id, "blocked") for id in own]
        assert not [fact for fact in made.facts() if fact.get("view") in own]  # not even opened
    held(test)


def test_with_an_entry_that_cannot_be_read_nothing_is_started(monkeypatch):
    """As in the app, which cannot tell a new session from the others then."""
    # Catches: a session started that nobody can find again; an entry that is wrong and never told.
    quick(monkeypatch)

    async def test(made):
        started(made, "clear")                                               # a state the file does not name,
        await until(lambda: made.listed()[0][1] == "clear")                  # a moment later: it is idle before
        check = checked(made, lists(), ASKS)
        found = await over(check)
        assert {what for what, one in found.items() if one.works} == {VIEW, MODELS, SIGNED}
        assert "listed 1" not in found[LISTS].seen and "1 of its 1 entries cannot be read" in found[LISTS].seen
        assert len(made.listed()) == 1 and check.left == () and not check.keeps
    held(test)


def test_where_two_are_new_nothing_is_done_to_either(monkeypatch):
    """Somebody has started another one in that folder at the same time: which one is the check's nobody can tell."""
    # Catches: the session of a person taken for the check's own, stopped and deleted.
    quick(monkeypatch)
    monkeypatch.setattr(check_listed, "NEW_ENTRY_WAIT_S", 0.05)

    async def test(made):
        check = checked(made, instead(made, '[ "$1" = start ] && madeup start'), WORKS)
        found = await over(check)
        assert not found[BEGINS].works and "had 2 new sessions in" in found[BEGINS].seen, found[BEGINS].line
        assert "not tried" in found[STOPS].seen and "not tried" in found[DELETES].seen
        ids = [id for id, state, _ in made.listed() if state != "stopped"]
        assert len(ids) == 2 and {left.rpartition(" ")[2] for left in check.left} == set(ids)
        assert not [fact for fact in made.facts() if fact.get("view") in ids]
    held(test)


def test_a_window_that_says_why_it_cannot_open_is_no_window(monkeypatch):
    """It takes its time to start, writes one line and ends: a moment after that line it is judged, not before."""
    # Catches: «opened it», said of a view that nobody can use, since there was something to read.
    quick(monkeypatch)

    async def test(made):
        own = instead(made, '[ "$1" = overview ] && sleep 0.6 && echo no room && sleep 0.1 && exit 4')
        line = (await over(checked(made, own, None)))[VIEW].line
        assert line.startswith("no ") and "with the code 4, its last words: «no room»" in line, line
    held(test)


@pytest.mark.parametrize("first, lines", [("", 2), ('[ "$1" = start ] && madeup "$@" && exec sleep 30', 1)],
                         ids=["while it works", "while it starts"])
def test_a_person_who_has_had_enough_is_told_what_is_left(first, lines, monkeypatch):
    """Ended while its session works, as Ctrl+C does it, or while the line that starts it has not ended: no window's
    program goes on, and the session is named."""
    # Catches: a session that works on for an hour, and nobody who knows of it.
    quick(monkeypatch)

    async def test(made):
        made.server("start")                                                 # so that its list can be asked
        check, found = checked(made, instead(made, first), "work 50"), []

        async def all_of_it() -> None:
            """As the command does it."""
            try:
                async for finding in check.findings():
                    found.append(finding)
            finally:
                await check.end()
        running = asyncio.ensure_future(all_of_it())
        await until(lambda: len(found) == lines and made.listed())           # so far, and the session is there
        running.cancel()
        await asyncio.wait([running], timeout=10)
        (id, state, _), = made.listed()
        assert running.cancelled() and state == "working" and check.keeps and check.running == ()
        assert check.left == (f"The session of this check is still in its list: {id}",)
    held(test)

"""The check of a coding CLI over one that runs (`usecases/check_cli`): the made-up CLI with its own description says
yes on every line; with one ability switched off, no on that line. Each has a program, a server and folders of its own.
"""
import asyncio                                                               # a check that is ended in the middle
import os                                                                    # the end of a program that lingers
import re                                                                    # a number of seconds
import signal                                                                # how it is ended
from dataclasses import replace                                              # a file with one table more

import pytest                                                                # one case for each ability

from ade.adapters import pty_bridge                                          # how long a hang-up waits
from ade.model.cli_check import rest                                         # its waits
from ade.model.cli_carry import Carry                                        # the table
from ade.model.cli_check.findings import (AGAIN, CARRIES, DRAWN, GOES_ON, MODELS, SAYS, SIGNED, STARTS, VIEW, WAITS,
                                          WHAT, Back, Opened, carries)                              # the lines
from ade.model.cli_description import Description                            # what a file says
from ade.usecases import held_views                                          # how long the app waits for an end
from tests.usecases.check_rig import Seen, alive, checked, every, file, quick  # one of them, over the program
from tests.usecases.held_rig import held                                     # the program
from tests.usecases.source_rig import described                              # its ways to tell an id

ASKS, WORKS = "permission 0.1", "work 0.1"                                   # a turn that waits for a yes, or ends


def without(*lines: str) -> Description:
    """The example's file without these lines of it."""
    return file("madeup", *((line, "") for line in lines))


SERVER = '[server]\nstart = ["server", "start"]\ncheck = ["server", "status"]\nrunning = "is running"\n'
MODEL = '[models]\nlist = ["models"]\nread = "lines"\nmodel = ["--model", "{model}"]\n'
CASES = {                                                                    # name → its file, prompt and variables;
    #                                                                          the lines that then say no
    "whole": (without(), ASKS, {}, set()),
    "no approval": (without(), WORKS, {}, {WAITS}),
    "no prompt": (without(), None, {}, {WAITS, AGAIN, GOES_ON}),             # its id comes with the first message
    "no state": (without(), ASKS, {"MADEUP_LACKS": "states"}, {SAYS, WAITS}),
    "no drawing": (without(), ASKS, {"MADEUP_LACKS": "screen"}, {DRAWN}),
    "no way back": (file("madeup", ('prompt = ["--tells", ', 'prompt = [')), ASKS, {}, {AGAIN, GOES_ON}),
    "no server": (without(SERVER), ASKS, {}, {GOES_ON}),
    "a server of the window": (without(), WORKS, {"MADEUP_LACKS": "server"}, {WAITS, GOES_ON}),
    "no overview": (without('overview = ["overview", "--tells"]\n'), ASKS, {}, {VIEW}),
    "no models": (without(MODEL), ASKS, {}, {MODELS}),
    "no status": (without('status = ["login", "status"]\n'), ASKS, {}, {SIGNED}),
    "an id of ours": (described("ours"), WORKS, {}, {WAITS, MODELS, SIGNED}),
    "an id of its list": (described("list"), WORKS, {}, {WAITS, MODELS, SIGNED}),
    "an id of its file": (described("file"), WORKS, {}, {WAITS, MODELS, SIGNED}),
    "it fails": (without(), ASKS, {"MADEUP_FAILS": "3"}, set(WHAT)),
    "it is not there": (file("madeup", ('program = "madeup"', 'program = "madeup-2"')), ASKS, {}, set(WHAT)),
}


@pytest.fixture(scope="module")
def seen() -> "dict[str, Seen]":
    """Every case, over."""
    return every(CASES, WHAT)


@pytest.mark.parametrize("name", CASES)
def test_an_ability_that_is_switched_off_is_a_no_on_its_line(seen, name):
    """And on that one alone, beside those that need it. With all of them, every line is a yes."""
    # Catches: a check that says yes to what the app would not do, or blames the wrong part of a CLI.
    said = seen[name].found
    assert {what for what, finding in said.items() if not finding.works} == CASES[name][3], \
        "\n".join(finding.line for finding in said.values())


def test_what_was_seen_is_told(seen):
    """In the words of a person, with what the program itself said where it failed."""
    # Catches: a yes or a no that nobody can follow.
    whole = seen["whole"].found
    assert "said idle, working, blocked" in whole[SAYS].seen and "a permission" in whole[WAITS].seen
    assert "said blocked, with the prompt on its screen" in whole[AGAIN].seen  # it waits still, and says so
    assert "gave 2: small, large" in whole[MODELS].seen and "nobody is; `madeup login` signs in" in whole[SIGNED].seen
    fails = seen["it fails"].found
    assert "code 3, its last words: «nobody is signed in; run `madeup login`»" in fails[STARTS].seen
    assert "does not run: nobody is signed in" in fails[GOES_ON].seen        # why its server did not start
    assert re.search(r"nothing in \d+ s$", seen["no state"].found[SAYS].seen)  # 5, or more on a busy machine
    assert "not tried" in fails[WAITS].seen and "not tried" in fails[AGAIN].seen
    assert "no program `madeup-2` on the PATH" in seen["it is not there"].found[STARTS].seen
    assert "ended with the window" in seen["a server of the window"].found[GOES_ON].seen


def test_nothing_is_typed_and_nothing_of_the_app_is_written(seen):
    """The program is answered as by any terminal, and given no key; the app's folders are not even made."""
    # Catches: a check that answers a question of the CLI for a person, or that leaves a session in the app's list.
    for name, one_of_them in seen.items():
        assert not [fact for fact in one_of_them.facts if "typed" in fact or "sent" in fact], name
        assert not one_of_them.app, name
    first = next(fact for fact in seen["whole"].facts if "answers" in fact)
    assert first["answers"] == ["status", "device"] and first["rest"] == ""  # both questions, and nothing after


def test_the_program_is_ended_and_its_server_is_not(seen):
    """Each terminal is closed as a window is; what the CLI keeps running goes on."""
    # Catches: a check that stops the server with a person's own sessions in it, or leaves windows' programs behind.
    for name, one_of_them in seen.items():
        assert one_of_them.alive == [] and one_of_them.check.running == (), name
    assert seen["whole"].server == "server is running\n" and seen["whole"].check.opened
    assert not seen["it fails"].check.opened                                 # there never was a session


def test_what_was_found_is_what_runs(seen):
    """Its server's lines, its list, its models, its status: each starts the program that was found, by its path."""
    # Catches: a check of another program of that name, one the app itself would never start.
    assert seen["whole"].ran == {seen["whole"].program}
    for name, one_of_them in seen.items():
        assert one_of_them.ran <= {one_of_them.program}, name


def test_a_program_that_outlives_its_window_is_said(monkeypatch):
    """Another one on the same session would be two at once: the app waits, and so says no in the end."""
    # Catches: a check that hangs on such a program, or one that opens the session twice.
    quick(monkeypatch)
    monkeypatch.setattr(held_views, "LAST_END_S", 0.2)                       # how long the app waits for the end
    monkeypatch.setattr(pty_bridge, "CLOSE_GRACE_S", 0.1)

    async def test(made):
        check = checked(made, without(), WORKS, MADEUP_LINGERS_S="60")       # longer than all of it takes a busy PC
        found = {finding.what: finding async for finding in check.findings()}
        await check.end()
        assert not found[AGAIN].works and "has not ended yet" in found[AGAIN].seen, found[AGAIN].line
        still = check.running                                                # the session's, and the overview's
        assert len(still) == 2 and all(map(alive, still))
        for pid in still:                                                    # nothing of a test runs on after it
            os.kill(pid, signal.SIGKILL)
    held(test)


def test_a_person_who_has_had_enough_leaves_no_program_behind(monkeypatch):
    """Ended in the middle of the first wait, as Ctrl+C does it."""
    # Catches: a CLI that runs on without a terminal after the check was stopped.
    quick(monkeypatch)
    monkeypatch.setattr(rest, "TURN_S", 60.0)

    async def test(made):
        check, found = checked(made, without(), "work 50"), []

        async def all_of_it() -> None:
            """As the command does it."""
            try:
                async for finding in check.findings():
                    found.append(finding)
            finally:
                await check.end()
        running = asyncio.ensure_future(all_of_it())
        while not any("view" in fact for fact in made.facts()):              # it is there
            await asyncio.sleep(0.02)
        pid = next(fact["pid"] for fact in made.facts() if "view" in fact)
        running.cancel()
        await asyncio.wait([running], timeout=10)
        assert running.cancelled() and found == [] and not alive(pid)
    held(test)


@pytest.mark.parametrize("works", [True, False])
def test_the_file_that_another_account_goes_on_with(works):
    """With `[carry]` one line more, after the way back: whether its session's file is where the table says."""
    # Catches: a table that names a place where nothing is, found out by a person who changes the account.
    session = Back("ab12", "ab12", Opened(("madeup", "--session", "ab12")))
    carry = Carry("sessions/{id}.txt", ("--fork", "{file}"))
    own = replace(without(), carry=carry)
    found = carries(own, session, "/home/sessions/ab12.txt" if works else None, True)
    assert (found.what, found.works, found.by) == (CARRIES, works, "[carry]")
    assert "second account" in found.seen if works else "sessions/{id}.txt" in found.change
    assert "--prompt" in carries(own, session, None, False).change
    assert not carries(own, None, None, True).works                          # it could not be opened again

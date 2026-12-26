"""The models of a described CLI's account (`usecases/held_models`), asked through its source: nobody waits for them,
and a start is given one only where it can be.
"""
import asyncio                                                               # the line runs by itself

import pytest                                                                # what is refused

from ade.model.model_list import ModelList                                   # what is known of them
from ade.model.source import Start                                           # what a person asks for
from ade.usecases.held_models import AGAIN_S, OLD_S                          # when they are asked for again
from tests.usecases.held_source_rig import FULL, Rig                         # a source with everything made up

TEXT = FULL + '[models]\nlist = ["models"]\nread = "lines"\nmodel = ["--model", "{model}"]\n'  # and its models
ASKED = ("models",)                                                          # the line's own words
BESIDE = '''variables = { MADEUP_WATCH = "0" }
[models.set]
list = ["config", "{folder}"]
model = "model"
'''                                                                         # another line that asks; what both run with


def names(rig: Rig) -> list[str]:
    """What is known now."""
    return [one.id for one in rig.source.models().known]


def asked(rig: Rig) -> int:
    """How often the line was run."""
    return sum(line.argv[1:] == ASKED for line in rig.lines.ran)


async def settles(rig: Rig) -> None:
    """The line has ended, and who reads the rows is told."""
    for _ in range(20):                                                      # its program is looked up in a thread
        await asyncio.sleep(0.001)
    await rig.passes(0.05)


def test_nobody_waits_for_them(tmp_path):
    """Not asked before somebody wants to know; then once, in the background, and the rows are told when they come."""
    # Catches: a program run at each start of the app for a list nobody looks at; a window that stands while a CLI asks
    # its provider, which one of them does for seven seconds.
    async def scenario():
        rig = Rig(tmp_path, TEXT)
        rig.lines.prints[ASKED] = (0, "a-1\tThe first\nb-2\n")
        rig.lines.gate = asyncio.Event()                                     # the line hangs
        await rig.passes(5)
        assert asked(rig) == 0 and rig.source.models(ask=False) == ModelList(waiting=True)  # not silent
        assert names(rig) == [] and names(rig) == []                         # at once, both times
        await settles(rig)
        assert asked(rig) == 1 and names(rig) == [] and rig.changes == 0
        started = rig.source.start_line(Start("/work", "dark", "mend it", model="c-3"))  # one it may know
        assert started.argv[1:] == ("--model", "c-3", "--", "mend it")       # before the start's own words
        rig.lines.gate.set()
        await settles(rig)
        assert names(rig) == ["a-1", "b-2"] and rig.changes == 1 and asked(rig) == 1
        assert rig.lines.ran[0].cwd == str(rig.env.home())                   # in no project of the person's
    asyncio.run(scenario())


def test_its_questions_are_asked_one_at_a_time(tmp_path):
    """The list and the model that is set, wanted at the same moment: one line runs after the other, each with the
    variables that the file names for them, and each to be ended with what it started."""
    # Catches: OpenCode 2.6.7 in a home it never used, where of two servers for one question each one died, so that New
    # session showed its error for a minute and a first prompt was refused; and one that asks without the switch that
    # lets it answer where the computer has no file watcher left.
    async def scenario():
        rig = Rig(tmp_path, TEXT + BESIDE)
        rig.lines.prints[ASKED] = (0, "a-1\nb-2\n")
        rig.lines.prints[("config", "/work")] = (0, '{"model": "b-2"}')
        rig.lines.gate = asyncio.Event()                                     # each takes its time
        rig.source.models(folder="/work")
        await settles(rig)
        assert (rig.lines.busy, len(rig.lines.ran)) == (1, 1)                # the other one waits for it
        rig.lines.gate.set()
        await settles(rig)
        found = rig.source.models(folder="/work")
        assert ([one.id for one in found.known], found.set.id, rig.lines.most) == (["a-1", "b-2"], "b-2", 1)
        assert sorted(line.argv[1:] for line in rig.lines.ran) == [("config", "/work"), ASKED]
        assert rig.lines.wholes == [True, True] and {one["MADEUP_WATCH"] for one in rig.lines.variables} == {"0"}
    asyncio.run(scenario())


def test_an_error_is_shown_without_its_way_through_the_program(tmp_path):
    """Of what a line that failed printed, the sentence that names the error."""
    # Catches: a list of places inside a CLI's own program, shown to a person who wants to choose a model.
    async def scenario():
        rig = Rig(tmp_path, TEXT)
        rig.lines.prints[ASKED] = (1, "Error: the server ended early\n    at start (/$bunfs/root/cli.js:1:2)\n"
                                      "    at async run (/$bunfs/root/cli.js:3:4)\n")
        rig.source.models()
        await settles(rig)
        assert rig.source.models(ask=False).failed == \
            "Made up could not be asked for its models: Error: the server ended early"
    asyncio.run(scenario())


def test_how_long_an_answer_holds(tmp_path):
    """For an hour; a line that fails, or says nothing, takes nothing away and is run again after a minute."""
    # Catches: a list that is empty for good because the PC had no network at the first look; a CLI asked at every look.
    async def scenario():
        rig = Rig(tmp_path, TEXT)
        rig.lines.prints[ASKED] = [(1, "x-9\n"), (0, "a-1\n"), (0, ""), (0, "b-2\n"), (0, "b-2\n")]
        for wait, known, changes in ((0, [], 1), (AGAIN_S - 1, [], 1), (1, ["a-1"], 2), (OLD_S - 1, ["a-1"], 2),
                                     (1, ["a-1"], 3), (AGAIN_S, ["b-2"], 4), (OLD_S, ["b-2"], 5)):
            await rig.passes(wait)
            before = asked(rig)
            rig.source.models()                                              # somebody looks
            await settles(rig)
            assert (names(rig), rig.changes) == (known, changes), wait
            assert asked(rig) - before == (wait not in (AGAIN_S - 1, OLD_S - 1)), wait
    asyncio.run(scenario())


def test_a_model_its_cli_has_not_listed_is_refused(tmp_path):
    """Once they are known: before that the CLI judges. An effort where none is asked for, always."""
    # Catches: a start with a model that has gone, which some CLIs answer by running another one, unsaid.
    async def scenario():
        rig = Rig(tmp_path, TEXT)
        rig.lines.prints[ASKED] = (0, "a-1\n")
        rig.source.models()
        await settles(rig)
        assert rig.source.start_line(Start("/work", "dark", model="a-1")).argv[1:] == ("--model", "a-1")
        for wrong in (Start("/work", "dark", model="c-3"), Start("/work", "dark", effort="low"),
                      Start("/work", "dark", model="--yolo")):
            with pytest.raises(ValueError):
                rig.source.start_line(wrong)
        assert len(rig.source._built) == 1                                   # nothing is left of those
    asyncio.run(scenario())


def test_a_cli_without_them(tmp_path):
    """No list, nothing run, and a start that asks for one is refused with the CLI's name."""
    # Catches: a choice that is dropped in silence.
    async def scenario():
        rig = Rig(tmp_path)
        assert rig.source.models() == ModelList(takes="nothing")             # nothing known, nobody asked
        await settles(rig)
        assert rig.lines.ran == []
        with pytest.raises(ValueError, match="Made up is not asked for a model"):
            rig.source.start_line(Start("/work", "dark", model="a-1"))
    asyncio.run(scenario())


def test_the_app_ends_while_they_are_asked_for(tmp_path):
    """The line is ended with it, and none comes after."""
    # Catches: a program that is left behind, a list of rows told of by a source that is closed.
    async def scenario():
        rig = Rig(tmp_path, TEXT)
        rig.lines.prints[ASKED], rig.lines.gate = (0, "a-1\n"), asyncio.Event()
        rig.source.models()
        await settles(rig)
        assert len(asyncio.all_tasks()) == 2                                 # this one, and the line
        await rig.source.close()
        await asyncio.sleep(0)
        assert len(asyncio.all_tasks()) == 1
        rig.lines.gate.set()
        await rig.passes(OLD_S)
        assert names(rig) == []                                              # who looks now asks nobody
        await settles(rig)
        assert asked(rig) == 1 and rig.changes == 0
    asyncio.run(scenario())


def test_a_sign_in_or_a_sign_out_has_them_asked_anew(tmp_path):
    """At once, where anybody ever wanted to know them; what is known stays meanwhile, and after it the answer is
    believed, also when nothing is left. One that ran while somebody signed in is asked once more."""
    # Catches: a provider signed in to a moment ago whose models come an hour later; those of one signed out of that
    # stay; an answer from just before the sign-in kept as the new one.
    async def scenario():
        rig = Rig(tmp_path, TEXT)
        rig.lines.prints[ASKED] = [(0, "a-1\n"), (0, "a-1\nb-2\n"), (0, ""), (0, "a-1\n"), (0, "c-3\n")]
        rig.source.signs_changed()
        await settles(rig)
        assert asked(rig) == 0                                               # nobody looks at them
        assert names(rig) == []
        await settles(rig)
        for known, before in ((["a-1", "b-2"], ["a-1"]), ([], ["a-1", "b-2"])):
            rig.source.signs_changed()
            assert [one.id for one in rig.source.models(ask=False).known] == before
            await settles(rig)
            assert [one.id for one in rig.source.models(ask=False).known] == known
        assert asked(rig) == 3 and rig.source.models(ask=False).silent
        rig.lines.gate = asyncio.Event()
        rig.source.signs_changed()                                           # its line hangs
        await settles(rig)
        rig.source.signs_changed()
        rig.lines.gate.set()
        await settles(rig)
        assert names(rig) == ["c-3"] and asked(rig) == 5
    asyncio.run(scenario())

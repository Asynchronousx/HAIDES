"""A start's model and effort, on the fakes: the exact line of a person's start and of a caller's; what a caller
leaves out is the person's last choice; the word `auto` is no value, so its flag is not on the line, over a kept
choice too; with nothing chosen and nothing kept, a start runs with no flag at all (Claude Code's own defaults) and is
never refused for it; the last choice is written by a person's start that worked (code 0 and a new row) and by
nothing else, `None` for what was auto; the table refuses a value outside a list by its name. `--model auto` and
`--effort auto` never reach a line. Expected values are written out here.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # parametrised cases

from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a person's page, an outside caller
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes

FOLDER = "/home/user/project-1"                                              # where the sessions run
INLINE = '{"worktree":{"bgIsolation":"none"},"theme":"dark-ansi"}'           # the launch settings, dark palette
CALLER = Caller(Via.CONTROL, None, "made-up caller")                 # the person's own terminal


def line(model: "str | None", effort: "str | None", prompt: "str | None" = None) -> tuple:
    """A launch line, written out: each flag only for a named value, before the settings; the prompt after a bare
    `--`."""
    flags = (("--model", model) if model else ()) + (("--effort", effort) if effort else ())  # only what is named
    return ("claude", "--bg", *flags, "--settings", INLINE) + (("--", prompt) if prompt else ())


def launches(rig) -> list:
    """Every launch line run so far, a person's (in a pty) and a caller's (without one), with its folder."""
    pty = [(p.opened.argv, p.opened.cwd) for p in rig.ptys if p.opened and p.opened.argv[1] == "--bg"]  # in the pane
    return pty + [(ln.argv, ln.cwd) for ln in rig.cli.lines if ln.argv[1] == "--bg"]  # without a pty


def no_auto_word(rig) -> bool:
    """No line run so far holds the word `auto` (the wire's word is never written as a value)."""
    return not any("auto" in argv for argv, _cwd in launches(rig))           # every line, every argument


async def drained(rig, task):
    """A start's answer once its bounded reads after the launch have run on the fake clock."""
    for _ in range(6):                                                       # the reads, one second apart
        await rig.settle()                                                   # one read
        await rig.clock.advance(1.0)                                         # a second
    return await task                                                        # done


async def person_start(rig, new: list, code: int = 0, **choice):
    """A person's start in the pane whose launch ends with `code` after `new` entries were listed."""
    task = asyncio.create_task(rig.lifecycle.start_for_person(FOLDER, "made-up prompt", **choice))
    await rig.settle()                                                       # the launch runs in the pane's pty
    rig.cli.entries = rig.cli.entries + new                                  # what the supervisor lists
    rig.pty.end(code)                                                        # the launch ends
    return await drained(rig, task)                                          # judged


async def page_start(rig, args: dict, new: list):
    """The page's `start` through the table (a person's, in the pane), its launch ending with code 0 after `new`."""
    task = asyncio.create_task(rig.table.call("start", {"folder": FOLDER, **args}, PAGE_CALLER))  # as the page sends
    await rig.settle()                                                       # the launch runs in the pane's pty
    rig.cli.entries = rig.cli.entries + new                                  # what the supervisor lists
    rig.pty.end(0)                                                           # the launch ends
    return await drained(rig, task)                                          # the table's answer


def listed_by_launch(rig, *new) -> None:
    """The next caller's launch lists `new` once it ran, as the supervisor does (`run_launch` is wrapped once)."""
    original = rig.cli.run_launch                                            # the fake's own: it records the line

    async def run_launch(launch):
        """Recorded, then the new rows are listed; later launches as the fake answers them."""
        rig.cli.run_launch = original                                        # once
        result = await original(launch)                                      # recorded, answered as scripted
        rig.cli.entries = rig.cli.entries + list(new)                        # listed from the next read on
        return result                                                        # as scripted
    rig.cli.run_launch = run_launch                                          # used by `start_for_caller`


def kept(rig) -> tuple:
    """The last choice as the settings file holds it."""
    return rig.store.settings.get("last_model"), rig.store.settings.get("last_effort")


def pushed(rig) -> tuple:
    """The last choice as the pages were last told it."""
    values = rig.hub.state()["settings"]["values"]                           # as pushed
    return values["last_model"], values["last_effort"]                       # the two fields


def test_the_exact_line_of_a_persons_start_and_of_a_callers(tmp_path):
    # Catches: a start whose line has not the model or the effort it was given, the two flags after the prompt, the
    # values swapped, or the two ways in building different lines.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session there
        rig.settings.load()                                                  # as at start
        rig.terminal.join(Sink())                                            # a page shows the pane
        await person_start(rig, [entry("0000000c")], model="opus", effort="high")  # a person's
        rig.cli.outcomes["run_launch"] = (1, "", "made-up launch failure\n")  # a caller's launch fails (one read)
        await rig.lifecycle.start_for_caller(FOLDER, "made-up prompt", False, "made-up caller", model="sonnet",
                                             effort="max")                   # a caller's
        return launches(rig)
    assert asyncio.run(body()) == [(line("opus", "high", "made-up prompt"), FOLDER),
                                   (line("sonnet", "max", "made-up prompt"), FOLDER)]


def test_a_caller_borrows_what_it_leaves_out_from_the_persons_last_choice(tmp_path):
    # Catches: a caller's start with a value missing, the person's value overruling the caller's, or a caller's
    # values written as the person's last choice.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session there
        rig.store.settings = {"last_model": "opus", "last_effort": "high"}   # the person's last choice, kept
        rig.settings.load()                                                  # as at start
        rig.cli.outcomes["run_launch"] = (1, "", "made-up launch failure\n")  # each caller's launch: one read after
        for choice in ({"model": "haiku"}, {"effort": "low"}, {}):           # one left out, the other, both
            await rig.lifecycle.start_for_caller(FOLDER, None, False, "made-up caller", **choice)
        rig.cli.outcomes["run_launch"] = (0, "", "")                         # one that works
        listed_by_launch(rig, entry("0000000c"))                             # and lists a new row
        await rig.lifecycle.start_for_caller(FOLDER, None, False, "made-up caller", model="fable", effort="max")
        return launches(rig), kept(rig)
    run, last = asyncio.run(body())                                          # one run
    assert run == [(line("haiku", "high"), FOLDER), (line("opus", "low"), FOLDER), (line("opus", "high"), FOLDER),
                   (line("fable", "max"), FOLDER)]                           # value by value
    assert last == ("opus", "high")                                          # a caller never changes it


@pytest.mark.parametrize("choice, ran", [({}, (None, None)), ({"model": "haiku"}, ("haiku", None)),
                                         ({"effort": "low"}, (None, "low"))])
def test_with_no_last_choice_a_callers_start_runs_with_what_it_named(tmp_path, choice, ran):
    # Catches: a caller's start refused for a missing choice, or a flag written for a value nobody named.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session there
        rig.settings.load()                                                  # nothing kept
        rig.cli.outcomes["run_launch"] = (1, "", "made-up launch failure\n")  # its launch fails (one read after)
        started = await rig.lifecycle.start_for_caller(FOLDER, None, False, "made-up caller", **choice)
        return started.error, launches(rig), kept(rig)
    assert asyncio.run(body()) == ("made-up launch failure", [(line(*ran), FOLDER)], (None, None))  # run; nothing kept


def test_an_auto_start_hands_no_flag_and_leaves_the_last_choice_at_none(tmp_path):
    # Catches: the first Enter of the panel refused, `--model auto` or `--effort auto` on the line, a default written
    # for the person, or «auto» kept in the settings file.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session there
        rig.settings.load()                                                  # nothing kept: the very first time
        rig.terminal.join(Sink())                                            # a page shows the pane
        answer = await page_start(rig, {"model": "auto", "effort": "auto"}, [entry("0000000c")])  # as the page sends
        return answer["ok"], launches(rig), kept(rig), pushed(rig), no_auto_word(rig)
    assert asyncio.run(body()) == (True, [(line(None, None), FOLDER)], (None, None), (None, None), True)


def test_a_kept_choice_serves_a_start_that_names_none(tmp_path):
    # Catches: a kept `opus` and `high` ignored when the page or a caller leaves the two values out.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session there
        rig.store.settings = {"last_model": "opus", "last_effort": "high"}   # the person's last choice, kept
        rig.settings.load()                                                  # as at start
        rig.terminal.join(Sink())                                            # a page shows the pane
        await page_start(rig, {}, [entry("0000000c")])                       # a person's, both left out
        rig.cli.outcomes["run_launch"] = (1, "", "made-up launch failure\n")  # a caller's launch fails (one read)
        await rig.table.call("start", {"folder": FOLDER}, CALLER)            # a caller's, both left out
        return launches(rig), kept(rig)
    assert asyncio.run(body()) == ([(line("opus", "high"), FOLDER)] * 2, ("opus", "high"))  # served; kept as it was


def test_auto_overrides_a_kept_choice_and_a_persons_start_clears_it(tmp_path):
    # Catches: the kept choice used where the person said auto, the word reaching the line, a caller's auto
    # clearing the person's choice, or a person's auto start leaving the old choice kept (the panel would reopen on it).
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session there
        rig.store.settings = {"last_model": "opus", "last_effort": "high"}   # the person's last choice, kept
        rig.settings.load()                                                  # as at start
        rig.terminal.join(Sink())                                            # a page shows the pane
        rig.cli.outcomes["run_launch"] = (0, "", "")                         # a caller's start that works
        listed_by_launch(rig, entry("0000000b"))                             # and lists a new row
        await rig.table.call("start", {"folder": FOLDER, "model": "auto", "effort": "auto"}, CALLER)  # a caller's
        seen = [kept(rig)]                                                   # a caller never changes it
        await page_start(rig, {"model": "auto", "effort": "max"}, [entry("0000000c")])  # a person's: model auto
        seen.append((kept(rig), pushed(rig)))                                # kept and pushed
        await page_start(rig, {"model": "sonnet", "effort": "auto"}, [entry("0000000d")])  # the other way round
        seen.append((kept(rig), pushed(rig)))                                # kept and pushed
        return launches(rig), seen, no_auto_word(rig)
    run, seen, clean = asyncio.run(body())                                   # one run
    assert run == [(line(None, "max"), FOLDER), (line("sonnet", None), FOLDER),  # the pane's, in order
                   (line(None, None), FOLDER)]                               # the caller's, without a pty
    assert seen == [("opus", "high"), ((None, "max"), (None, "max")), (("sonnet", None), ("sonnet", None))]
    assert clean                                                             # no `auto` on any line


def test_the_last_choice_is_written_only_by_a_persons_start_that_worked(tmp_path):
    # Catches: a last choice written by a start that gave no row, by one whose launch failed (rows can show for a
    # code other than 0), or by a caller.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session there
        rig.settings.load()                                                  # nothing kept
        rig.terminal.join(Sink())                                            # a page shows the pane
        seen = []                                                            # the kept choice after each start
        await person_start(rig, [], model="opus", effort="high")             # code 0, no new row
        seen.append(kept(rig))
        await person_start(rig, [entry("0000000c")], code=1, model="opus", effort="high")  # a row, but code 1
        seen.append(kept(rig))
        listed_by_launch(rig, entry("0000000d"))                             # a caller's start that worked
        await rig.lifecycle.start_for_caller(FOLDER, None, False, "made-up caller", model="haiku", effort="low")
        seen.append(kept(rig))
        await person_start(rig, [entry("0000000e"), entry("0000000f")], model="sonnet", effort="max")  # several
        seen.append((kept(rig), rig.hub.state()["settings"]["values"]["last_model"]))  # kept and pushed
        await person_start(rig, [entry("00000010")], model="fable", effort="low")  # one new row
        seen.append(kept(rig))
        return seen
    assert asyncio.run(body()) == [(None, None), (None, None), (None, None), (("sonnet", "max"), "sonnet"),
                                   ("fable", "low")]


def test_the_command_takes_both_and_the_table_refuses_a_value_outside_a_list(tmp_path):
    # Catches: `start` dropping the two values on the way to the line, a start refused for a value left out, or a
    # made-up model reaching the use case.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session there
        rig.settings.load()                                                  # nothing kept
        rig.cli.outcomes["run_launch"] = (1, "", "made-up launch failure\n")  # one read after the launch
        answers = [await rig.table.call("start", {"folder": FOLDER, "model": "opus", "effort": "xhigh"}, CALLER),
                   await rig.table.call("start", {"folder": FOLDER}, CALLER),
                   await rig.table.call("start", {"folder": FOLDER, "model": "claude-opus", "effort": "low"}, CALLER),
                   await rig.table.call("start", {"folder": FOLDER, "model": "opus", "effort": "ultra"}, PAGE_CALLER)]
        return answers, launches(rig)
    answers, run = asyncio.run(body())                                       # one run
    assert answers == [{"ok": False, "error": "made-up launch failure"}, {"ok": False, "error": "made-up launch failure"},
                       {"ok": False, "error": "start: argument 'model' must be one of the choices "
                                              "['auto', 'haiku', 'sonnet', 'opus', 'fable'], not 'claude-opus'"},
                       {"ok": False, "error": "start: argument 'effort' must be one of the choices "
                                              "['auto', 'low', 'medium', 'high', 'xhigh', 'max'], not 'ultra'"}]
    assert run == [(line("opus", "xhigh"), FOLDER), (line(None, None), FOLDER)]  # the first two ran

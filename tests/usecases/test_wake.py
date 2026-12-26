"""A session of another terminal brought here, on the rig and its fake clock: `usecases/wake` through
the command `bring` (a person's only), the fake hang-up and the fake resume. The calls in order and the card held
across polls; each refusal of step 1 (nothing sent); a list that could not be read proves nothing at steps 2 to 4;
one bring at a time; an outside caller refused by the table; the cap bounds nothing. The failures, the selection
moved meanwhile and the retry: `test_wake_failures.py`.
"""
import asyncio                                                               # the use cases are async
from dataclasses import replace                                              # a row of another conversation

import pytest                                                                # parametrised cases

from ade.model.settings import REST_BEFORE_ATTACH_MS                         # the rest before an attach
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the page; an outside caller
from tests.usecases.rig import entry, interactive                            # made-up entries
from tests.usecases.wake_rig import (BG, BROUGHT, DARK, HERE, KEY, MID, OLD, PID, S, UNREAD, bring, card, lines,
                                     ready, resumed, sent, until_done, wake)  # the bring's shared pieces

CALLER = Caller(Via.CONTROL, None, "a script")                               # an outside caller
DEFAULT = [interactive(pid=PID, cwd=HERE), MID, OLD]                         # the rig's three rows


def test_the_happy_path_in_its_order_and_the_card_holds_across_polls(tmp_path):
    # Catches: a resume run before the session ended there (a copy), a hang-up sent to another pid than the fresh
    # read's, a resume with another line or folder, the card `bringing` replaced by a poll before the attach, a
    # selection that does not follow, or a row not attached.
    async def case():
        rig = await ready(tmp_path)                                          # S selected, its card
        rig.adapters.process_end.outcome = "stay"                            # sent; it ends a moment later
        rig.cli.outcomes["resume"] = (0, "backgrounded · 000000b1\n", "", BROUGHT)  # the same conversation, listed
        task = bring(rig)                                                    # the second press
        await rig.settle()                                                   # step 1, `bringing`, the hang-up
        held = [card(rig)]                                                   # the pane at step 2
        for _ in range(3):                                                   # still listed: three reads of step 2
            await rig.clock.advance(0.5)                                     # the next one
            await rig.sessions.poll_once()                                   # and a poll of the clock's between
            await rig.settle()                                               # its listeners
            held.append(card(rig))                                           # held by itself
        rig.cli.entries = [e for e in rig.cli.entries if e.get("pid") != PID]  # it ended there
        answer = await until_done(rig, task)                                 # steps 2 to 4
        await rig.clock.advance(REST_BEFORE_ATTACH_MS / 1000)                # the attach rule's rest
        await rig.settle()                                                   # its fresh read and the attach
        names = [name for name, _ in rig.cli.calls]                          # every call of `claude`, in order
        argv = [p.opened.argv for p in rig.ptys if p.opened]                 # what each pty runs
        return held, answer, names, rig.adapters.process_end.asked, resumed(rig), rig.hub.view.selected, argv, \
            [r["key"] for r in rig.hub.state()["rows"]]
    held, answer, names, asked, lines_run, selected, argv, order = asyncio.run(case())
    assert held == ["bringing"] * 4                                          # from step 2, across polls
    assert answer["ok"] is True and answer["result"]["selected"] == BG       # the view, as it worked
    assert asked == [(PID, KEY)]                                             # one hang-up, the fresh read's pid
    first = names.index("resume")                                            # the resume …
    assert names.count("resume") == 1 and names[first - 1] == "list_raw" and names[first + 1] == "list_raw"
    assert lines_run == [(["claude", "--resume", S, "--bg", "--settings", DARK], HERE)]  # its line, its folder
    assert selected == BG and argv == [("claude", "attach", BG)]             # followed, attached
    assert order == ["00000002", BG, "00000001"]                             # at the interactive row's place


async def refused(tmp_path, prepare) -> tuple:
    """`wake.bring` of the row `prepare(rig)` gives back (after it changed the list as it likes); the refusal's
    words, the hang-ups asked, the commands sent and the pane's card."""
    rig = await ready(tmp_path)                                              # S selected
    row = await prepare(rig)                                                 # the case
    try:
        await wake(rig).bring(row)                                           # the use case itself
    except (RuntimeError, ValueError) as error:                              # refused
        return str(error), rig.adapters.process_end.asked, sent(rig), card(rig)
    return None, rig.adapters.process_end.asked, sent(rig), card(rig)        # not refused: the test fails


async def gone(rig):
    """The row as the command named it; the list then no longer lists it."""
    row = rig.row(KEY)                                                       # as named
    rig.cli.entries = [MID, OLD]                                             # gone since
    return row


async def background(rig):
    """A background row named."""
    rig.cli.entries = [BROUGHT, MID, OLD]                                    # listed here
    await rig.sessions.poll_once()                                           # as the command would read it
    return rig.row(BG)


async def pid_only(rig):
    """An interactive row with no sessionId named."""
    rig.cli.entries = [{"pid": 77, "cwd": HERE, "kind": "interactive", "startedAt": 1794508100000}, MID, OLD]
    await rig.sessions.poll_once()                                           # as the command would read it
    return rig.row("pid:77")


async def another(rig):
    """The row named with another conversation than the one listed under its key."""
    return replace(rig.row(KEY), session_id="00000000-0000-4000-8000-00000000dead")


async def unread(rig):
    """The list fails from now on."""
    row = rig.row(KEY)                                                       # as named
    rig.cli.list_error = UNREAD                                              # it cannot be read
    return row


@pytest.mark.parametrize("prepare, said", [
    (gone, "is not listed now: nothing was done"), (background, "is not open in another terminal: nothing was done"),
    (pid_only, "has no conversation id to continue it by here: nothing was done"),
    (another, "is another conversation now: nothing was done"),
    (unread, "the list could not be read: nothing was done")], ids=["gone", "background", "pid-only", "another", "unread"])
def test_each_refusal_of_step_one_sends_nothing(tmp_path, prepare, said):
    # Catches: a hang-up sent to a row that is gone, to a background session (the app never ends one), to a row with
    # no conversation to continue by id, to a pid that now holds another conversation, or on a list that proves
    # nothing; or a card put for a bring that never started.
    words, asked, others, pane = asyncio.run(refused(tmp_path, prepare))
    assert words is not None and said in words and asked == [] and others == []  # refused, nothing sent
    assert pane not in ("bringing", "not_brought")                           # no card of a bring


def test_a_gone_row_is_named_in_the_refusal(tmp_path):
    # Catches: a refusal that does not say which row (the person may have moved since the press).
    words, *_ = asyncio.run(refused(tmp_path, gone))
    called = KEY.removeprefix("sid:")[:8]                                    # as the list calls one with no name
    assert words == f"{called} is not listed now: nothing was done"


def test_a_read_that_failed_in_step_two_is_not_gone_and_no_resume_runs(tmp_path):
    # Catches: a failed read taken for «it ended there» (`rows()` is empty then), and a resume run on that guess.
    async def case():
        rig = await ready(tmp_path)                                          # S selected
        original = rig.adapters.process_end.hang_up                          # the fake's own: its entry goes

        async def then_unread(pid, key):
            """The hang-up ends it; every read from now on fails (it is gone, and no read can say so)."""
            sent_now = await original(pid, key)                              # recorded, its entry gone
            rig.cli.list_error = UNREAD                                      # from now on
            return sent_now                                                  # sent
        rig.adapters.process_end.hang_up = then_unread                       # this case's
        answer = await until_done(rig, bring(rig))                           # to the bound
        return answer, resumed(rig), card(rig), lines(rig)
    answer, run, pane, said = asyncio.run(case())
    assert run == [] and answer["ok"] is False                               # nothing resumed, refused
    assert pane == "not_brought" and said[0] == "Not known whether it ended there: the list could not be read."
    assert answer["error"].startswith("Not known whether it ended there")    # the answer says the same


def test_a_conversation_listed_here_already_at_step_three_runs_nothing(tmp_path):
    # Catches: a resume run while `/bg` was typed in the other terminal meanwhile (a copy of a live session).
    async def case():
        rig = await ready(tmp_path)                                          # S selected
        original = rig.adapters.process_end.hang_up                          # the fake's own

        async def moved(pid, key):
            """The hang-up ends it, and `/bg` had listed it here already."""
            result = await original(pid, key)                                # recorded, its entry gone
            rig.cli.entries = [BROUGHT, *rig.cli.entries]                    # its background row, listed
            return result                                                    # sent
        rig.adapters.process_end.hang_up = moved                             # this case's
        answer = await until_done(rig, bring(rig))                           # to its end
        return answer, resumed(rig), rig.hub.view.selected
    answer, run, selected = asyncio.run(case())
    assert answer["ok"] is True and run == [] and selected == BG             # followed by the list's rule, nothing run


def test_a_read_that_failed_in_step_four_is_not_a_failure_of_the_resume(tmp_path):
    # Catches: «could not be continued» said of a list that could not be read after a resume that worked.
    async def case():
        rig = await ready(tmp_path)                                          # S selected
        original = rig.cli.run_resume                                        # the fake's own

        async def then_unread(line):
            """The resume answers; every later read fails."""
            result = await original(line)                                    # recorded
            rig.cli.list_error = UNREAD                                      # from now on
            return result                                                    # code 0
        rig.cli.run_resume = then_unread                                     # this case's
        answer = await until_done(rig, bring(rig))                           # to the bound
        return answer, lines(rig), len(resumed(rig))
    answer, said, runs = asyncio.run(case())
    assert runs == 1 and answer["ok"] is False                               # one resume, not known
    assert said[0] == "It ended there; not known whether it continues here: the list could not be read."


def test_a_second_bring_while_one_runs_is_refused_with_nothing_sent(tmp_path):
    # Catches: two hang-ups, or two resumes of one conversation (a copy), from two presses close together.
    async def case():
        rig = await ready(tmp_path)                                          # S selected
        rig.adapters.process_end.outcome = "stay"                            # the first one waits in step 2
        first = bring(rig)                                                   # the first bring
        await rig.settle()                                                   # under way
        second = await rig.table.call("bring", {"session": KEY}, PAGE_CALLER)       # a second meanwhile
        rig.cli.entries = [e for e in rig.cli.entries if e.get("pid") != PID]  # the first one's session ends
        await until_done(rig, first)                                         # the first to its end
        return second, rig.adapters.process_end.asked
    second, asked = asyncio.run(case())
    assert second == {"ok": False, "error": "a bring is running: wait for its end"} and len(asked) == 1


def test_an_outside_callers_bring_is_refused_by_the_table(tmp_path):
    # Catches: a session of another terminal ended by a script (a bring is a person's only: `Kind.PERSON`).
    async def case():
        rig = await ready(tmp_path)                                          # S selected
        answer = await rig.table.call("bring", {"session": KEY}, CALLER)     # through the control endpoint
        return answer, rig.adapters.process_end.asked, sent(rig)
    answer, asked, others = asyncio.run(case())
    assert answer == {"ok": False, "error": "bring: only the person does this, in HAIDES's window"}
    assert asked == [] and others == []                                      # nothing sent


def test_the_cap_of_live_background_sessions_bounds_nothing_here(tmp_path):
    # Catches: a bring refused by the cap (it bounds an outside caller's start only; a bring is a person's). The cap
    # cannot be 0 (the settings refuse it): at 1 with two live background rows it is passed already.
    async def case():
        rig = await ready(tmp_path, [entry("0000000a"), entry("0000000b"), *DEFAULT])  # two live background rows
        rig.settings.set_person_only("cap", "1")                             # the cap, its least value, passed
        rig.cli.outcomes["resume"] = (0, "", "", BROUGHT)                    # the same conversation, listed
        return await until_done(rig, bring(rig)), resumed(rig)
    answer, run = asyncio.run(case())
    assert answer["ok"] is True and len(run) == 1                            # brought, cap or not


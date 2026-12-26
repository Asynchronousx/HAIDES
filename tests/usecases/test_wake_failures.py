"""A bring that failed, and trying again, on the rig and its fake clock. Each failure says its case on
the card `not_brought` (its words exact, what still works) and in the command's refused answer; for the happy path and
each failure, a person who moved to another row meanwhile keeps their pane and its pty, and no card is put. Trying
again (↵ or a click on the card that opens: `select … open` from a page) resumes without a second hang-up, answers
before the resume ends, does nothing for an outside caller, is refused while one runs, and is forgotten once another
row is selected. A copy is left listed; nothing is deleted or stopped.
"""
import asyncio                                                               # the use cases are async

import pytest                                                                # parametrised cases

from ade.model import pane                                                   # the cards' words
from ade.model.settings import REST_BEFORE_ATTACH_MS                         # the rest before an attach
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the page; an outside caller
from tests.usecases.wake_rig import (BG, BROUGHT, COPY, KEY, PID, bring, card, lines, ready, resumed, sent,
                                     until_done)                             # the bring's shared pieces

CALLER = Caller(Via.CONTROL, None, "a script")                               # an outside caller
OTHER = "00000002"                                                           # the row the person moves to
NOT_ENDED = ["It did not end there."]                                        # still listed at the bound
REFUSED = ["It did not end there.", "Operation not permitted", "Nothing was changed."]  # the system refused
NOT_CONTINUED = ["It ended there and could not be continued here.", "made-up words", "↵ or a click tries again."]
NOTHING_LISTED = ["It ended there and could not be continued here.", "↵ or a click tries again."]
COPIED = ["Claude Code started a copy: the session is still open in the other terminal."]


def stays(rig):
    """The hang-up is sent; the entry stays listed."""
    rig.adapters.process_end.outcome = "stay"                                # it does not end


def refuses(rig):
    """The system refuses the hang-up."""
    rig.adapters.process_end.outcome = PermissionError(1, "Operation not permitted")  # another user's process


def fails(rig):
    """The resume fails with words."""
    rig.cli.outcomes["resume"] = (1, "", "made-up words\n")                  # nothing listed


def silent(rig):
    """The resume answers 0 and nothing is listed."""
    rig.cli.outcomes["resume"] = (0, "", "")                                 # no entry ever shows


def copies(rig):
    """The resume lists a background row of another conversation in that folder."""
    rig.cli.outcomes["resume"] = (0, "", "", COPY)                           # a copy


def works(rig):
    """The resume lists the conversation's background row."""
    rig.cli.outcomes["resume"] = (0, "", "", BROUGHT)                        # the same conversation


CASES = [(stays, NOT_ENDED, False, True), (refuses, REFUSED, False, True), (fails, NOT_CONTINUED, True, False),
         (silent, NOTHING_LISTED, True, False), (copies, COPIED, False, False)]  # (case, lines, opens, control)


@pytest.mark.parametrize("make, said, opens, again", CASES, ids=["not-ended", "refused", "not-continued",
                                                                 "nothing-listed", "copy"])
def test_each_failure_says_its_case_on_the_card_and_in_the_answer(tmp_path, make, said, opens, again):
    # Catches: a failure said only on the page that may have moved on (or only in the answer), a card that says what
    # is not so (a copy told as brought, «nothing was changed» after a hang-up was sent), what still works missing
    # (the control again, or ↵ trying again), or a copy deleted or stopped.
    async def case():
        rig = await ready(tmp_path)                                          # S selected
        make(rig)                                                            # the case
        answer = await until_done(rig, bring(rig))                           # to its end
        c = rig.hub.state()["terminal"]["card"]                              # the pane's card
        return answer, c, rig.hub.view.selected, sent(rig), [r["key"] for r in rig.hub.state()["rows"]]
    answer, c, selected, others, keys = asyncio.run(case())
    assert answer == {"ok": False, "error": " ".join(said)}                  # the refused answer: the same words
    assert (c["kind"], c["title"], c["lines"], c["opens"]) == ("not_brought", "Not brought here", said, opens)
    assert c["control"] == (pane.BRING if again else None)                   # the control again, or none
    assert selected == KEY and set(others) <= {"resume"}                     # still selected; nothing stopped or removed
    if make is copies:                                                       # the copy
        assert "000000c1" in keys                                            # left listed as any other


@pytest.mark.parametrize("make", [works, stays, refuses, fails, copies], ids=["brought", "not-ended", "refused",
                                                                               "not-continued", "copy"])
def test_a_person_who_moved_meanwhile_keeps_their_pane(tmp_path, make):
    # Catches: a card of the bring put over the pane of the row the person went to (its live pty taken off the
    # screen), or the selection taken from them when the bring worked.
    async def case():
        rig = await ready(tmp_path)                                          # S selected
        make(rig)                                                            # the case
        original, gate = rig.adapters.process_end.hang_up, asyncio.Event()   # the fake's own; the test's hold

        async def held(pid, key):
            """The hang-up waits until the person has moved."""
            await gate.wait()                                                # held
            return await original(pid, key)                                  # then as the case says
        rig.adapters.process_end.hang_up = held                              # this case's
        task = bring(rig)                                                    # the second press
        await rig.settle()                                                   # step 1, `bringing`, the held hang-up
        await rig.table.call("select", {"session": OTHER}, PAGE_CALLER)      # the person moves on
        await rig.clock.advance(REST_BEFORE_ATTACH_MS / 1000)                # its attach rule's rest
        await rig.settle()                                                   # attached
        before = (rig.hub.state()["terminal"]["kind"], rig.hub.state()["terminal"]["session"], len(rig.ptys))
        pushes: list = []                                                    # every tree pushed from now on
        rig.hub.subscribe(pushes.append)                                     # one more page's view of it
        gate.set()                                                           # the bring goes on
        await until_done(rig, task)                                          # to its end
        t = rig.hub.state()["terminal"]                                      # their pane now
        cards = {p["terminal"]["card"]["kind"] for p in pushes if p["terminal"]["card"]}  # every card pushed since
        return before, (t["kind"], t["session"], t["alive"]), cards, len(rig.ptys), rig.hub.view.selected
    before, after, cards, ptys, selected = asyncio.run(case())
    assert before == ("attach", OTHER, 1)                                    # their row, attached
    assert after == ("attach", OTHER, True) and ptys == 1 and selected == OTHER  # their pty, as it was
    assert cards <= {"attaching"}                                            # their own loader only: no bring's card


async def not_continued(tmp_path):
    """The rig after a bring whose resume failed: the card that opens, the conversation kept."""
    rig = await ready(tmp_path)                                              # S selected
    fails(rig)                                                               # the first resume fails
    await until_done(rig, bring(rig))                                        # to its end
    assert card(rig) == "not_brought" and lines(rig) == NOT_CONTINUED        # the card that opens
    return rig                                                               # for the retry


def held_resume(rig) -> asyncio.Event:
    """The fake resume from now on waits for the returned event, then lists the conversation here."""
    original, gate = rig.cli.run_resume, asyncio.Event()                     # the fake's own; the test's hold

    async def held(line):
        """Recorded once let go."""
        await gate.wait()                                                    # until the test lets it go
        works(rig)                                                           # the same conversation, listed
        return await original(line)                                          # recorded with its line
    rig.cli.run_resume = held                                                # this case's
    return gate                                                              # set by the test


def test_trying_again_resumes_without_a_second_hang_up_and_answers_at_once(tmp_path):
    # Catches: a retry that hangs up again (the session is not there any more: a pid may be another program's), a
    # page's `select` held until the resume ends (`js/keys` holds every key until it answers), a second try run
    # beside the first (a copy), or a retry that does not bring the conversation here.
    async def case():
        rig = await not_continued(tmp_path)                                  # kept
        gate = held_resume(rig)                                              # the next resume waits
        answer = await rig.table.call("select", {"session": KEY, "open": True}, PAGE_CALLER)  # ↵ on the card
        await rig.settle()                                                   # the retry under way
        during = card(rig)                                                   # the pane meanwhile
        second = await rig.table.call("select", {"session": KEY, "open": True}, PAGE_CALLER)  # again, meanwhile
        gate.set()                                                           # the resume answers
        for _ in range(10):                                                  # step 4's reads
            await rig.clock.advance(1.0)
            await rig.settle()
        return answer, during, second, rig.adapters.process_end.asked, len(resumed(rig)), rig.hub.view.selected
    answer, during, second, asked, runs, selected = asyncio.run(case())
    assert answer["ok"] is True and answer["result"]["selected"] == KEY      # answered before the resume ended
    assert during == "bringing" and second == {"ok": False, "error": "a bring is running: wait for its end"}
    assert asked == [(PID, KEY)] and runs == 2 and selected == BG            # one hang-up in all; brought


def test_trying_again_is_the_pages_only(tmp_path):
    # Catches: a script that continues a conversation by selecting the key of a row that is no longer listed.
    async def case():
        rig = await not_continued(tmp_path)                                  # kept
        answer = await rig.table.call("select", {"session": KEY, "open": True}, CALLER)  # an outside caller
        await rig.settle()
        return answer, len(resumed(rig))
    answer, runs = asyncio.run(case())
    assert answer["ok"] is False and "no single session is named" in answer["error"] and runs == 1  # as today


def test_selecting_another_row_forgets_the_kept_conversation(tmp_path):
    # Catches: a resume run long after the person moved on, from a stale page's `select` of the old key.
    async def case():
        rig = await not_continued(tmp_path)                                  # kept
        await rig.table.call("select", {"session": OTHER}, PAGE_CALLER)      # another row
        answer = await rig.table.call("select", {"session": KEY, "open": True}, PAGE_CALLER)  # the old key again
        await rig.settle()
        return answer, len(resumed(rig))
    answer, runs = asyncio.run(case())
    assert answer["ok"] is False and runs == 1                               # not listed, nothing run

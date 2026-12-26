"""A session in which nothing was ever sent (the person's observation: «Waking it…» then «Failed»; measured on Claude
Code 2.1.335: the failed conversation had no transcript, and its resume exits 0 and fails later in Claude Code's
daemon). A wake or a bring of a conversation with no transcript, while the transcript of a listed conversation is
found, runs no resume line (and a bring sends no hang-up) and says so on the card; with its transcript the resume runs
as before; with no listed transcript found, or a list that could not be read, nothing is proved. Every expected value
is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.model import pane                                                   # the cards' words
from tests.usecases.test_recorded_rows import SID_L, UNREAD                  # the lost row's conversation; a failing list
from tests.usecases.test_wake_recorded import WOKEN_L, ready, woken          # the restarted app; a click, to its end
from tests.usecases.wake_rig import BROUGHT, DARK, S, bring, card, lines, resumed, sent  # the bring's pieces
from tests.usecases.wake_rig import ready as bring_ready                     # the interactive row selected

SID_A = "00000000-0000-4000-8000-00000000000a"                               # a conversation listed after the restart
SID_MID = "00000000-0000-4000-8000-000000000002"                             # one listed beside the bring's row
WORDS = [pane.NEVER_SENT, pane.FORGET_IT]                                    # the card's two lines
LINE = b'{"type":"user","message":{"role":"user","content":"made-up"}}\n'    # a transcript's line


async def drive(rig, done, limit: int = 200):
    """Run the loop, the fake clock and real time (a transcript is parsed in a worker thread) until `done()` holds;
    an assertion error at the bound."""
    for _ in range(limit):                                                   # bounded
        if done():                                                           # it ended
            return                                                           # as wanted
        await rig.settle()                                                   # what is pending
        await asyncio.sleep(0.01)                                            # a worker thread's parse
        await rig.clock.advance(0.5)                                         # time passes
    raise AssertionError("never ended")                                      # a failure, not a hang


async def until_done(rig, task) -> dict:
    """A command's task driven to its end; its answer."""
    await drive(rig, task.done)                                              # to its end
    return task.result()                                                     # the table's answer


def attached(rig) -> bool:
    """Whether a pty was opened on an attach line."""
    return any(p.opened and p.opened.argv[1:2] == ("attach",) for p in rig.ptys)  # the attach rule ran


def test_a_wake_of_a_conversation_never_written_runs_no_resume_and_says_so(tmp_path):
    # Catches: «Waking it…» then «could not be woken» for a session that never received a prompt (the resume line
    # run although Claude Code cannot continue it), or a card that offers a try again that would fail the same way.
    async def case():
        rig = await ready(tmp_path)                                          # L drawn asleep, A listed
        rig.transcripts_reader.write(SID_A, LINE)                            # a listed conversation's file: the reader sees
        rig.cli.outcomes["resume"] = (0, "", "", WOKEN_L)                    # were it run, it would list L
        ok, _running, run, selected, argv = await woken(rig, "0000000c", {"now": True})  # a click on L
        c = rig.hub.state()["terminal"]["card"]                              # the pane's card
        return ok, run, selected, argv, (c["kind"], c["title"], c["lines"], c["opens"])
    ok, run, selected, argv, c = asyncio.run(case())
    assert ok and run == [] and argv == []                                   # no resume line, no attach
    assert c == ("not_woken", "Not woken", WORDS, False) and selected == "0000000c"


def test_with_its_transcript_the_wake_resumes_as_before(tmp_path):
    # Catches: a conversation that has a transcript refused by the new check.
    async def case():
        rig = await ready(tmp_path)                                          # L drawn asleep
        rig.transcripts_reader.write(SID_A, LINE)                            # a listed conversation's file
        rig.transcripts_reader.write(SID_L, LINE, project="-home-user-project-9")  # and L's
        rig.cli.outcomes["resume"] = (0, "", "", WOKEN_L)                    # it lists L again
        ok, running, run, selected, _argv = await woken(rig, "0000000c", {"now": True})  # a click on L
        for _ in range(100):                                                 # its cover's parse may lag: polls, rests
            if attached(rig):                                                # the attach rule ran
                break
            await rig.sessions.poll_once()                                   # a poll of the clock's
            await rig.settle()                                               # pending work
            await asyncio.sleep(0.01)                                        # a worker thread's parse
            await rig.clock.advance(1.0)                                     # the attach rule's rest
        return ok, running, resumed(rig), rig.hub.view.selected, [p.opened.argv for p in rig.ptys if p.opened]
    ok, _running, run, selected, argv = asyncio.run(case())
    assert run == [(["claude", "--resume", SID_L, "--bg", "--name", "made-up text 0000000c", "--settings", DARK],
                    "/home/user/project-9")]
    assert ok and selected == "0000000c" and argv == [("claude", "attach", "0000000c")]


def test_with_no_listed_transcript_found_nothing_is_proved_and_the_wake_resumes(tmp_path):
    # Catches: a config folder the app cannot see (no listed conversation's file found either) read as «never
    # written»: the check would then refuse every wake.
    async def case():
        rig = await ready(tmp_path)                                          # no transcript at all
        rig.cli.outcomes["resume"] = (0, "", "", WOKEN_L)                    # it lists L again
        return await woken(rig, "0000000c", {"now": True})
    ok, _running, run, _selected, _argv = asyncio.run(case())
    assert ok and [cwd for _argv, cwd in run] == ["/home/user/project-9"]    # resumed as before


def test_a_list_that_could_not_be_read_still_proves_nothing(tmp_path):
    # Catches: the new card (or a resume) put where the list could not be read: the wake's own rule says «not known».
    async def case():
        rig = await ready(tmp_path)                                          # L drawn asleep
        rig.transcripts_reader.write(SID_A, LINE)                            # the reader sees Claude Code's folder
        rig.cli.list_error = UNREAD                                          # every read fails from now on
        ok, _running, run, _selected, _argv = await woken(rig, "0000000c", {"now": True})
        return ok, run, card(rig), lines(rig)
    ok, run, kind, said = asyncio.run(case())
    assert ok and run == [] and kind == "not_woken"                          # nothing run
    assert said == [pane.WAKE_UNKNOWN, "made-up list failure", pane.TRY_AGAIN]  # the wake's own words


def test_a_bring_of_a_conversation_never_written_sends_nothing_and_says_so(tmp_path):
    # Catches: the other terminal's session hung up for a conversation that cannot be continued here, or a resume
    # line run for it.
    async def case():
        rig = await bring_ready(tmp_path)                                    # S's interactive row selected
        rig.transcripts_reader.write(SID_MID, LINE)                          # a listed conversation's file
        rig.cli.outcomes["resume"] = (0, "", "", BROUGHT)                    # were it run, it would list S
        answer = await until_done(rig, bring(rig))                           # the card's second press, to its end
        c = rig.hub.state()["terminal"]["card"]                              # the pane's card
        return answer, (c["kind"], c["title"], c["lines"], c["opens"], c["control"]), sent(rig), \
            rig.adapters.process_end.asked
    answer, c, others, asked = asyncio.run(case())
    assert answer == {"ok": False, "error": " ".join(WORDS)}                 # refused, in the card's words
    assert c == ("not_brought", "Not brought here", WORDS, False, None)      # no control, no try again
    assert others == [] and asked == []                                      # no resume, no hang-up


def test_with_its_transcript_the_bring_runs_as_before(tmp_path):
    # Catches: a bring of a conversation that has a transcript stopped by the check.
    async def case():
        rig = await bring_ready(tmp_path)                                    # S's interactive row selected
        rig.transcripts_reader.write(SID_MID, LINE)                          # a listed conversation's file
        rig.transcripts_reader.write(S, LINE, project="-home-user-project-2")  # and S's
        rig.cli.outcomes["resume"] = (0, "", "", BROUGHT)                    # it lists S here
        answer = await until_done(rig, bring(rig))                           # to its end
        return answer, resumed(rig), rig.adapters.process_end.asked
    answer, run, asked = asyncio.run(case())
    assert answer["ok"] is True and asked == [(5151, f"sid:{S}")]            # hung up there
    assert run == [(["claude", "--resume", S, "--bg", "--settings", DARK], "/home/user/project-2")]  # continued here

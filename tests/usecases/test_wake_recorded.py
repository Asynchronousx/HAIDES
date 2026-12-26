"""The wake: a click or ↵ on a lost session's row brings it back by its conversation's id
(`claude --resume <sessionId> --bg` in its folder), the bring's steps 3 and 4 with the wake's card and words; the
selection follows the conversation and the attach rule attaches it at the next poll, as after a bring (no explicit
attach). A listed entry is never resumed. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade import launcher                                                      # a backend built without a hang-up
from ade.model import pane                                                   # the cards' words
from ade.model.settings import REST_BEFORE_ATTACH_MS                         # the attach rule's rest
from ade.usecases.commands.arrange import OUTSIDE_WAKE                    # its words
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # who calls
from tests.fakes.app import fake_adapters                                    # the fakes, before a build
from tests.usecases.rig import Rig, entry, interactive                       # the wiring; made-up entries
from tests.usecases.test_recorded_rows import A, I, KEY_I, L, SID_L, T, after, before, restarted  # lost rows
from tests.usecases.wake_rig import DARK, card, lines, resumed, sent, until_done  # the bring's own readers

OUTSIDE = Caller(Via.CONTROL, None, "a script")                              # an outside caller
WOKEN_L = entry(L, pid=6161, cwd="/home/user/project-9", sessionId=SID_L, state="blocked", status="idle",
                startedAt=T + 990)                                           # L back under its own short id
WOKEN_I = entry("000000f2", pid=6262, cwd="/home/user/project-2", sessionId=I, state="blocked", status="idle",
                startedAt=T + 995)                                           # the interactive one, in background


def hold_resume(rig) -> asyncio.Event:
    """Every resume waits until the event is set (a wake held at step 3's resume, so that it is still running)."""
    gate, resume = asyncio.Event(), rig.cli.run_resume                       # held; the fake's own
    async def held(line):
        """Recorded once let go, as the fake records it."""
        await gate.wait()                                                    # held here
        return await resume(line)                                            # then as scripted
    rig.cli.run_resume = held                                                # this rig's `claude` only
    return gate                                                              # set by the test, if ever


async def ready(tmp_path):
    """The app restarted with L and the interactive row lost (drawn), a page open."""
    rig = await restarted(tmp_path, before(), after())                       # drawn
    rig.adapters.process_end.cli = rig.cli                                   # as the bring's rig wires it
    rig.join()                                                               # a page
    return rig


async def woken(rig, key: str, args: dict) -> tuple:
    """`select key` with `args` as the page sends it, its resume held until the card was read; the answer, the card
    while it runs, then the wake to its end and the attach rule's rest; what was run, the selection and every pty's
    line."""
    gate = hold_resume(rig)                                                  # the fakes never wait by themselves
    answer = await rig.table.call("select", {"session": key, **args}, PAGE_CALLER)  # answered at once
    await rig.settle()                                                       # the wake's task: its card, its read
    running = card(rig)                                                      # the card while the wake runs
    gate.set()                                                               # the resume may go
    for _ in range(12):                                                      # the wake's reads, on the clock
        await rig.settle()
        await rig.clock.advance(0.5)
    await rig.sessions.poll_once()                                           # a poll of the clock's
    await rig.clock.advance(REST_BEFORE_ATTACH_MS / 1000)                    # the attach rule's rest
    await rig.settle()                                                       # its fresh read and the attach
    return answer["ok"], running, resumed(rig), rig.hub.view.selected, [p.opened.argv for p in rig.ptys if p.opened]


def test_a_click_on_a_lost_background_row_wakes_it_under_its_key_attached_once_by_the_rule(tmp_path):
    # Catches: a lost session that a click cannot bring back, resumed in another folder or with other settings, the
    # card left on «asleep» while it wakes, or attached twice (an explicit attach beside the rule's).
    async def case():
        rig = await ready(tmp_path)
        rig.cli.outcomes["resume"] = (0, f"backgrounded · {L}\n", "", WOKEN_L)  # the same short id, listed
        return await woken(rig, L, {"now": True})                            # a click on the row
    ok, running, lines_run, selected, argv = asyncio.run(case())
    assert ok and running == "waking"                                        # answered at once, said while it runs
    assert lines_run == [(["claude", "--resume", SID_L, "--bg", "--name", "made-up text 0000000c", "--settings", DARK],
                          "/home/user/project-9")]                           # its line, its name, its folder
    assert selected == L and argv == [("claude", "attach", L)]               # the same key, attached once


def test_enter_on_a_lost_interactive_row_wakes_it_and_the_selection_follows_its_conversation(tmp_path):
    # Catches: a plain terminal's session that cannot be brought back after a reboot, or the selection left on a
    # key nobody lists once it is listed as a background row.
    async def case():
        rig = await ready(tmp_path)
        rig.cli.outcomes["resume"] = (0, "backgrounded · 000000f2\n", "", WOKEN_I)  # a background row of it
        return await woken(rig, KEY_I, {"open": True})                       # ↵ on the row
    ok, running, lines_run, selected, argv = asyncio.run(case())
    assert ok and running == "waking"
    assert lines_run == [(["claude", "--resume", I, "--bg", "--settings", DARK], "/home/user/project-2")]
    assert selected == "000000f2" and argv == [("claude", "attach", "000000f2")]  # followed, attached once


def test_an_arrow_over_a_lost_row_wakes_nothing(tmp_path):
    # Catches: a session woken by passing over its row (a process started that nobody asked for).
    async def case():
        rig = await ready(tmp_path)
        ok, running, lines_run, selected, argv = await woken(rig, L, {})     # an arrow
        return ok, running, lines_run, sent(rig), argv
    assert asyncio.run(case()) == (True, "asleep", [], [], [])


def test_a_resume_that_fails_gives_the_failure_card_and_enter_tries_again(tmp_path):
    # Catches: a failed wake said in a bring's words («the other terminal»), lost in silence, or that cannot be
    # tried again.
    async def case():
        rig = await ready(tmp_path)
        rig.cli.outcomes["resume"] = (1, "", "made-up: no conversation found\n")  # it fails, with words
        first = await woken(rig, L, {"now": True})                           # a click
        failed = (card(rig), lines(rig), rig.hub.state()["terminal"]["card"]["title"])
        rig.cli.outcomes["resume"] = (0, f"backgrounded · {L}\n", "", WOKEN_L)  # now it works
        again = await woken(rig, L, {"open": True})                          # ↵ tries again
        return first, failed, again
    first, failed, again = asyncio.run(case())
    assert first[1] == "waking" and first[4] == []                           # nothing attached
    assert failed == ("not_woken", [pane.WAKE_FAILED, "made-up: no conversation found", pane.TRY_AGAIN], "Not woken")
    assert len(again[2]) == 2 and again[3] == L and again[4] == [("claude", "attach", L)]  # resumed again, attached


def test_a_conversation_listed_meanwhile_is_followed_with_no_resume(tmp_path):
    # Catches: a resume of an entry that is listed (it starts a copy), whatever kind of row lists it.
    async def case(listed: dict, key: str, args: dict, folder: str):
        rig = await restarted(tmp_path / folder, before(), after())          # drawn
        rig.join()
        rig.cli.entries = after() + [listed]                                 # listed meanwhile, not yet read
        ok, running, lines_run, selected, argv = await woken(rig, key, args)
        return lines_run, selected
    async def body():
        plain = await case(interactive(pid=7777, cwd="/home/user/project-9", sessionId=SID_L), L, {"now": True}, "p")
        moved = await case(entry("000000f1", cwd="/home/user/project-9", sessionId=SID_L), L, {"open": True}, "m")
        return plain, moved
    plain, moved = asyncio.run(body())
    assert plain == ([], f"sid:{SID_L}") and moved == ([], "000000f1")      # followed; nothing resumed


def test_a_second_wake_or_a_bring_meanwhile_is_refused(tmp_path):
    # Catches: two resumes of one conversation (two processes on one conversation), or a bring that runs while a
    # wake runs.
    async def case():
        rig = await ready(tmp_path)
        hold_resume(rig)                                                     # the first wake stays at its resume
        first = await rig.table.call("select", {"session": L, "now": True}, PAGE_CALLER)  # the wake starts
        await rig.settle()                                                   # it reads, then waits at the resume
        second = await rig.table.call("select", {"session": KEY_I, "now": True}, PAGE_CALLER)  # another wake
        bring = await rig.table.call("bring", {"session": A}, PAGE_CALLER)   # a bring meanwhile (any listed row)
        return first["ok"], second, bring, rig.adapters.process_end.asked
    first, second, bring, asked = asyncio.run(case())
    running = {"ok": False, "error": "a bring is running: wait for its end"}  # the existing refusal (`wake.RUNNING`)
    assert first is True and second == running and bring == running and asked == []  # refused, nothing sent


def test_an_outside_callers_open_of_a_lost_row_is_refused(tmp_path):
    # Catches: any session that can run `ade` starting a resumed process past the cap.
    async def case():
        rig = await ready(tmp_path)
        answers = [await rig.table.call("select", {"session": L, **args}, OUTSIDE) for args in ({"open": True},
                                                                                                {"now": True})]
        return answers, sent(rig), rig.hub.view.selected
    answers, ran, selected = asyncio.run(case())
    words = OUTSIDE_WAKE
    assert answers == [{"ok": False, "error": words}] * 2 and ran == [] and selected is None


def test_a_click_from_a_row_with_a_live_pty_closes_it_first(tmp_path):
    # Catches: the old session's terminal left under the woken row (the `waking` card never shown).
    async def case():
        rig = await ready(tmp_path)
        await rig.table.call("select", {"session": A, "open": True}, PAGE_CALLER)  # A attached, live
        live = rig.pty                                                       # its pty
        hold_resume(rig)                                                     # the wake stays at its resume
        await rig.table.call("select", {"session": L, "now": True}, PAGE_CALLER)  # a click on L
        await rig.settle()
        return live.closed, card(rig), rig.terminal.kind
    assert asyncio.run(case()) == (True, "waking", None)


def test_with_no_wake_the_open_of_a_lost_row_is_refused_in_words(tmp_path):
    # Catches: a click on a lost row that silently does nothing on a backend built without the hang-up adapter (no
    # `Wake`: `launcher.build`), or one that runs a resume anyway.
    async def case():
        one = Rig(tmp_path / "1", before())                                  # the first start
        await one.sessions.load_record()
        await one.sessions.poll_once()                                       # everything open, written
        adapters = fake_adapters(tmp_path / "2")                             # the app started again …
        adapters.cli.entries, adapters.process_end = after(), None           # … with no hang-up adapter
        adapters.record.record = one.adapters.record.record                  # the same file
        backend = launcher.build(adapters)                                   # no `Wake` then
        await backend.sessions.load_record()
        await backend.sessions.poll_once()                                   # L drawn
        answer = await backend.table.call("select", {"session": L, "now": True}, PAGE_CALLER)  # a click
        return answer, backend.hub.state()["terminal"]["card"]["kind"], [n for n, _ in adapters.cli.calls]
    answer, shown, ran = asyncio.run(case())
    assert answer == {"ok": False, "error": "select: this backend cannot wake a session that is asleep: nothing was done"}
    assert shown == "asleep" and "resume" not in ran                         # selected, its card; nothing run

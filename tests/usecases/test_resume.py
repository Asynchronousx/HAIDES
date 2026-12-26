"""A pick in the new-session panel's past conversations (`resume`), over the fakes: one resume line with that id in
that folder, then the new row made the app's own, selected and attached at once; a hidden one's pick is exactly the
history's restore; a conversation a row holds is refused with nothing run; a resume whose row never shows says so in
words; a person who selected another row meanwhile keeps it. Every expected value is written out here.
"""
import asyncio                                                               # the use cases are async

from ade.model.own import claimed                                            # the real claim rule
from ade.usecases.commands.table import PAGE_CALLER                          # the panel's caller
from tests.usecases.resume_rig import HID, NEW, RUN, folder_rig, resumed     # the folder's case
from tests.usecases.rig import entry                                         # a made-up entry
from tests.usecases.wake_rig import DARK                                     # the inline settings of a dark palette

KEY = "00000a08"                                                             # `NEW`'s row once resumed


async def ready(tmp_path, claim=None):
    """The folder's rig with a page open and the settings loaded (the palette's kind decides `--settings`)."""
    rig, folder = await folder_rig(tmp_path, claim)                          # the transcripts, the rows
    rig.settings.load()                                                      # the defaults, pushed
    rig.join()                                                               # a page shows the pane
    return rig, folder                                                       # for the case


async def to_end(rig, call) -> dict:
    """Run a command to its end, the fake clock advanced for its bounded reads; its answer."""
    task = asyncio.ensure_future(call)                                       # in a task of its own
    for _ in range(200):                                                     # bounded
        await rig.settle()                                                   # what it started
        if task.done():                                                      # answered
            return task.result()                                             # the table's answer
        await asyncio.sleep(0.01)                                            # a transcript is parsed in a worker thread
        await rig.clock.advance(0.5)                                         # time passes
    raise AssertionError("the command never ended")                          # a failure, not a hang


def resume(rig, session_id: str, folder: str):
    """`resume` as the panel sends it on ↵ or a press on a row."""
    return rig.table.call("resume", {"session_id": session_id, "folder": folder}, PAGE_CALLER)  # the coroutine


def test_a_pick_runs_one_resume_line_and_the_new_row_is_own_selected_and_attached(tmp_path):
    # Catches: a resume in another folder or of another id, two lines, the new row left outside the app (not own:
    # never drawn), or picked and then neither selected nor attached (the launch's steps not taken).
    async def case():
        rig, folder = await ready(tmp_path, claimed)                         # the real rule: a listed row is not own
        rig.cli.outcomes["resume"] = (0, "", "", entry(KEY, cwd=folder, sessionId=NEW, state="blocked"))  # listed
        answer = await to_end(rig, resume(rig, NEW, folder))                 # the pick
        row = next((r for r in rig.sessions.shown_rows() if r.key == KEY), None)  # as drawn: own rows only
        return (answer, resumed(rig), folder, row is not None and rig.sessions.record.owns(row), rig.hub.view.selected,
                [p.opened.argv for p in rig.ptys if p.opened])
    answer, run, folder, own, selected, argv = asyncio.run(case())
    assert answer["ok"] is True and answer["result"]["key"] == KEY and answer["result"]["selected"] is True
    assert run == [(["claude", "--resume", NEW, "--bg", "--settings", DARK], folder)]  # one line, that id, that folder
    assert own is True and selected == KEY and argv == [("claude", "attach", KEY)]  # own, selected, attached once


def test_a_hidden_ones_pick_is_the_historys_restore(tmp_path):
    # Catches: a second path to one conversation (a resume of a hidden entry beside the history's restore, which
    # would leave it hidden while it runs, or wake it twice).
    async def run(folder_name: str, command: str):
        rig, folder = await ready(tmp_path / folder_name)
        gate, original = asyncio.Event(), rig.cli.run_resume                 # the resume held; the fake's own
        async def held(line):
            """The resume, once the test has looked."""
            await gate.wait()                                                # held here
            return await original(line)                                      # then as scripted
        rig.cli.run_resume = held                                            # this rig's `claude` only
        rig.cli.outcomes["resume"] = (0, "", "", entry("00000a02", cwd=folder, sessionId=HID, state="blocked"))
        task = asyncio.ensure_future(resume(rig, HID, folder) if command == "resume" else
                                     rig.table.call("restore", {"session_id": HID}, PAGE_CALLER))  # pick, or ↵
        await rig.settle()                                                   # the steps before the resume
        early = (task.done(), rig.hub.view.selected, (rig.hub.state()["terminal"]["card"] or {}).get("kind"))
        gate.set()                                                           # the resume goes
        answer = await to_end(rig, task)                                     # answered
        for _ in range(100):                                                 # the wake's reads, on the clock, bounded
            await rig.settle()
            await asyncio.sleep(0.02)                                        # a transcript is parsed in a worker thread
            await rig.clock.advance(0.5)
            if rig.sessions.record.entry(HID).state != "lost":               # the wake listed it
                break                                                        # done
        state = rig.sessions.record.entry(HID).state                         # no longer hidden, nor asleep
        return answer["ok"], resumed(rig), rig.hub.view.selected, state, early
    picked = asyncio.run(run("p", "resume"))
    restored = asyncio.run(run("r", "restore"))
    assert picked[0] is True and restored[0] is True                         # both answered
    assert picked[4] == restored[4] == (True, "00000a02", "waking")          # answered at once, selected asleep, waking
    assert picked[2:4] == restored[2:4] == ("00000a02", "open")              # the same row, selected, open again
    assert [argv for argv, _cwd in picked[1]] == [argv for argv, _cwd in restored[1]] == [
        ["claude", "--resume", HID, "--bg", "--name", "made-up label", "--settings", DARK]]  # one line, the wake's


def test_a_conversation_a_row_holds_is_refused_and_nothing_runs(tmp_path):
    # Catches: a resume of a listed conversation (Claude Code would start a copy of it).
    async def case():
        rig, folder = await ready(tmp_path)
        return await resume(rig, RUN, folder), resumed(rig)
    answer, run = asyncio.run(case())
    assert answer == {"ok": False, "error": f"resume: {RUN} is in the list now: its row opens it; nothing was resumed"}
    assert run == []


def test_a_resume_whose_row_never_shows_says_so_in_words(tmp_path):
    # Catches: a pick that ends in silence, or says «resumed» when no row of it was ever listed.
    async def case():
        rig, folder = await ready(tmp_path)
        rig.cli.outcomes["resume"] = (0, "", "")                             # nothing is listed after it
        before = rig.hub.view.selected                                       # what was selected
        answer = await to_end(rig, resume(rig, NEW, folder))                 # the reads, bounded
        return answer, folder, before, rig.hub.view.selected, len(resumed(rig))
    answer, folder, before, after, lines = asyncio.run(case())
    assert answer == {"ok": False, "error": f"not resumed: no session of it is listed in {folder}"}
    assert before == after and lines == 1                                    # nothing moved; one line was run


def test_a_person_who_selected_another_row_meanwhile_keeps_it(tmp_path):
    # Catches: the selection taken from a person who moved on while the resume ran.
    async def case():
        rig, folder = await ready(tmp_path)
        gate, original = asyncio.Event(), rig.cli.run_resume                 # held; the fake's own
        async def held(line):
            """The resume, once the person moved."""
            await gate.wait()                                                # held here
            return await original(line)                                      # then as scripted
        rig.cli.run_resume = held                                            # this rig's `claude` only
        rig.cli.outcomes["resume"] = (0, "", "", entry(KEY, cwd=folder, sessionId=NEW, state="blocked"))
        task = asyncio.ensure_future(resume(rig, NEW, folder))               # the pick
        await rig.settle()                                                   # it waits at the resume
        await rig.table.call("select", {"session": "00000001"}, PAGE_CALLER)  # an arrow onto another row
        gate.set()                                                           # the resume goes
        answer = await to_end(rig, task)                                     # to its end
        return answer, rig.hub.view.selected
    answer, selected = asyncio.run(case())
    assert answer["ok"] is True and answer["result"]["selected"] is False and selected == "00000001"

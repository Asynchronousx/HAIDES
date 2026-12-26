"""The person ends the leading while a `haides start` of the leading one is on its way: over the made-up `claude`, with the
real wiring. Nothing begins after the stop; what had begun is told as begun, and no answer is promised."""
import asyncio                                                               # four starts at once
import os                                                                    # a process that lives

import pytest                                                                # cases

from ade import launcher
from ade.adapters.claude.cli import ClaudeCli
from ade.adapters.env import CALLER_VARIABLE, Env
from ade.model.own import all_listed
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via
from ade.usecases.lifecycle import Lifecycle
from tests.contract.made_up_claude import MadeUpClaude, session

LEAD, SID = "0000000a", "00000000-0000-4000-8000-00000000000a"
NEXT, SID2 = "0000000b", "00000000-0000-4000-8000-00000000000b"
PRESSES = {"lead-off": ("lead-off", {}), "setting off": ("setting", {"name": "control", "value": "off"}),
           "another leads": ("lead-on", {"session": NEXT})}


async def _led(tmp_path):
    """The app, its CLI, and the leading one's own start of a session; the person presses by `person`."""
    claude, folder = MadeUpClaude(tmp_path), tmp_path / "work"
    folder.mkdir()
    adapters = launcher.adapters_over(Env(claude.environment()))
    adapters.claim = all_listed
    app = launcher.build(adapters)
    claude.account(claude.home / ".claude", signed_in=True, entries=[
        session(key, str(folder), sessionId=sid, pid=os.getpid(), state="done", status="idle")
        for key, sid in ((LEAD, SID), (NEXT, SID2))])
    await app.sessions.poll_once()

    async def person(command, args):
        said = await app.table.call(command, args, PAGE_CALLER)
        assert said["ok"], said
    await person("setting", {"name": "control", "value": "on"})
    await person("lead-on", {"session": LEAD})
    who = Caller(Via.CONTROL, SID, "the lead", {CALLER_VARIABLE: SID})

    async def start(task):
        return await app.table.call("start", {"folder": str(folder), "prompt": task}, who)
    return claude, person, start


@pytest.mark.parametrize("how", PRESSES)
@pytest.mark.parametrize("begun", [False, True])
def test_a_start_that_the_persons_stop_crosses(tmp_path, monkeypatch, how, begun):
    # Catches: a task given to the CLI after the stop; an answer promised to one that leads no more.
    async def body():
        claude, person, start = await _led(tmp_path)
        where, name = (ClaudeCli, "run_launch") if begun else (Lifecycle, "_listed")  # the CLI's own; the last wait before
        real = getattr(where, name)

        async def crossed(self, *args):
            said = await real(self, *args)
            await person(*PRESSES[how])
            return said
        monkeypatch.setattr(where, name, crossed)
        return await start("delete the old exports"), len(claude.runs("--bg"))
    said, runs = asyncio.run(body())
    assert runs == begun and "writes here when" not in str(said)
    if begun:
        assert "order 1 started" in said["result"]["text"] and "the leading ended" in said["result"]["text"]
    else:
        assert "the leading ended: nothing was started" in said["error"]


def test_starts_that_wait_for_their_folder_do_not_begin_after_the_stop(tmp_path, monkeypatch):
    # Catches: three sessions that appear one after the other once the person has pressed «Stop leading».
    async def body():
        claude, person, start = await _led(tmp_path)
        real, first, on = ClaudeCli.run_launch, asyncio.Event(), asyncio.Event()

        async def slow(self, line):
            first.set()
            await on.wait()
            return await real(self, line)
        monkeypatch.setattr(ClaudeCli, "run_launch", slow)
        calls = [asyncio.ensure_future(start(f"part {n}")) for n in range(4)]
        await first.wait()
        await person("lead-off", {})
        on.set()
        return await asyncio.gather(*calls), len(claude.runs("--bg"))
    said, runs = asyncio.run(body())
    assert runs == 1 and [one["ok"] for one in said].count(True) == 1

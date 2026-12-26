"""starts by the leading one over the made-up `claude`: two at once in one folder, and one while the person begins a
session of their own in the same folder from a terminal: does the leading one hear which session it made, does an order stand for it?"""
import asyncio
import os

import pytest

from ade import launcher
from ade.adapters.claude.cli import ClaudeCli
from ade.adapters.env import Env
from ade.model.own import all_listed
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via
from tests.contract.made_up_claude import MadeUpClaude, session

LEAD, SID = "0000000a", "00000000-0000-4000-8000-00000000000a"


@pytest.mark.parametrize("how", ["two at once", "the person begins one in that folder too", "alone"])
def test_starts(tmp_path, monkeypatch, how):
    async def body():
        claude, folder = MadeUpClaude(tmp_path), tmp_path / "work"
        config = claude.home / ".claude"
        folder.mkdir()
        adapters = launcher.adapters_over(Env(claude.environment()))
        adapters.claim = all_listed
        backend = launcher.build(adapters)
        claude.account(config, signed_in=True, entries=[
            session(LEAD, str(folder), sessionId=SID, pid=os.getpid(), state="done", status="idle")])
        await backend.sessions.poll_once()
        for name, args in (("setting", {"name": "control", "value": "on"}), ("lead-on", {"session": LEAD})):
            assert (await backend.table.call(name, args, PAGE_CALLER))["ok"]
        launch = ClaudeCli.run_launch

        async def with_another(self, line):
            said = await launch(self, line)
            if how.startswith("the person"):
                now = claude.state(config)["entries"]
                claude.account(config, entries=[*now, session("000000ee", str(folder), started=9, pid=os.getpid())])
            return said
        monkeypatch.setattr(ClaudeCli, "run_launch", with_another)
        caller = Caller(Via.CONTROL, SID, "the lead", {"CLAUDE_CODE_SESSION_ID": SID})

        async def one(n):
            return await backend.table.call("start", {"folder": str(folder), "prompt": f"part {n} of the work"}, caller)
        said = await asyncio.gather(*(one(n) for n in range(2 if how == "two at once" else 1)))
        await backend.sessions.poll_once()
        prompts = [run["argv"][-1][-22:] for run in claude.runs("--bg")]
        return said, prompts, backend.hub.state()["lead"], [(r["key"], r["name"]) for r in backend.hub.state()["rows"]]
    said, prompts, lead, rows = asyncio.run(body())
    print(f"\n{how}:")
    for one in said:
        print("   the leading one reads:", str(one.get("error") or one.get("result"))[:430])
    print("   given to `claude`:", prompts, "\n   the menu's orders:", lead["given"], "\n   rows:", rows)
    if how.startswith("the person"):                                         # that CLI kept no record of either
        assert "cannot tell which one has your task" in said[0]["error"] and "haides read" in said[0]["error"]
    else:
        assert len(lead["given"]) == len(said) and all(one["ok"] for one in said)

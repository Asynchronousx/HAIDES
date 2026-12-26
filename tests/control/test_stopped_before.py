"""a session its person stopped in the last run of HAIDES (the app was closed and opened since), and one
stopped outside it: does an order wake it? Whole app over a made-up CLI; and the served backend over Claude Code's list."""
import asyncio
import json
import tempfile
from pathlib import Path

import pytest

from ade.usecases import typing_rule
from tests.control.test_wakes import LEAD, OTHER, case, leads
from tests.control.whole import Whole, until


@pytest.mark.parametrize("line", ["tell", "restart"])
def test_stopped_in_the_last_run_of_the_app(line):
    async def first(folder):
        async with Whole(folder) as app:
            lead, other = await app.session("plan"), await app.session("wait")
            await app.does("stop", session=other)
            await until(lambda: app.row(other).pid is None)
            await asyncio.sleep(0.5)
            return lead, other, app.own(other)

    async def second(folder, lead, other, own):
        async with Whole(folder) as app:
            await until(lambda: app.row(other) is not None and app.row(lead) is not None)
            state = app.row(other).state, app.row(other).pid, app.row(other).recorded
            shown = next(r for r in app.backend.hub.state()["rows"] if r["key"] == other)
            await app.does("select", session=lead, open=True)
            await until(lambda: app.row(lead).pid is not None)
            await asyncio.sleep(1.0)
            await app.does("setting", name="control", value="on")
            await app.does("lead-on", session=lead)
            said = await app.haides(f"{line} {other}", by=lead, given="a task" if line == "tell" else None)
            await asyncio.sleep(9)
            raw = (app.home / ".talker" / f"{own}.jsonl").read_text()
            return state, shown.get("words"), said, app.row(other).pid, [json.loads(o)["text"][-20:] for o in raw.splitlines() if '"asked"' in o]
    with tempfile.TemporaryDirectory(prefix="hr", ignore_cleanup_errors=True) as folder:
        lead, other, own = asyncio.run(first(Path(folder)))
        state, words, said, pid, asked = asyncio.run(second(Path(folder), lead, other, own))
    print(f"\nafter the next start the row is {state} «{words}» · {line} by the leading one → {said[0]} {said[1][-160:]!r}\n   runs: {pid is not None} · prompts {asked}")
    assert pid is None and len(asked) == 1


@pytest.mark.parametrize("state", ["stopped", "done"])
def test_a_claude_code_session_that_does_not_run(tmp_path, state):
    async def body(rig):
        await leads(rig)
        rig.entry(OTHER, state=state, pid=None, status=None)                 # stopped by `claude stop`, or before this run
        await rig.b.sessions.poll_once()
        before = len(rig.opened())
        said = await rig.session(LEAD, "tell", session=OTHER, text="a task")
        await asyncio.sleep(0.3)
        return said, rig.opened()[before:]
    said, opened = case(tmp_path, body)
    print(f"\nClaude Code lists it as {state!r}, no process · tell → {said.get('error') or said.get('result')} · ptys: {opened}")
    assert opened == [] or state == "done"                                   # one that fell asleep by itself may be woken

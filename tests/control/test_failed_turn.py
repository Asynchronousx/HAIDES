"""docs/sessions.md: «one whose last turn failed get nothing». A CLI that tells a failed turn in its record alone and
says `idle` for it, as OpenCode does (`cut = { type = "idle", outcome = ["failed", …] }`, ade/clis/opencode.toml): an order to it;
and what its row and the notice say of the failed turn."""
import asyncio
import tempfile
from pathlib import Path

from tests.contract import test_lead_whole
from tests.control.whole import Whole, until


def test_an_order_after_a_failed_turn(monkeypatch):
    monkeypatch.setattr(test_lead_whole, "PROGRAM", Path(__file__).with_name("talker_that_ends.py"))
    file = test_lead_whole.FILE
    assert "\n[answer]" in file
    monkeypatch.setattr(test_lead_whole, "FILE", file.replace("[answer]\n", '[answer]\ncut = { type = "cut" }\n', 1))

    async def go(folder):
        async with Whole(folder) as app:
            lead, other = await app.session("plan"), await app.session("wait")
            await app.does("setting", name="control", value="on")
            await app.does("lead-on", session=lead)
            await app.does("select", session=other, open=True)
            await asyncio.sleep(0.5)
            await app.types(other, "this one breaks\r")
            await until(lambda: ("cut", "") in app.record(other))
            await app.does("select", session=lead, open=True)
            await asyncio.sleep(1.5)
            row = next(r for r in app.backend.hub.state()["rows"] if r["key"] == other)
            shown = {k: row[k] for k in ("state", "words", "tone")}
            events = [(e["kind"], e["title"]) for e in app.backend.hub.state().get("events") or []]
            await asyncio.sleep(5)
            said = await app.haides(f"tell {other}", by=lead, given="go on")
            await asyncio.sleep(2)
            return shown, events, said[1].splitlines()[0][:160], [t[-20:] for t in app.asked(other)], app.lead and app.lead["given"]
    with tempfile.TemporaryDirectory(prefix="hr", ignore_cleanup_errors=True) as folder:
        shown, events, said, asked, given = asyncio.run(go(Path(folder)))
    print(f"\nafter the failed turn: {shown} · notices {events}\n   tell → {said!r}\n   prompts it got: {asked}\n   {given}")
    assert len(asked) == 2 and [one["state"] for one in given] == ["waits"]

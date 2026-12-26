"""A start of the session that leads gives work as an order does: where the CLI asks no permission, the person is asked
before it as well. The whole app, with the real program `haides` and a made-up CLI that never asks, as Pi."""
import asyncio                                                               # the app is one loop
import tempfile                                                              # short names: there are sockets in them
from pathlib import Path

import tests.contract.test_lead_whole as base                                # the made-up CLI's file
from tests.control.whole import Whole, until


def test_a_start_on_a_cli_that_asks_no_permission_waits_for_the_persons_yes(monkeypatch):
    # Catches: a shell command run in a new session with nobody asked, while an order to the same one would wait.
    monkeypatch.setattr(base, "FILE", base.FILE + "approvals = false\n")

    async def case(folder):
        async with Whole(folder) as app:
            lead = await app.session("plan")
            await app.does("setting", name="control", value="on")
            await app.does("lead-on", session=lead)
            line, rows = f"start --folder {app.work} --prompt 'write it'", len(app.backend.sessions.rows())
            refused, needs = await app.haides(line, by=lead), app.lead["needs"]
            assert len(app.backend.sessions.rows()) == rows and needs == {"kind": "no_prompts", "session": lead}
            await app.does("lead-yes", **needs)
            await until(lambda: any("Run it again: `haides start`" in one for one in app.asked(lead)), 20)
            return refused, await app.haides(line, by=lead), app.lead["given"]
    with tempfile.TemporaryDirectory(prefix="hl", ignore_cleanup_errors=True) as folder:
        refused, began, given = asyncio.run(case(Path(folder)))
    assert refused[0] and "the person is asked first" in refused[1]
    assert began[0] == 0 and "started" in began[1] and len(given) == 1

"""the leading one stops, restarts or hides the very session its person is typing into, a moment after a key."""
import asyncio
import tempfile
from pathlib import Path

import pytest

from tests.control.whole import Whole, until


@pytest.mark.parametrize("verb", ["stop", "hide"])
def test_the_session_in_front_goes_under_the_persons_keys(verb):
    async def go(folder):
        async with Whole(folder) as app:
            lead, other = await app.session("plan"), await app.session("wait")
            await app.does("setting", name="control", value="on")
            await app.does("lead-on", session=lead)
            await app.does("select", session=other, open=True)
            await asyncio.sleep(0.6)
            await app.types(other, "a long thought that is not sent yet")
            await asyncio.sleep(0.2)
            said = await app.haides(f"{verb} {other}", by=lead)
            await asyncio.sleep(1.0)
            row = app.row(other)
            pane = app.backend.hub.state()["terminal"]
            await app.types(other, " and its end\r")
            await asyncio.sleep(1.0)
            return said, row and row.pid is not None, {k: pane.get(k) for k in ("kind", "alive", "session")}, pane.get("card"), app.asked(other)
    with tempfile.TemporaryDirectory(prefix="hr", ignore_cleanup_errors=True) as folder:
        said, runs, pane, card, asked = asyncio.run(go(Path(folder)))
    print(f"\n{verb} by the leading one 0.2 s after a key there → {said[0]} {said[1][-110:]!r}\n   still runs: {runs} · pane {pane} · card {card and card.get('title')} · prompts it got: {asked}")
    assert said[0] == 1 and runs and asked[-1] == "a long thought that is not sent yet and its end"

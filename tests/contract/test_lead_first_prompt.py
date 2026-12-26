"""An order to a session that was begun with no prompt, as a newcomer begins one: it is that session's first. The whole app,
with a made-up CLI in real terminals."""
import asyncio                                                               # the app is one loop
import tempfile                                                              # short names: there are sockets in them
from pathlib import Path

from tests.control.whole import Whole, until


def test_an_order_is_the_first_prompt_of_a_session_that_had_none():
    # Catches: «waits», for good, at the likeliest first order of all.
    async def case(folder):
        async with Whole(folder) as app:
            lead = await app.session("plan")
            started = await app.does("start", folder=str(app.work), source="talker")
            await app.does("setting", name="control", value="on")
            await app.does("lead-on", session=lead)
            await app.haides(f"tell {started['key']}", by=lead, given="write it")
            await until(lambda: app.lead["given"][0]["state"] in ("answered", "read"), 20)
            return app.asked(started["key"])
    with tempfile.TemporaryDirectory(prefix="hl", ignore_cleanup_errors=True) as folder:
        asked = asyncio.run(case(Path(folder)))
    assert len(asked) == 1 and asked[0].endswith("write it")

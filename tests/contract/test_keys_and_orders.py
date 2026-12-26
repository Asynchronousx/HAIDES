"""An order for a session at rest in which a person has pressed one key: through the whole backend, with a made-up CLI in real
terminals. A key that types nothing holds it up for no longer than the person's last key does; words that stand there do
until they are gone.
"""
import asyncio                                                               # the app is one loop
import tempfile                                                              # short names: there are sockets in them
from pathlib import Path                                                     # the folder

import pytest                                                                # the table

from ade.model.source import own_row                                         # a row as its source knows it
from tests.contract.test_lead_whole import App                               # the whole app
from tests.usecases.held_rig import until                                    # a wait with an end

ORDER = "a task"


async def pressed(app: App, key: str, keys: str) -> None:
    """The person's keys in the terminal of a session."""
    row = next(one for one in app.backend.sessions.rows() if one.key == key)
    (await app.backend.sources.of(key).view(own_row(row))).feed_pty(keys.encode())


@pytest.mark.parametrize("keys, more, taken", [
    ("\x1b[5~", "", True), ("\x1b", "", True), ("\x1b[C", "", True), ("\x1b[<64;10;10M", "", True),  # nothing is typed
    ("\x1b[A", "\x1b[B", False), ("half a thought", "\x7f" * 14, False),     # an older prompt; words: taken away again
], ids=["Page Up", "Escape", "an arrow", "the wheel", "the last prompt back", "words"])
def test_an_order_after_one_key(keys, more, taken):
    # Catches: a page turned, or an Escape, after which no order arrives any more and nobody is told; or an order that is
    # typed behind the words of an older prompt.
    async def case(folder: Path) -> tuple:
        async with App(folder) as app:
            lead, other = await app.session("plan"), await app.session("wait")
            await app.does("setting", name="control", value="on")
            await app.does("lead-on", session=lead)
            await pressed(app, other, keys)
            await app.backend.lead.desk.give(other, ORDER)
            there = lambda: any(kind == "asked" and ORDER in text for kind, text in app.record(other))
            for _ in range(70):                                              # seven seconds: more than the quiet period
                if there():
                    break
                await asyncio.sleep(0.1)
            at_once = there()
            if more:
                await pressed(app, other, more)
            await until(there, 15)
            return at_once
    with tempfile.TemporaryDirectory(prefix="hk", ignore_cleanup_errors=True) as folder:
        assert asyncio.run(case(Path(folder))) is taken

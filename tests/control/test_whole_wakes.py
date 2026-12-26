"""a session that its person stopped, the leading one, and the real `haides`: the whole chain up to a typed
order, with real terminals and a made-up CLI."""
import asyncio
import tempfile
from pathlib import Path

import pytest

from tests.control.whole import Whole, until


def run(body):
    with tempfile.TemporaryDirectory(prefix="hr", ignore_cleanup_errors=True) as folder:
        async def go():
            async with Whole(Path(folder)) as app:
                return await body(app)
        return asyncio.run(go())


@pytest.mark.parametrize("line", ["select {key} --open true", "select {key} --now true"])
def test_an_order_reaches_a_session_that_its_person_stopped(line):
    async def body(app):
        lead, other = await app.session("plan"), await app.session("wait")
        await app.does("setting", name="control", value="on")
        await app.does("lead-on", session=lead)
        await app.does("stop", session=other)
        await until(lambda: app.row(other).pid is None)
        first = await app.haides(f"tell {other}", by=lead, given="write a file")
        await asyncio.sleep(1.0)
        before = list(app.asked(other))
        shown = await app.haides(line.format(key=other), by=lead)
        await asyncio.sleep(2.0)
        awake = app.row(other).pid is not None
        second = await app.haides(f"tell {other}", by=lead, given="write a file")
        await asyncio.sleep(9.0)
        return first, before, shown, awake, second, app.asked(other), app.lead
    first, before, shown, awake, second, after, lead = run(body)
    print(f"\n1. tell (stopped by its person): {first}\n2. `haides {line}`: {shown[0]} {shown[1][:90]!r} · runs again: {awake}"
          f"\n3. tell again: {second}\n4. typed into it: {after[len(before):]}\n   the menu: {lead and lead['given']}")
    assert not awake and after == before

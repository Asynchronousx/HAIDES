"""Which of several sessions that began at one moment has the lead's task, by what their CLI's record says."""
import asyncio                                                               # the looks
from types import SimpleNamespace                                            # a source and the rows, nothing else

import pytest                                                                # cases

from ade.usecases import which_started as module                             # under test
from tests.usecases.lead_rig import asked, row                               # a session; a record with a prompt

TASK, ONE, TWO = "HAIDES: the task", "0000000a", "0000000b"


@pytest.mark.parametrize("prompts, found", [
    ({ONE: "something else", TWO: TASK}, TWO), ({ONE: TASK, TWO: None}, ONE), ({ONE: TASK, TWO: TASK}, None),
    ({ONE: "something else", TWO: None}, None)])
def test_the_one_whose_record_has_the_task(monkeypatch, prompts, found):
    # Catches: the person's own session, begun in that folder at that moment, taken for the lead's and given orders.
    monkeypatch.setattr(module, "WAIT_S", 0)

    async def read(own, _mark):
        return None if prompts[own.key] is None else asked(prompts[own.key])
    sessions = SimpleNamespace(shown_rows=lambda: [row(ONE), row(TWO), row("0000000c")])
    sources = SimpleNamespace(of=lambda _key: SimpleNamespace(turns=SimpleNamespace(read=read)))
    assert asyncio.run(module.which_started((ONE, TWO), TASK, sessions, sources)) == found

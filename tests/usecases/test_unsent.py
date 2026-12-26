"""Words that a person typed in a session's terminal and did not send (`usecases/unsent`): a move to another account asks
before they go."""
from __future__ import annotations

from contextlib import asynccontextmanager

import pytest

from ade.usecases.hands import Hands
from ade.usecases.unseen import NotOpened
from ade.usecases.unsent import Unsent
from tests.fakes.clock import FakeClock
from tests.usecases.carry_rig import on_a_loop
from tests.usecases.test_carry_same import HERE, THERE, begun, one_of_it, refused


class Line:
    """Stands for `Unseen`, and for what its CLI's line is read by: `says` is what stands on it."""

    def __init__(self, says):
        """Nobody has looked."""
        self.says, self.looks = says, 0

    @asynccontextmanager
    async def on(self, _source, _row, _size, _line):
        """A look, or a terminal that does not open."""
        self.looks += 1
        if self.says == "no terminal":
            raise NotOpened("no terminal")
        yield None, lambda: b"a screen"

    def unsent(self, _screen):
        """As told."""
        return self.says


async def typed(tmp_path, says, *keys):
    """A session in whose terminal a person pressed these."""
    rig = await begun(tmp_path)
    hands, line = Hands(FakeClock(), lambda _key: None), Line(says)
    for data in keys:
        hands.typed(HERE, data)
    rig.one.turns = line
    rig.backend.unsent.__init__(hands, line, rig.backend.sources, lambda _key: (80, 24))
    return rig, line


@pytest.mark.parametrize("says", (True, None, "no terminal"), ids=str)
@on_a_loop
async def test_a_move_asks_before_words_go(tmp_path, says):
    """They stand there, or nobody can tell: said with nothing stopped, and the second press is the person's word."""
    rig, _ = await typed(tmp_path, says, b"dear ")
    assert "has words in its terminal that were not sent" in await refused(rig)
    assert rig.one.acts == [] and rig.two.lines == []
    one_of_it(rig, HERE)
    await rig.carry()
    one_of_it(rig, THERE)


@on_a_loop
async def test_the_word_for_it_lasts_half_a_minute(tmp_path):
    """A press much later asks anew, and so does a press that comes with «cut it short»."""
    rig, _ = await typed(tmp_path, True, b"dear ")
    await refused(rig)
    await rig.clock.advance(31.0)
    assert "were not sent" in await refused(rig, stop=True)


@pytest.mark.parametrize("keys", ((), (b"dear\r",), (b"d", b"\x7f"), (b"\x1b[A",)), ids=("nothing", "sent", "erased", "arrow"))
@on_a_loop
async def test_nothing_is_asked_where_none_wait(tmp_path, keys):
    """And nobody looks."""
    rig, line = await typed(tmp_path, True, *keys)
    await rig.carry()
    one_of_it(rig, THERE)
    assert line.looks == 0


@on_a_loop
async def test_a_line_that_was_emptied_by_another_key_is_read(tmp_path):
    """Escape took them: the line says so."""
    rig, line = await typed(tmp_path, False, b"dear", b"\x1b")
    await rig.carry()
    one_of_it(rig, THERE)
    assert line.looks == 1

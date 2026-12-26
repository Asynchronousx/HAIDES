"""A whole order on Windows, where a text and its Enter are two writes, to a session whose program says by itself what it
does and takes its last result for seen at the first key, as Codex does."""
import asyncio                                                               # an order that is being typed

import pytest                                                                # cases

from ade.model.terminal.program_status import DONE, ERROR, IDLE, WORKING, Record as Said
from ade.usecases.typing_rule import _END, ENTER_S
from tests.usecases.lead_world import LEAD, Session
from tests.usecases.test_lead import ONE, last, play
from tests.usecases.test_lead_faults import heard
from tests.usecases.test_lead_line import ANSWERED

LENGTHS = [5, 600, 6000]                                                     # letters of an order


class Seen(Session):
    """Such a session: what stands in its line until its Enter."""
    line, shown = "", False

    def set(self, **more) -> None:
        """Its row is another, and its program says so."""
        super().set(**more)
        self.doing = Said("", {"working": WORKING, "error": ERROR}.get(self.row.state, DONE))

    def type_line(self, keys: str) -> None:
        """A key: the result before it is seen, whatever the key is. An Enter right behind a letter is a line's end."""
        self.doing = Said("", IDLE) if self.doing.state in (DONE, ERROR) else self.doing
        if keys == "\r" and self.line.endswith(_END):
            text, self.line = self.line.removesuffix(_END), ""
            super().type_line(text + keys)
        else:
            self.line += keys


async def passes(w, seconds: int) -> None:
    """Time passes as it does: a second at a time."""
    for _ in range(seconds):
        await w.go(1)


@pytest.mark.parametrize("letters", LENGTHS)
def test_orders_one_after_the_other_are_sent_and_answered(letters):
    # Catches: an order that stands unsent in the line, since our own text changed what the program says: 3 of 3 on
    # Windows; the second, into a session that has just answered; and a long one, whose Enter is read as a line's end.
    async def scene(w):
        await w.led()
        for number in (1, 2):
            order = asyncio.create_task(w.lead.desk.give(ONE, "x" * letters))
            await passes(w, 3)                                               # the longest waits 1.1 s for its Enter
            assert order.done() and w[ONE].line == "" and last(w) == "working"
            w[ONE].answer("four")
            await passes(w, 8)
            assert heard(w)[-1] == ANSWERED.replace("1", str(number)) and last(w) == "answered"
            w[LEAD].answer("read")
            await passes(w, 8)
        assert [key for key, _ in w.typed].count(ONE) == 2
    play(scene, ONE, session=Seen, enter_s=ENTER_S)

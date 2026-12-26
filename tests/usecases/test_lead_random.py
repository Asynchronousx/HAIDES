"""Random runs of one session that leads others: a lead that always sends back, sessions that answer, ask, fail, sleep
and go, a person who types, stops, says yes and closes, a list and a record that cannot be read. Whatever happens, no
order is lost, none is given twice, never more than twenty are open, and nothing is typed outside the rule."""
import asyncio                                                               # one loop for each run
import random                                                                # the runs, by their numbers

import pytest                                                                # one test for each run

from ade.model.orders import LINE, OPEN, OPEN_MAX, OUT, OVER, State
from ade.model.source import full_key
from ade.usecases.typing_rule import GONE
from tests.usecases.lead_world import LEAD, Session, World

KEYS = ("one00000", "two00000", "three000", full_key("second", "o0000000"))
RUNS, STEPS = 60, 120


class Player:
    """One run."""

    def __init__(self, seed: int):
        self.dice, self.world, self.texts, self.started = random.Random(seed), World(*KEYS), 0, 0
        w, self.asked, self.caller = self.world, {}, None
        w.first, w.ended, w.closed, real = {}, set(), set(), w.read          # first prompts not taken; stopped; not readable

        async def read(key, mark):
            return None if key in w.closed else await real(key, mark)
        w.read = read

    async def lead(self) -> None:
        """What a lead does with its turn: it reads what is answered and always sends back."""
        w, desk = self.world, self.world.lead.desk
        for order in desk.orders():
            if order.state is State.ANSWERED and self.dice.random() < 0.8:
                desk.read(order.number)
        key = self.dice.choice(KEYS)
        if key in w.of_all:
            self.texts += 1
            try:
                await desk.give(key, f"task {self.texts}")
            except ValueError:
                pass

    async def step(self) -> None:
        """One thing happens."""
        w, dice = self.world, self.dice
        key = dice.choice([LEAD, *KEYS])
        one = w.of_all.get(key)
        what = dice.choice(["lead", "lead", "end", "end", "end", "ask", "person", "draft", "key", "yes", "swallow",
                            "sleep", "go", "wait", "freedom", "menu", "stop", "unlisted", "unread", "update", "start",
                            "late", "own"])
        if what == "lead":
            await self.lead()
        elif what == "yes" and w.state["needs"]:
            self.asked = dict(w.state["needs"])
            w.ended.discard(self.asked["session"] if self.asked["kind"] == "stopped" else None)  # it may go on
            w.lead.yes(self.asked["session"], self.asked["kind"])
            if dice.random() < 0.5:                                          # pressed twice: the first has answered it
                await w.settle()
                self.twice(w)
        elif what == "unlisted":                                             # the list cannot be read for a while
            there, w.of_all, w.unlisted = w.of_all, {}, True
            await w.go(dice.choice([1, 3, 40]))
            w.of_all, w.unlisted = there, False
        elif what == "update":                                               # its CLI's version stands in a shared name
            self.caller.ids["AI_AGENT"] = f"made-up/{dice.random()}"
            assert w.lead.is_lead(self.caller)
        elif what == "start":
            await self.start(w)
        elif one is not None:
            self.happens(w, one, key, what)
        await w.go(dice.choice([0, 1, 3, 3, 10, 31]))

    def twice(self, w: World) -> None:
        """The same yes again: it answers nothing else."""
        now = w.state["needs"]
        if now != self.asked:
            with pytest.raises(ValueError):
                w.lead.yes(self.asked["session"], self.asked["kind"])
            assert w.state["needs"] == now

    async def start(self, w: World) -> None:
        """The lead starts one more session, which may ask its person something for as long as it likes."""
        desk = w.lead.desk
        if self.started >= 6:
            return
        self.texts += 1
        try:
            text = desk.starting(f"task {self.texts}")
        except ValueError:                                                   # too many are open
            return
        if self.dice.random() < 0.3:
            await self.lead()                                                # it gives another one work meanwhile
        if self.dice.random() < 0.3:
            return desk.not_started()
        self.started += 1
        key = f"new{self.started:05}"
        w.of_all[key] = one = Session(w, key)
        one.events.clear()
        w.first[key] = text
        one.set(state="blocked", status="busy", waiting_for="trust")
        desk.started(key, text)

    def happens(self, w: World, one: Session, key: str, what: str) -> None:
        """Something in one session."""
        busy, dice = one.row.status == "busy", self.dice
        if what == "end" and (busy or one.row.state == "blocked"):
            one.answer(dice.choice(["done", "ready, I wait for more", "no: why?", ""]))
        elif what == "own" and not busy and one.row.waiting_for is None and one.row.pid is not None:
            one.goes_on()                                                    # a task of its own has ended
        elif what == "ask" and busy:
            one.set(state="blocked", status=None, waiting_for="permission")
        elif what == "person" and not busy and one.row.waiting_for is None and one.row.pid is not None:
            one.unsent = False
            w.keys[key] = w.clock.monotonic()
            one.say("the person's own words")
        elif what == "draft" and not busy:
            one.unsent = not one.unsent
            w.keys[key] = w.clock.monotonic()
        elif what == "menu" and not busy and one.row.pid is not None:
            one.stirred = not one.stirred                                    # its Enter took a file; the turn that ends it
            w.keys[key] = w.clock.monotonic()
        elif what == "late" and key in w.first and one.row.waiting_for is not None:
            one.say(w.first.pop(key))                                        # its person said yes: it takes its first prompt
            one.set(waiting_for=None)
        elif what == "stop" and key != LEAD and dice.random() < 0.3:
            with w.lead.stopped.by_person(key):                              # its row says «done», as after any turn
                if busy or one.row.waiting_for is not None:
                    one.answer("")
                one.set(state="done", status=None, pid=None)
            w.ended.add(key)
        elif what == "unread":
            w.closed.symmetric_difference_update({key})                      # its record cannot be read, or can again
        elif what == "key":
            w.keys[key] = w.clock.monotonic()
        elif what == "swallow":
            one.swallows = dice.random() < 0.3
        elif what == "sleep" and not busy and one.row.waiting_for is None:
            one.set(pid=None, status=None)
        elif what == "freedom":
            one.freedom = dice.choice(["", "all"])
        elif what == "go" and key != LEAD and dice.random() < 0.15:
            if dice.random() < 0.5:
                del w.of_all[key]
            else:
                one.set(state="stopped", status=None, pid=None)


@pytest.mark.parametrize("seed", range(RUNS))
def test_no_order_is_lost_or_given_twice(seed):
    # Catches: any path on which an order is typed twice, typed over somebody, or left without an end.
    async def body():
        player = Player(seed)
        w = player.world
        player.caller = await w.led(AI_AGENT="made-up/1")
        desk = w.lead.desk
        for _ in range(STEPS):
            await player.step()
            assert w.lead._now is not None and sum(one.state in OPEN for one in desk.orders()) <= OPEN_MAX
            assert all(one.state is State.TYPED for one in desk.orders() if one.to in w.first)  # its person is asked
        for _ in range(3):
            await w.go(31)                                                   # what cannot be read does not go on for ever
        rests = {key for key, one in w.of_all.items() if one.row.status != "busy" and one.row.waiting_for is None}
        assert not [one for one in desk.orders() if one.state in OUT and one.to in rests]
        w.closed.clear()
        for key, one in w.of_all.items():                                    # everybody comes to an end
            if key in w.first:
                one.say(w.first.pop(key))
            one.unsent = one.swallows = one.stirred = False
            if one.row.status == "busy" or one.row.state == "blocked":
                one.answer("at last, I wait")
        await w.go(31), await w.go(31), await w.go(31)
        for one in {one.to: one for one in desk.orders() if desk.mark(one.number) is not None}.values():  # the last ones
            if one.state in (State.ANSWERED, State.READ) and one.to in w.of_all:
                assert len((await w.read(one.to, desk.mark(one.number))).more(one.text)) == desk._sent[one.number].more
        await w.lead.lead_off()
        await w.go(60)
        return w, desk.orders()
    w, orders = asyncio.run(body())
    assert all(one.to not in w.of_all for one in orders if one.why == GONE)  # a list that failed ends none
    assert w.broken == [] and not [
        key for key in w.ended if key in w.of_all and w.of_all[key].row.pid is not None]  # nobody was woken
    typed = [text for key, text in w.typed if text.startswith(LINE)]
    assert len(typed) == len(set(typed))                                     # none twice
    assert all(one.state in OVER or one.state is State.ANSWERED for one in orders)  # an end for each
    said = {one.text for one in orders if one.state not in (State.DROPPED, State.REFUSED) and not one.to.startswith("new")
            or one.text in typed}
    assert said == set(typed)                                                # what was typed, and nothing else
    assert len({one.number for one in orders}) == len(orders)

"""The commands of leading, called through the real table over made-up sessions: who may, what they answer."""
import asyncio                                                               # every call is awaited
from types import SimpleNamespace                                            # collaborators that are not asked

import pytest                                                                # cases

from ade.model.orders import LINE, Order, State
from ade.usecases.answers import _became
from ade.usecases.commands import lead as family
from ade.usecases.commands.lead import EMPTY, READ_HELP, TELL_HELP, lead_starts
from ade.usecases.commands.table import PAGE_CALLER, Caller, Table, Via
from tests.fakes.log import FakeLog
from tests.usecases.lead_world import LEAD, VARIABLE, World

ONE = "one00000"
OWN = Caller(Via.CONTROL, label="a script")                                  # a terminal of the person's own
OTHER = Caller(Via.CONTROL, label="one", ids={VARIABLE: "c-one00000"})       # another session


class Calls:
    """The table over a world."""

    def __init__(self, *keys, **more):
        self.world = World(*keys, **more)
        hub = SimpleNamespace(driving=None, drive=lambda _change: None)
        settings = SimpleNamespace(get=lambda: SimpleNamespace(quiet_seconds=0, control=self.world.setting),
                                   set_person_only=lambda _name, value: setattr(self.world, "setting", value))
        table = Table(hub, settings, self.world.clock, FakeLog())
        self.deps = SimpleNamespace(sessions=self.world, sources=self.world, lead=self.world.lead, stopped=self.world.lead.stopped,
                                    settings=settings)
        family.register(table, self.deps)
        table.use_leading(self.world.lead)
        self.table = table

    async def __call__(self, who, name, **args):
        """The answer, or the reason."""
        answer = await self.table.call(name, args, who)
        return answer["result"] if answer["ok"] else answer["error"]

    async def led(self):
        """The first session leads, through the commands alone."""
        assert await self(PAGE_CALLER, "lead-on", session=LEAD) == {"lead": LEAD}
        who = Caller(Via.CONTROL, label="lead", ids={VARIABLE: f"c-{LEAD}"})
        page = await self(who, "lead")
        assert isinstance(page, dict) and self.world.typed == [], page
        await self.world.go()
        return who, page["text"]


def play(scene, *keys, **more):
    """One scene."""
    asyncio.run(scene(Calls(*keys, **more)))


def test_a_whole_round_through_the_commands():
    # Catches: an answer without what changed, a number that names another order, a page without the sessions.
    async def scene(call):
        who, page = await call.led()
        assert ONE in page and "<<'EOF'" in page and len(page.splitlines()) <= 40
        assert "order 1 is typed into one00000" in (await call(who, "tell", session=ONE, text="count"))["text"]
        assert "order 1 has no answer yet: it is at work" in await call(who, "read", what="1")
        call.world[ONE].answer("there are four")
        await call.world.go(3)
        said = (await call(who, "read", what="1"))["text"].splitlines()
        assert said[0] == "The answer of one00000 to order 1" and "there are four" in said and said[-1].endswith(" lead")
        assert call.world.state["given"][0]["state"] == "read"
        assert "order 2 is typed" in (await call(who, "tell", session=ONE, text="again"))["text"]
        older = (await call(who, "read", what=ONE))["text"].splitlines()[0]
        assert "older than order 2" in older and "at work now" in older
        assert call.world.state["given"][0]["state"] in ("typed", "working")  # an older answer reads no order
    play(scene, ONE)


@pytest.mark.parametrize("who", [OWN, OTHER])
@pytest.mark.parametrize("name, args", [("tell", {"session": ONE, "text": "x"}), ("read", {"what": ONE}),
                                        ("lead-on", {"session": ONE}), ("lead-off", {}),
                                        ("lead-yes", {"session": ONE, "kind": "stopped"}), ("lead", {})])
def test_nobody_else_gives_orders_or_takes_the_lead(who, name, args):
    # Catches: any program that types into a session, or a session that makes itself the lead.
    async def scene(call):
        await call.led()
        assert isinstance(await call(who, name, **args), str)                # a reason, no result
        assert call.world.typed == [] and call.world.state["session"] == LEAD
    play(scene, ONE)


@pytest.mark.parametrize("name, args", [("lead-on", {"session": ONE}),
                                        ("lead-yes", {"session": ONE, "kind": "stopped"})])
def test_the_lead_itself_answers_nothing_for_the_person(name, args):
    # Catches: a lead that gives itself more orders, or the yes that it waits for.
    async def scene(call):
        who, _page = await call.led()
        assert isinstance(await call(who, name, **args), str) and call.world.state["orders"] == 0
    play(scene, ONE)


@pytest.mark.parametrize("name, args", [("tell", {}), ("read", {"what": "nobody"}), ("lead", {})])
def test_its_first_command_whichever_it_is_begins_with_the_page(name, args):
    # Catches: a page that comes only with the right command, twice with it, or with a later answer.
    async def scene(call):
        await call(PAGE_CALLER, "lead-on", session=LEAD)
        who = Caller(Via.CONTROL, label="lead", ids={VARIABLE: f"c-{LEAD}"})
        assert "before" not in await call.table.call("lead", {}, OTHER) and "before" not in await call.table.call("lead", {}, OWN)
        first = await call.table.call(name, args, who)
        assert ("You lead in HAIDES" in first["result"]["text"] and "before" not in first) if name == "lead" else \
            "You lead in HAIDES" in first["before"]
        assert first["ok"] is (name != "read")                               # a refusal comes after the page as well
        assert "before" not in await call.table.call(name, args, who)
    play(scene, ONE)


def test_what_is_refused_in_words():
    # Catches: a first call that types something; an order to itself; a stopped session that comes back.
    async def scene(call):
        who, _page = await call.led()
        assert await call(who, "tell") == {"text": TELL_HELP}
        assert await call(who, "tell", session=ONE, text=" \n") == EMPTY.format(name=ONE)  # refused: not the code 0
        assert await call(who, "read") == READ_HELP                          # an error: a code that is not 0
        assert "that is you" in await call(who, "tell", session=LEAD, text="go")
        assert isinstance(await call(who, "tell", session="nobody", text="go"), str)
        with call.deps.stopped.by_person(ONE):                               # its program still runs
            assert "the person stopped it" in (await call(who, "tell", session=ONE, text="go"))["text"]
        call.world[ONE].set(state="stopped", pid=None, status=None)          # as its CLI lists it: no line wakes it
        assert "`haides restart one00000` starts it again" in str(await call(who, "tell", session=ONE, text="go"))
        assert not [key for key, _ in call.world.typed if key == ONE]
    play(scene, ONE)


def test_an_order_that_crosses_the_end_of_the_leading_is_refused():
    # Catches: «it waits, end your turn», with nobody left to type it.
    async def scene(call):
        who, _page = await call.led()
        call.world[ONE].say("mine")
        real, lead = call.world.lead.desk.look, call.world.lead

        async def crossed():
            await lead.lead_off()
            await real()
        lead.desk.look = crossed
        assert "the leading ended: nothing was typed" in await call(who, "tell", session=ONE, text="go")
        assert not [key for key, _ in call.world.typed if key == ONE]
    play(scene, ONE)


def test_the_persons_commands():
    # Catches: a yes to what nobody asked; a `lead-off` that says nothing.
    async def scene(call):
        assert "no session leads" in await call(PAGE_CALLER, "lead-off")
        await call.led()
        assert "not asked any more" in await call(PAGE_CALLER, "lead-yes", session=ONE, kind="stopped")
        assert "kind" in await call(PAGE_CALLER, "lead-yes", session=ONE)    # a yes that does not say to what
        assert await call(PAGE_CALLER, "lead-off") == {
            "lead": None, "picked": False, "over": {"finish": [], "dropped": 0}} and call.world.state is None
    play(scene, ONE)


def test_a_start_of_the_lead_is_an_order():
    # Catches: one whose prompt has no line, a failed start that stays open, a start that says who is signed in.
    async def scene(call):
        await call.led()
        given = []

        async def start(args):
            given.append(args)
            if args["prompt"].endswith("fail"):
                raise RuntimeError("no such folder")
            return {"key": ONE}
        with pytest.raises(ValueError, match="`unsigned` is the person's"):
            await lead_starts(call.deps, {"folder": "/w", "prompt": "x", "unsigned": True}, start)
        for _ in range(21):                                                  # more than may be open
            with pytest.raises(RuntimeError):
                await lead_starts(call.deps, {"folder": "/w", "prompt": "fail"}, start)
        call.world.shown_rows, rows = lambda: (), call.world.shown_rows      # not listed yet: no name is given
        said = await lead_starts(call.deps, {"folder": "/w", "prompt": "count the files"}, start)
        await lead_starts(call.deps, {"folder": "/w", "prompt": "there", "source": "second"}, start)
        call.world.shown_rows = rows
        assert given[-2]["prompt"] == f"{LINE}\ncount the files" and given[-2]["beside"] == LEAD
        assert given[-2]["source"] is None and given[-1]["source"] == "second"
        assert "order 1 started one00000" in said["text"] and call.world.lead.desk.out() == 2
    play(scene, ONE)


def test_an_order_that_ended_is_not_said_to_be_at_work():
    # Catches: `haides read 2` of an order told as ended: «it is at work», for the turn that came after it.
    order = Order(2, ONE, "HAIDES: x", state=State.ENDED)
    assert _became(order, None) == _became(order, SimpleNamespace(open=True)) == "it ended without one"

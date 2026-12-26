"""A session whose program was ended in the middle of a turn can be given work again: its record never says that the turn
is over (`usecases/broken_turns`)."""
import pytest                                                                # cases

from tests.usecases.test_lead import ONE, play
from tests.usecases.test_lead_faults import heard


async def ended_at_work(w, by_person: bool = False):
    """Order 1 is at work there; its program is ended, and another one is at rest in its place."""
    await w.led()
    await w.lead.desk.give(ONE, "build")
    await w.go(3)
    assert w.state["given"][0]["state"] == "working"
    with (w.lead.stopped.by_person if by_person else w.lead.stopped.by_lead)(ONE):
        w[ONE].set(state="stopped", pid=None, status=None)
    await w.go(1)
    if by_person:
        w.lead.stopped.wakes(ONE)
    w[ONE].set(state="working", pid=8, status="idle")                        # as Claude Code lists one that was just woken
    await w.go(3)


@pytest.mark.parametrize("by_person", [False, True])
def test_one_stopped_in_the_middle_of_a_turn_takes_the_next_order(by_person):
    # Catches: «its CLI's record does not say yet that its turn is over», for good, after a stop and a restart.
    async def scene(w):
        await ended_at_work(w, by_person)
        assert heard(w) == ["HAIDES: order 1 ended without an answer"]
        assert (await w.lead.desk.give(ONE, "again")).state.value == "typed"
    play(scene, ONE)


def test_one_that_takes_its_turn_up_again_is_at_work():
    # Catches: a second task typed into a session that its CLI has started again and that goes on by itself.
    async def scene(w):
        await w.led()
        await w.lead.desk.give(ONE, "build")
        w[ONE].set(pid=8, state="working", status="busy")
        await w.go(3)
        w[ONE].goes_on()                                                     # the new program writes in it
        w[ONE].set(status="idle")                                            # and waits between two steps
        await w.go(31)
        assert w.state["given"][0]["state"] == "working" and heard(w) == []
        assert (await w.lead.desk.give(ONE, "again")).state.value == "waits"
        w[ONE].answer("built")
        await w.go(3)
        assert heard(w)[0] == "HAIDES: order 1 is answered. Read it: `haides read 1`"
    play(scene, ONE)


def test_one_that_moved_to_another_account_at_work_takes_orders():
    # Catches: the same trap where the person moves it: its first program there never ends that turn.
    async def scene(w):
        await w.led()
        w[ONE].say("the person's own")
        await w.go(1)
        w[ONE].set(state="done", status="idle")
        w.lead.follows(ONE, ONE, "c")                                        # its row there
        await w.go(1)
        assert (await w.lead.desk.give(ONE, "go")).state.value == "typed"
    play(scene, ONE)

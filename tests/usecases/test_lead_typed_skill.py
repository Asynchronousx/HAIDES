"""A skill that the person types in a session of Claude Code is a prompt of theirs, for whoever leads: the session may
take the lead in that turn, and the answer to an order given there before stays what it was. The lines are shaped as
Claude Code 2.1.357 writes them, the words are made up.
"""
import pytest                                                                # with a tool, and in words alone

from ade.model.claude.turns import events
from tests.usecases.lead_world import LEAD
from tests.usecases.test_lead_takes import ONE, THREE, TWO, by, orders, play

SKILL = {"type": "user", "origin": {"kind": "human"}, "message": {"role": "user", "content": (
    "<command-message>release</command-message>\n<command-name>/release</command-name>\n<command-args>it</command-args>")}}
TEXT = {"type": "user", "isMeta": True, "message": {"role": "user", "content": [
    {"type": "text", "text": "Base directory for this skill: /work/.claude/skills/release\n\nBuild it."}]}}
OVER = {"type": "system", "subtype": "turn_duration"}
COMPACT = {"type": "user", "message": {"role": "user", "content": "<command-name>/compact</command-name>"}}  # its own


def said(id: str, stop: str, block: dict) -> dict:
    """A message of the model's."""
    return {"type": "assistant", "message": {"id": id, "model": "made-up", "stop_reason": stop, "content": [block]}}


TOOL = said("m8", "tool_use", {"type": "tool_use", "name": "Bash"})
ANSWER = said("m9", "end_turn", {"type": "text", "text": "Released."})


def told(*lines) -> list:
    """What the reader makes of them."""
    return [one for line in lines for one in events(line, True)]


@pytest.mark.parametrize("lines, takes", [((SKILL, TEXT, TOOL), True), ((COMPACT,), False)])
def test_a_session_takes_the_lead_in_the_turn_of_a_typed_skill(lines, takes):
    # Catches: «ask them to say it again» to a person who typed `/release`, again and again; the lead for a `/compact`.
    async def scene(call, w):
        w[ONE].events += told(*lines)
        said = await orders(call, ONE, TWO)
        assert (w.state is not None) == takes and ("only in a turn that your person began" in said) != takes
    play(scene, ONE, TWO)


@pytest.mark.parametrize("work", [(TOOL,), ()], ids=["with a tool", "in words alone"])
def test_what_it_answers_is_no_answer_to_an_order_given_before(work):
    # Catches: «HAIDES: order 1 has more», a turn that is paid for, and the skill's words read as the order's answer.
    async def scene(_call, w):
        await w.led()
        order = await w.lead.desk.give(THREE, "the task")
        await w.go(10)
        w[THREE].answer("done, two files")
        await w.go(10)
        w.lead.desk.read(order.number), w[LEAD].answer("fine")
        await w.go(10)
        before = len(w.typed)
        w[THREE].events += told(SKILL, TEXT, *work, ANSWER, OVER)
        w[THREE].set(state="done", status="idle", waiting_for=None)
        await w.go(40), await w.go(40)
        assert w.typed[before:] == []
        its = await w.read(THREE, w.lead.desk.mark(order.number))
        assert its.given(order.text).words == "done, two files" and its.last.words == "Released."
    play(scene, THREE)

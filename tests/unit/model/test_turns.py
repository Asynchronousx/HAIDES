"""A CLI's record as turns (`model/turns`), Claude Code's lines (`model/claude/turns`) and the entries of a described CLI
(`model/cli_answer`): what was asked, what was answered, and whether nothing is asked now."""
import json                                                                  # an entry as it is written
from pathlib import Path                                                     # the app's own files

import pytest                                                                # the tables

from ade.model.claude.turns import events                                    # under test
from ade.model.cli_description import DescriptionError, parse                # a file with the table
from ade.model.turns import Event, Told, record                              # under test

CLIS = Path(__file__).resolve().parents[3] / "ade" / "clis"                  # beside the code


def user(text, **more):
    """A `user` line of Claude Code."""
    return {"type": "user", "origin": {"kind": "human"}, "message": {"role": "user", "content": text}, **more}


def part(text):
    """A part of a message."""
    return {"type": "text", "text": text}


def said(stop, *parts, id="m1", **more):
    """An `assistant` line of Claude Code."""
    return {"type": "assistant", "message": {"id": id, "model": "claude-haiku-5-5", "stop_reason": stop,
                                             "content": list(parts)}, **more}


def text(words):
    """A block of text."""
    return {"type": "text", "text": words}


OVER = {"type": "system", "subtype": "turn_duration", "durationMs": 1200}    # after the last words of a turn


def claude(*lines, mark=0):
    """The turns of Claude Code's lines; those from `mark` on are after the caller's mark."""
    return record(event for n, line in enumerate(lines) for event in events(line, n >= mark))


def described(name, *entries, mark=0):
    """The turns of a described CLI's entries, the oldest first."""
    answer = parse((CLIS / f"{name}.toml").read_text(), name).answer
    return answer, record(event for n, one in enumerate(entries) for event in answer.events(one, n >= mark))


def test_a_turn_of_claude_code_with_its_last_words():
    """Words before a tool are no answer; the last message is, in all its parts, its thinking left out."""
    # Catches: «I will look first» read as the answer, and the first half of one written in two parts.
    it = claude(user("do it"), said("tool_use", text("I will look first")), said("tool_use", {"type": "tool_use"}),
                {"type": "user", "message": {"content": [{"type": "tool_result", "content": "x"}]}},
                said("end_turn", {"type": "thinking", "thinking": "hm"}, id="m2"), said("end_turn", text("One."), id="m2"),
                said("end_turn", text("Two."), id="m2"), OVER).last
    assert (it.open, it.cut, it.words) == (False, False, "One.\n\nTwo.") and it.prompts[0].text == "do it"


@pytest.mark.parametrize("lines", [
    [user("do it")], [user("do it"), said("tool_use", {"type": "tool_use"})], [user("do it"), said(None, text("I"))],
    [user("a"), said("end_turn", text("A")), OVER, user("b")],
])
def test_a_turn_that_goes_on_is_open(lines):
    """Before its end: a tool's question may stand on the screen."""
    # Catches: an order typed at «Allow this command?», which its Enter would answer.
    assert claude(*lines).last.open


@pytest.mark.parametrize("line", [
    user("[Request interrupted by user]"), user([text("[Request interrupted by user for tool use]")]),
    said("stop_sequence", text("API Error: 529"), isApiErrorMessage=True),
])
def test_a_turn_cut_short_has_no_answer(line):
    """Escape, a refused tool, a failed call."""
    # Catches: an error's words handed to the lead as the answer.
    it = claude(user("do it"), line).last
    assert (it.open, it.cut, it.words) == (False, True, "")


@pytest.mark.parametrize("line", [
    user("x", isMeta=True), user("x", isCompactSummary=True), user("x", isSidechain=True), {"type": "summary"},
    user("<command-name>/model</command-name>", origin=None), user("<local-command-stdout>ok</local-command-stdout>"),
    user("<bash-input>ls</bash-input>"), {"type": "assistant", "message": {"model": "<synthetic>", "content": []}},
    {"type": "user"}, {"type": "user", "message": {"content": 7}}, {"type": "system", "subtype": "other"},
])
def test_what_is_no_turn_tells_nothing(line):
    """A line for the model, a summary, a subagent's, a command of Claude Code's own, another shape."""
    # Catches: a session that `/model` leaves «at work» for ever, and a subagent's end taken for the session's.
    assert claude(user("a"), said("end_turn", text("A")), OVER, line).turns == \
        claude(user("a"), said("end_turn", text("A")), OVER).turns


@pytest.mark.parametrize("words", ["<command-message>demo</command-message>\n<command-name>/demo</command-name>",
                                   "<command-name>/init</command-name>"])
def test_a_skill_that_is_typed_begins_a_turn_of_the_persons(words):
    """Its text follows on a line for the model. Claude Code's own `/compact` has no `origin`: no turn follows it."""
    # Catches: a lead refused in that turn, and the skill's answer read as that to the order before it.
    lines = [user("HAIDES: do it"), said("end_turn", text("A"), id="m1"), OVER, user(words), user("x", isMeta=True)]
    it = claude(*lines)
    assert it.last.open and it.last.prompts[0].hand and it.given("HAIDES: do it").words == "A"
    it = claude(*lines, said("end_turn", text("B"), id="m2"), OVER)
    assert (it.last.open, it.last.words) == (False, "B") and it.more("HAIDES: do it") == ()


def test_words_after_the_end_are_a_turn_of_their_own_unless_they_are_of_the_same_message():
    """The session's clock gives it a prompt on a line for the model, and it answers in words alone."""
    # Catches: those words in the place of the order's answer, which is then gone; half an answer when it comes in two
    # parts, or when its thinking stands on a line before it.
    lines = [user("HAIDES: do it"), said("end_turn", {"type": "thinking", "thinking": "hm"}, id="m1"),
             said("end_turn", text("One."), id="m1"), said("end_turn", text("Two."), id="m1"), OVER]
    it = claude(*lines, user("go on", isMeta=True), said("end_turn", text("Later."), id="m2"), OVER)
    assert it.given("HAIDES: do it").words == "One.\n\nTwo." and [one.words for one in it.more("HAIDES: do it")] == ["Later."]


def test_an_order_is_taken_when_it_stands_after_the_mark():
    """The same words twice: only the new ones count. A long paste stands in a tag, its blanks changed."""
    # Catches: «again» answered at once by the turn before it, and a long order that is never seen as taken.
    lines = [user("HAIDES: again"), said("end_turn", text("old")), OVER,
             user('\n\n<pasted_content id="eb90">\nHAIDES:  again \n</pasted_content id="eb90">\n'), said("end_turn", text("new"))]
    assert claude(*lines, mark=3).given("HAIDES: again").words == "new"
    assert claude(*lines[:3], mark=3).given("HAIDES: again") is None and claude(*lines).given("HAIDES: other") is None


def test_the_persons_prompts_are_told_from_ours():
    """What HAIDES typed begins with its name, also in a paste's tag; the person's does not."""
    # Catches: the count that starts again at every wake line, and one that never does.
    lines = [user("old"), user("HAIDES: order 3 is answered"), user('<pasted_content id="1">\nHAIDES: x'), user("go on"),
             user("is HAIDES: a name?")]
    assert claude(*lines, mark=1).persons() == ("go on", "is HAIDES: a name?")


def test_what_claude_code_may_do_unasked():
    """The last permission mode told."""
    # Catches: a session without prompts that is given an order before the person was asked.
    assert claude(user("a", permissionMode="default"), {"type": "permission-mode", "permissionMode": "bypassPermissions"}
                  ).freedom == "bypassPermissions" and claude(user("a")).freedom is None


CODEX = [{"type": "turn_context", "payload": {"approval_policy": "never"}},
         {"type": "event_msg", "payload": {"type": "task_started", "collaboration_mode_kind": "default"}},
         {"type": "response_item", "payload": {"type": "message", "role": "user", "content": [{"text": "<env>"}]}},
         {"type": "event_msg", "payload": {"type": "item_completed", "item": {
             "type": "UserMessage", "content": [{"type": "text", "text": "HAIDES: do it"}]}}},
         {"type": "event_msg", "payload": {"type": "task_complete", "last_agent_message": "Done.\nAll of it."}}]


def test_a_turn_of_codex():
    """Its own events, not the messages it hands the model; its mode and its approvals beside them."""
    # Catches: `<environment_context>` taken for the person's words, and a plan's question typed over.
    answer, it = described("codex", *CODEX)
    assert it.given("HAIDES: do it").words == "Done.\nAll of it." and it.persons() == ()
    assert answer.rests(it.mode) and answer.asks_nobody(it.freedom) and described("codex", *CODEX[:-1])[1].last.open
    assert not answer.rests("plan") and not answer.rests(None) and not answer.asks_nobody("on-request")
    assert described("codex", *CODEX[:-1], {"type": "event_msg", "payload": {"type": "turn_aborted"}})[1].last.cut


def test_a_turn_of_opencode():
    """The last message with words; the turn is over at `idle`, and what it was thinking is no word of it."""
    # Catches: an answer given before the session is at rest.
    entries = [{"type": "user", "text": "do it"},
               {"type": "assistant", "content": [{"type": "text", "text": "First"}, {"type": "tool"}]},
               {"type": "assistant", "content": [{"type": "reasoning", "text": "hm"}, {"type": "text", "text": "Done."}]}]
    assert described("opencode", *entries)[1].last.open
    it = described("opencode", *entries, {"type": "idle", "outcome": "succeeded"})[1].last
    assert (it.open, it.words) == (False, "Done.")


def test_a_turn_of_pi():
    """One entry says the last words and the end; one that calls a tool ends nothing. It asks for no approval."""
    # Catches: a tool's call taken for the end of a turn.
    def told(stop, *parts):
        """An answer of Pi's."""
        return {"type": "message", "message": {"role": "assistant", "content": list(parts), "stopReason": stop}}
    first = {"type": "message", "message": {"role": "user", "content": [text("do it")]}}
    answer, it = described("pi", first, told("toolUse", text("I look"), {"type": "toolCall"}))
    assert it.last.open and answer.asks_nobody(None)
    assert described("pi", first, told("toolUse", text("I look")), told("stop", text("Done.")))[1].last.words == "Done."
    assert described("pi", first, told("error"))[1].last.cut


def test_a_turn_of_antigravity():
    """Its last answer calls no tool."""
    # Catches: a step of its work taken for the end.
    ask = {"type": "USER_INPUT", "content": "<USER_REQUEST>\nHAIDES: do it\n</USER_REQUEST>"}
    step = {"type": "PLANNER_RESPONSE", "status": "DONE", "tool_calls": [{"name": "x"}], "content": "I look"}
    last = {"type": "PLANNER_RESPONSE", "status": "DONE", "content": "Done."}
    assert described("agy", ask, step)[1].last.open and described("agy", ask, step, last)[1].given("HAIDES: do it").words == "Done."
    assert described("agy", ask, {**last, "status": "CANCELED"})[1].last.cut and described("agy", ask)[1].persons() == ()


def test_no_event_no_turn():
    """An empty record: nothing was asked, and nothing is known to be at rest."""
    # Catches: «no turn» read as «the last turn has ended».
    assert record([]).last is None and record([Event(Told.MODE, "default")]).last is None


SMALL = 'name = "m"\nlabel = "M"\nprogram = "m"\nversions = ["1"]\n[lines]\nstart = []\n[id]\nfrom = "report"\n[answer]\n'
RIGHT = {"file": '"a/{id}.jsonl"', "prompt": '{ type = "u" }', "prompt_text": '"text"', "ended": '{ type = "e" }',
         "ended_text": '"text"'}


@pytest.mark.parametrize("change, key", [
    ({"file": None}, "answer.list"), ({"file": '"../{id}.jsonl"'}, "answer.file"), ({"file": '"/x/{id}.jsonl"'}, "answer.file"),
    ({"file": '"a/b.jsonl"'}, "answer.file"), ({"file": '"{id}/{id}.jsonl"'}, "answer.file"), ({"prompt": None}, "answer.prompt"),
    ({"ended_text": None}, "answer.ended_text"), ({"prompt": "{}"}, "answer.prompt"), ({"ended": '{ type = 3 }'}, "answer.ended.type"),
    ({"words": '{ type = "w" }'}, "answer.words_text"), ({"mode": '"m"'}, "answer.plain"), ({"plain": '["m"]'}, "answer.plain"),
    ({"freedom": '"f"'}, "answer.unasked"), ({"list": '["a", "{id}", "{count}"]'}, "answer.list"), ({"wrods": '"x"'}, "answer.wrods"),
])
def test_a_wrong_table_is_refused_by_its_key(change, key):
    """One key missing, wrong, or worth nothing without another."""
    # Catches: a file that is taken, and a session that is then typed into without its record.
    lines = "\n".join(f"{name} = {value}" for name, value in {**RIGHT, **change}.items() if value is not None)
    with pytest.raises(DescriptionError) as refused:
        parse(SMALL + lines, "m")
    assert refused.value.key == key


def test_a_right_table_needs_an_id():
    """The record is found by it."""
    # Catches: a table that could never be used, and nobody is told.
    right = SMALL + "\n".join(f"{name} = {value}" for name, value in RIGHT.items())
    assert parse(right, "m").answer.file == "a/{id}.jsonl"
    with pytest.raises(DescriptionError, match="needs an id"):
        parse(right.replace('[id]\nfrom = "report"\n', ""), "m")


def test_an_entry_of_any_shape_breaks_nothing():
    """What a CLI writes in its record is only a claim."""
    # Catches: a list where a table was, and the whole read lost.
    answer = parse((CLIS / "codex.toml").read_text(), "codex").answer
    for entry in ({}, {"type": 3}, {"type": "event_msg", "payload": []}, {"type": "event_msg", "payload": {"type": None}},
                  json.loads('{"type": "event_msg", "payload": {"type": "item_completed", "item": ["UserMessage"]}}')):
        assert list(answer.events(entry, True)) == []


def test_what_a_session_says_later_by_itself_belongs_to_its_answer():
    """A prompt that Claude Code gives itself when a task has ended; not one of a person's, nor what comes after it."""
    # Catches: «the tests run, I will report» taken for the whole answer; a person's own talk told to the lead.
    own = lambda text: user(text, origin={"kind": "task-notification"})
    lines = [user("the order"), said("end_turn", part("it runs")),
             own("a task ended"), said("tool_use", {"type": "tool_use"}), said("end_turn", part("two fail"), id="m2"),
             own("another"), said("end_turn", part("all pass"), id="m3")]
    told = lambda *more: [one.words for one in record(
        event for line in (*lines, *more) for event in events(line, True)).more("the order")]
    assert told() == ["two fail", "all pass"]
    assert told(own("a third")) == ["two fail", "all pass"]                  # it is at work
    assert told(user("mine"), said("end_turn", part("yours"), id="m4"), own("x"), said("end_turn", part("y"), id="m5")) \
        == ["two fail", "all pass"]
    assert record(events(lines[0], True)).more("the order") == () == record([]).more("the order")

"""The history's words: a conversation's first prompt cut at 80
characters (`model.claude.transcript.first_prompt`), how long ago an entry was hidden, a hidden entry as drawn
(`model.history_state`). Pure: every expected value is written out here; every line is made up.
"""
import json                                                                  # a transcript's lines

import pytest                                                                # cases

from ade.model.claude.transcript import PROMPT_SHOWN, START_READ_BYTES, first_prompt  # under test
from ade.model.history_state import HiddenState, hidden_state, since_words   # under test
from ade.model.record import HIDDEN, Entry                                   # a hidden entry

NOW = 1_800_000_000.0                                                        # the wall clock


def lines(*objects) -> list[bytes]:
    """Transcript lines, as written."""
    return [json.dumps(o).encode() for o in objects]                         # one JSON object a line


META = {"type": "user", "isMeta": True, "message": {"role": "user", "content": "made-up meta never shown"}}
RESULT = {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "made-up"}]}}
ANSWER = {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "made-up"}]}}


def prompt(content) -> dict:
    """A person's prompt, typed (a string) or pasted (blocks)."""
    return {"type": "user", "message": {"role": "user", "content": content}}  # as Claude Code writes it


def test_the_bounds_of_the_history_s_read_and_words():
    # Catches: a read of a whole conversation for 80 characters (one real file was 292 MB), or longer words.
    assert (START_READ_BYTES, PROMPT_SHOWN) == (65536, 80)


@pytest.mark.parametrize("given, words", [
    (lines(META, RESULT, ANSWER, prompt("made-up first question"), prompt("made-up second")), "made-up first question"),
    (lines(prompt([{"type": "image"}, {"type": "text", "text": "made-up\n  pasted\ttext"}])), "made-up pasted text"),
    (lines(prompt("x" * 79)), "x" * 79), (lines(prompt("y" * 80)), "y" * 80),
    (lines(prompt("word " * 30)), ("word " * 16)[:79].rstrip() + "…"),
    ([b'{"type": "user", "message": {"con', *lines(prompt("after a cut line"))], "after a cut line"),
    (lines(META, RESULT, ANSWER), None), ([], None)])
def test_the_first_prompt_s_opening_words_on_one_line_cut_at_80(given, words):
    # Catches: a tool's result, a meta line or the answer taken for the first prompt; a prompt longer than 80 shown
    # whole; a line break kept (two lines in a row of the history); a cut line that breaks the read.
    assert first_prompt(given) == words
    assert words is None or len(words) <= 80


@pytest.mark.parametrize("seconds, words", [(0, "just now"), (59, "just now"), (-5, "just now"), (60, "1m ago"),
                                            (7200, "2h ago"), (3 * 86400, "3d ago")])
def test_how_long_ago_an_entry_was_hidden(seconds, words):
    # Catches: «0m ago», an empty since, or a future instant drawn as negative.
    assert since_words(seconds) == words


def test_a_hidden_entry_as_drawn_its_label_first():
    # Catches: Claude Code's name drawn where the person gave a label, or a row with no name at all.
    base = Entry("00000000-0000-4000-8000-0000000000a1", "000000a1", None, "background", "made-up name", None,
                 "/home/user/garden", 1, NOW - 9000, HIDDEN, NOW - 7200)
    assert hidden_state(base, NOW, "made-up first") == HiddenState(
        session_id="00000000-0000-4000-8000-0000000000a1", name="made-up name", folder="garden", since="2h ago",
        prompt="made-up first")
    labelled = Entry(**{**base.__dict__, "label": "mine", "name": None})
    unnamed = Entry(**{**base.__dict__, "name": None})
    assert hidden_state(labelled, NOW)["name"] == "mine" and hidden_state(unnamed, NOW)["name"] == "000000a1"

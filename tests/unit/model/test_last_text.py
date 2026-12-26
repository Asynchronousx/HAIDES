"""`model/claude/transcript.last_text` («the cover»): a sleeping session's last lines as
plain text, the person's and the assistant's text only, at most 40 lines or 4 KB, the newest last. Pure: every
expected value is written out here.
"""
import json                                                                  # transcript lines

from ade.model.claude.transcript import COVER_BYTES, COVER_LINES, last_text  # under test


def raw(*lines) -> list[bytes]:
    """Lines as a transcript holds them, one JSON object each."""
    return [json.dumps(line).encode() for line in lines]                     # complete lines


def person(text):
    """A person's prompt (a string content)."""
    return {"type": "user", "message": {"role": "user", "content": text}}


def assistant(*blocks):
    """An assistant line of blocks."""
    return {"type": "assistant", "message": {"role": "assistant", "content": list(blocks)}}


def text(value):
    """A text block."""
    return {"type": "text", "text": value}


def test_the_person_and_the_assistant_are_kept_and_nothing_else():
    # Catches: a tool call, its result, a thinking block, a system or meta line or a subagent's line shown on the
    # cover (noise, or what the model never said to the person), or a person's text not told from an answer.
    lines = raw(
        person("made-up question"),
        assistant({"type": "thinking", "thinking": "made-up thinking"}, text("made-up answer\nsecond line"),
                  {"type": "tool_use", "id": "t1", "name": "Read", "input": {"file_path": "/x"}}),
        {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t1",
                                                                  "content": "made-up result"}]}},
        {"type": "user", "isMeta": True, "message": {"role": "user", "content": "made-up meta"}},
        {**person("made-up subagent prompt"), "isSidechain": True},
        {"type": "system", "subtype": "away_summary", "content": "made-up summary"},
        {"type": "permission-mode", "permissionMode": "auto"},
        {"type": "user", "message": {"role": "user", "content": [text("made-up pasted text")]}},
        assistant(text("made-up last words")))
    assert last_text(lines) == ["> made-up question", "", "made-up answer", "second line", "",
                                "> made-up pasted text", "", "made-up last words"]


def test_a_cut_first_line_and_a_damaged_line_give_nothing():
    # Catches: the cut beginning of a read from the file's end shown as text, or one damaged line ending the cover.
    cut = json.dumps(assistant(text("made-up cut")))[17:].encode()           # a line read from its middle
    assert last_text([cut, b"{not json", *raw(assistant(text("made-up whole")))]) == ["made-up whole"]


def test_an_empty_conversation_gives_an_empty_cover():
    # Catches: a cover drawn with nothing in it, or an error for a conversation with no turn yet.
    assert last_text([]) == [] and last_text(raw({"type": "system", "content": "x"})) == []


def test_at_most_forty_lines_the_newest_last():
    # Catches: a cover taller than the bound (a whole conversation in the state), or the oldest lines kept.
    lines = raw(assistant(text("\n".join(f"made-up {n}" for n in range(60)))))
    assert COVER_LINES == 40 and last_text(lines) == [f"made-up {n}" for n in range(20, 60)]


def test_at_most_four_kilobytes_the_newest_kept_and_a_long_last_line_keeps_its_end():
    # Catches: a few long lines passing the bound in bytes, or a last line longer than the bound dropped whole.
    lines = raw(assistant(text("a" * 3000)), assistant(text("b" * 3000)))
    assert COVER_BYTES == 4096 and last_text(lines) == ["b" * 3000]          # the older turn goes first
    assert last_text(raw(assistant(text("c" * 5000 + "end")))) == ["c" * 4093 + "end"]  # its last 4096 bytes

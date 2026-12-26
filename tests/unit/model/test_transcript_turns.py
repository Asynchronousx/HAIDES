"""`model.claude.transcript.digest`'s one new fact: the number of `user` and `assistant` lines, the mark of
«seen». A conversation file also takes lines nobody answered (`system`, `permission-mode`: the shapes of
`tests/fixtures/transcript-lines.json`), so its size moves while nothing new was said. Expected values written out.
"""
import json                                                                  # made-up lines

from ade.model.claude.transcript import digest                               # under test

PROMPT = {"type": "user", "message": {"role": "user", "content": "made-up prompt"}}
RESULT = {"type": "user", "message": {"role": "user", "content": [{"type": "tool_result", "content": "made-up"}]}}
ANSWER = {"type": "assistant", "message": {"role": "assistant", "content": [{"type": "text", "text": "made-up?"}]}}
SYSTEM = {"type": "system", "subtype": "away_summary", "content": "made-up summary"}
MODE = {"type": "permission-mode", "permissionMode": "auto"}
PAGE = {"type": "frame-link", "artifactCount": 1}


def raw(line: dict) -> bytes:
    """One complete line, without its end."""
    return json.dumps(line).encode()                                         # JSON


def test_turns_count_user_and_assistant_lines_only():
    # Catches: a mark that moves with a line nobody answered (a summary, a mode, a page's count), so that a seen
    # question turns orange again with nothing said; or a tool's result left out (it is a turn of the conversation).
    found = digest([raw(PROMPT), raw(SYSTEM), raw(ANSWER), raw(MODE), raw(RESULT), raw(PAGE), b"{not json",
                    raw(ANSWER)])
    assert found.turns == 4                                                  # prompt, answer, result, answer


def test_no_line_no_turn():
    # Catches: a digest of nothing, or of lines nobody answered, that counts a turn.
    assert digest([]).turns == 0 and digest([raw(SYSTEM), raw(MODE)]).turns == 0

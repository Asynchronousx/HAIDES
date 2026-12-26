"""`model/claude/transcript`: transcript lines → prompts, artifacts, permission mode; and, on the recorded calls, the files
that `model.worked_paths` says a tool writes (its rules are in `test_worked_paths.py`).

Shapes from `tests/fixtures/transcript-tools.json` and `transcript-lines.json` (Claude Code 2.1.322). The three
lines labelled `NotebookEdit` in the second carry made-up tool names: no test reads tool names from them.
"""
import json                                                                  # the fixtures, and lines as bytes
from pathlib import Path                                                     # the fixtures' place

import pytest                                                                # tables of cases

from ade.model.claude import transcript                                      # under test
from ade.model.claude.transcript import TranscriptShapeError                 # the typed error
from ade.model.conversation import Artifact                                  # a page a session published
from ade.model.worked_paths import WRITE_FIELDS, work_calls                  # the calls that write a file

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"                  # recorded, not produced by the code


def recorded(name):
    """The fixture's lines, each `{kind, version, line}`, as (kind, line) pairs."""
    data = json.loads((FIXTURES / name).read_text(encoding="utf-8"))["data"]  # the wrapped lines
    return [(item["kind"], item["line"]) for item in data]                   # kind label, the line itself


TOOLS = recorded("transcript-tools.json")                                    # 2 prompts, 1 tool result, 2 Write, 2 Edit
LINES = recorded("transcript-lines.json")                                    # permission-mode, frame-link, away_summary


def of(kinds, source=TOOLS):
    """The lines of the given kind labels."""
    return [line for kind, line in source if kind in kinds]                  # in recorded order


def test_split_complete_lines_keeps_the_cut_tail():
    """Complete lines out, the unfinished one kept for the next read; `\\r\\n` and blank lines handled."""
    assert transcript.split_complete_lines(b'{"a":1}\n{"b":2}\n{"c"') == ([b'{"a":1}', b'{"b":2}'], b'{"c"')
    assert transcript.split_complete_lines(b'{"a":1}\n') == ([b'{"a":1}'], b"")  # ends on a line end
    assert transcript.split_complete_lines(b"") == ([], b"")                 # nothing read
    assert transcript.split_complete_lines(b"half") == ([], b"half")         # no line ended yet
    assert transcript.split_complete_lines(b'{"a":1}\r\n\n  \n{"b":2}\n') == ([b'{"a":1}', b'{"b":2}'], b"")
    lines, tail = transcript.split_complete_lines(b'{"a":"\xc3')            # cut inside a UTF-8 character
    assert (lines, tail) == ([], b'{"a":"\xc3')                              # kept whole for the next read


def test_parse_line():
    """A JSON object comes back; anything else raises with the raw line kept."""
    assert transcript.parse_line(b'{"type": "user", "x": "\xc3\xa8"}') == {"type": "user", "x": "è"}  # UTF-8
    for raw in (b"not json", b'["a list"]', b'"a string"', b"3", b'{"cut": ', b"\xff\xfe"):  # not an object
        with pytest.raises(TranscriptShapeError) as caught:                  # the typed error
            transcript.parse_line(raw)                                       # parsed
        assert caught.value.raw == raw                                       # never hidden


def test_has_prompt_on_the_recorded_lines():
    """The two typed prompts count; a tool's result, the model's lines and system lines do not."""
    # Catches: a tool result read as a prompt (a session waiting for its first prompt shown as «needs you»), or
    # a typed prompt missed (a blocked session shown calm).
    assert transcript.has_prompt(line for _kind, line in TOOLS) is True      # the whole recorded transcript
    assert transcript.has_prompt(of({"prompt"})[:1]) is True                 # one typed prompt is enough
    assert transcript.has_prompt(of({"tool-result", "Write", "Edit"})) is False  # results and tool calls only
    assert transcript.has_prompt(line for _kind, line in LINES) is False     # mode, links, summaries, calls
    assert transcript.has_prompt([]) is False                                # an empty transcript


@pytest.mark.parametrize("line, prompt", [
    ({"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": "made-up"}]}}, True),
    ({"type": "user", "message": {"role": "user", "content": [{"type": "image"}, {"type": "text", "text": "x"}]}}, True),
    ({"type": "user", "message": {"role": "user", "content": "   "}}, False),  # nothing typed
    ({"type": "user", "message": {"role": "user", "content": []}}, False),   # no block
    ({"type": "user", "isMeta": True, "message": {"role": "user", "content": "made-up"}}, False),  # a meta line
    ({"type": "user", "isSidechain": True, "message": {"role": "user", "content": "made-up"}}, False),  # a sidechain
    ({"type": "user", "message": "made-up"}, False), ({"type": "user"}, False),  # no message object
    ({"type": "user", "message": {"role": "user", "content": [                # a result with text beside it
        {"type": "tool_result", "tool_use_id": "toolu_x", "content": "r"}, {"type": "text", "text": "added"}]}}, False),
    ({"type": "assistant", "message": {"role": "assistant", "content": "made-up"}}, False),  # the model's turn
])
def test_has_prompt_line_shapes(line, prompt):
    """Text in blocks counts; empty text, meta and sidechain lines, and lines without a message do not."""
    assert transcript.has_prompt([line]) is prompt                           # written out above


def edited_paths(lines) -> tuple:
    """The files that the calls of these lines would write, each once, in order of the first."""
    return tuple(dict.fromkeys(path for line in lines for _id, path in work_calls(line, WRITE_FIELDS)))


def test_edited_paths_on_the_recorded_calls():
    """Every `Write` and `Edit` path, absolute as written, each once, in order of first edit."""
    # Catches: a path missed (a session's file falls into «other changes»), a duplicate, or a result line read.
    assert edited_paths(line for _kind, line in TOOLS) == (
        "/home/user/project-1/designs/made-up-design.md",
        "/home/user/project-1/records/made-up-questions.md",
        "/home/user/project-1/Task/made-up-notes.md")                        # the two Edits hit the same file
    assert edited_paths(of({"prompt", "tool-result"})) == ()                 # no tool call there


def test_edited_paths_reads_only_tool_use_blocks_of_assistant_lines():
    """A `Write` block in a user line, a `Read` call, a call with no path or a non-string name give nothing."""
    call = lambda name, inp: {"type": "tool_use", "id": "toolu_made_up", "name": name, "input": inp}  # one block
    line = lambda role, *blocks: {"type": role, "message": {"role": role, "content": list(blocks)}}  # one line
    lines = [line("user", call("Write", {"file_path": "/p/user-line.py"})),  # not the model's turn
             line("assistant", call("Read", {"file_path": "/p/read.py"})),   # not an edit
             line("assistant", call("Write", {"content": "x"}), call("Edit", {"file_path": ""})),  # no path given
             line("assistant", call(["Write"], {"file_path": "/p/odd.py"}), "a stray string"),  # odd shapes
             line("assistant", {"type": "text", "text": "x"}, call("Edit", {"file_path": "/p/b.py"}))]
    assert edited_paths(lines) == ("/p/b.py",)                               # only the real edit
    again = [line("assistant", call("Edit", {"file_path": p})) for p in ("/p/a", "/p/b", "/p/a", "/p/c")]
    assert edited_paths(again) == ("/p/a", "/p/b", "/p/c")                   # a re-edit keeps its first place


def test_artifacts_one_entry_per_link():
    """Only `frame-link` lines that carry a link; the recorded ones give one page."""
    # Catches: count-only lines listed as pages, or the same page listed twice.
    assert transcript.artifacts(line for _kind, line in LINES) == (
        Artifact("made-up text 13", "https://claude.ai/made-up-12"),)        # one of three lines has a link
    again = [{"type": "frame-link", "frameUrl": "https://example.com/a", "title": "first"},
             {"type": "frame-link", "frameUrl": "https://example.com/b"},    # no title: titled by its link
             {"type": "frame-link", "frameUrl": "https://example.com/a", "title": "renamed"},  # published again
             {"type": "system", "frameUrl": "https://example.com/c", "title": "not a frame-link"}]
    assert transcript.artifacts(again) == (Artifact("renamed", "https://example.com/a"),
                                           Artifact("https://example.com/b", "https://example.com/b"))


def test_permission_mode_is_the_last_one():
    """The last `permission-mode` line's mode; none without such a line."""
    assert transcript.permission_mode(line for _kind, line in LINES) == "auto"  # three lines, all `auto`
    changed = [{"type": "permission-mode", "permissionMode": "auto"}, {"type": "user", "permissionMode": "plan"},
               {"type": "permission-mode", "permissionMode": "acceptEdits"}]  # a prompt line's mode is not read
    assert transcript.permission_mode(changed) == "acceptEdits"              # the last one
    assert transcript.permission_mode(line for _kind, line in TOOLS) is None  # no such line

"""`model/subagent`: the strip's entry, a subagent's readable items, whether it works elsewhere.

The meta shape is `tests/fixtures/subagent-meta-after-stop.json` (2.1.322): `finished`, `description`,
`agentType`; `finished` is true or absent, never false.
"""
import json                                                                  # the fixture
from pathlib import Path                                                     # the fixture's place

import pytest                                                                # tables of cases

from ade.model import subagent                                               # under test
from ade.model.claude.subagent import from_meta, items                       # how Claude Code writes one down
from ade.model.subagent import Item, Mark, StripEntry                        # the records

FIXTURES = Path(__file__).resolve().parents[2] / "fixtures"                  # recorded, not produced by the code
METAS = json.loads((FIXTURES / "subagent-meta-after-stop.json").read_text(encoding="utf-8"))["data"][
    "read_after_the_end_row_stopped_P3"]                                     # two meta files after a stop
CHECKOUT = "/home/user/project-1"                                            # the session's checkout, made up


def test_strip_entry_from_the_recorded_meta():
    """`finished: true` is the tick, alive or not: it means ended, not succeeded. The file's
    time and `now` given as None, the rule without a time (`tests/unit/model/test_subagent_marks.py` gives them)."""
    meta = METAS["agent-a10c4cbb094cbabc3.meta.json"]                        # finished, after its session stopped
    for alive in (True, False):                                              # the process lives, or not
        assert subagent.strip_entry(from_meta("a10c4cbb094cbabc3", meta, None), alive, None) == StripEntry(
            "a10c4cbb094cbabc3", "general-purpose", "made-up text 1", Mark.DONE)  # ✓


@pytest.mark.parametrize("meta, alive, mark", [
    ({"agentType": "general-purpose", "description": "x"}, True, Mark.RUNNING),  # flag absent, session alive
    ({"agentType": "general-purpose", "description": "x"}, False, Mark.ENDED),  # flag absent, session gone
    ({"finished": False}, True, Mark.RUNNING),                               # never recorded; read as absent
    ({"finished": "true"}, False, Mark.ENDED),                               # only the boolean true is the tick
    ({"finished": True}, False, Mark.DONE),                                  # the tick
])
def test_mark_by_flag_and_session(meta, alive, mark):
    """◐ only while the flag is absent and the session lives; «ended» otherwise; ✓ only for true (no time given: the
    rule without a time)."""
    # Catches: a subagent shown running after its session died, or a tick for a flag that is not true.
    assert subagent.strip_entry(from_meta("ag", meta, None), alive, None).mark is mark  # written out above


def test_strip_entry_with_missing_text_fields():
    """A meta file without type or description still gives an entry, with empty text."""
    assert subagent.strip_entry(from_meta("ag", {}, None), True, None) == StripEntry(
        "ag", "", "", Mark.RUNNING)                                          # what there is


def test_items_in_order():
    """The prompt, the model's text, its tool calls (input as JSON) and their results; thinking and meta skipped."""
    lines = [
        {"type": "user", "message": {"role": "user", "content": "made-up prompt"}},
        {"type": "assistant", "message": {"role": "assistant", "content": [
            {"type": "thinking", "thinking": "hidden"}, {"type": "text", "text": "made-up answer"},
            {"type": "tool_use", "id": "toolu_x", "name": "Edit", "input": {"old_string": "a", "file_path": "/p/è.py"}}]}},
        {"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": "toolu_x", "content": "made-up result"}]}},
        {"type": "user", "message": {"role": "user", "content": [
            {"type": "tool_result", "content": [{"type": "text", "text": "r1"}, {"type": "image"}, {"type": "text", "text": "r2"}]}]}},
        {"type": "user", "isMeta": True, "message": {"role": "user", "content": "a meta line"}},
        {"type": "system", "subtype": "away_summary", "content": "made-up"},
        {"type": "permission-mode", "permissionMode": "auto"},
    ]
    assert items(lines) == (
        Item("prompt", "made-up prompt"), Item("text", "made-up answer"),
        Item("tool", '{"file_path": "/p/è.py", "old_string": "a"}', "Edit"),  # keys sorted, text unescaped
        Item("result", "made-up result"), Item("result", "r1\nr2"))          # written out


def test_works_elsewhere():
    """A `cwd` outside the checkout, or in a worktree under `.claude/worktrees`, is elsewhere."""
    # Catches: a worktree subagent's edits counted as the session's (they would join «this session's files»).
    line = lambda cwd: {"type": "user", "cwd": cwd}                          # a line with only its folder
    assert not subagent.works_elsewhere([line(CHECKOUT), line(CHECKOUT + "/src")], CHECKOUT)  # in the checkout
    assert subagent.works_elsewhere([line(CHECKOUT), line("/home/user/elsewhere")], CHECKOUT)  # one line outside
    assert subagent.works_elsewhere([line(CHECKOUT + "/.claude/worktrees/agent-1")], CHECKOUT)  # a nested worktree
    assert subagent.works_elsewhere([line(CHECKOUT + "-2/src")], CHECKOUT)   # a sibling with the same prefix
    assert not subagent.works_elsewhere([line(CHECKOUT + "/.claude/settings")], CHECKOUT)  # `.claude` itself is in
    assert not subagent.works_elsewhere([{"type": "permission-mode"}, line(""), line(None)], CHECKOUT)  # no cwd
    assert not subagent.works_elsewhere([], CHECKOUT)                        # no line yet

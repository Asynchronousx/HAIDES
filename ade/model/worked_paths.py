"""The paths a session worked on, and those of them it wrote: a file tool's call whose result came back without
`is_error: true`. Pure; imports nothing of the app.

`Read`, `Write` and `Edit` name their file in `file_path`, `NotebookEdit` in `notebook_path` (Claude Code's own tool
schema names it so; the recorded `NotebookEdit` lines carry made-up names). A refused call is taken to carry
`is_error: true`, as the API's `tool_result` block does (no refusal is recorded: to confirm). A call and its result
are two lines, often two reads of a growing file: a run gives its calls (`work_calls`) and its results
(`work_results`), and `settle` pairs them over the reads, keeping the calls still waiting.
"""
from __future__ import annotations

from typing import Iterable, Mapping, Sequence                               # parsed lines; pairs

WORK_FIELDS: Mapping[str, str] = {"Read": "file_path", "Write": "file_path", "Edit": "file_path",
                                  "NotebookEdit": "notebook_path"}           # tool → the input field with its path
WRITE_FIELDS: Mapping[str, str] = {tool: field for tool, field in WORK_FIELDS.items() if tool != "Read"}  # those that write


def _blocks(line: Mapping[str, object]) -> list[Mapping[str, object]]:
    """The blocks of a line's `message.content` when it is a list; none otherwise."""
    message = line.get("message")                                            # the turn
    content = message.get("content") if isinstance(message, Mapping) else None  # a string or a list of blocks
    return [b for b in content if isinstance(b, Mapping)] if isinstance(content, list) else []  # objects only


def work_calls(line: Mapping[str, object], tools: Mapping[str, str] = WORK_FIELDS) -> list[tuple[str, str]]:
    """`(id, path)` of every call of one of `tools` in an assistant line that names its id and its path."""
    if line.get("type") != "assistant":                                      # calls are the model's
        return []                                                            # a prompt, a result, a meta line
    out = []                                                                 # in the line's order
    for block in _blocks(line):                                              # each block
        name = block.get("name") if block.get("type") == "tool_use" else None  # the tool a call names
        field = tools.get(name) if isinstance(name, str) else None           # the tool's path field
        tool_input, call_id = block.get("input"), block.get("id")            # its arguments; its id
        path = tool_input.get(field) if field and isinstance(tool_input, Mapping) else None  # its path
        if isinstance(path, str) and path and isinstance(call_id, str) and call_id:  # both named
            out.append((call_id, path))                                      # one call
    return out                                                               # none for any other line


def work_results(line: Mapping[str, object]) -> list[tuple[str, bool]]:
    """`(tool_use_id, ok)` of every result block of a line: `ok` unless it carries `is_error: true`."""
    return [(b["tool_use_id"], b.get("is_error") is not True) for b in _blocks(line)
            if isinstance(b.get("tool_use_id"), str) and b["tool_use_id"]]  # whatever call it answers


def settle(pending: Mapping[str, str], worked: Sequence[str], calls: Iterable[tuple[str, str]],
           results: Iterable[tuple[str, bool]]) -> tuple[dict[str, str], tuple[str, ...]]:
    """After one more run: the calls still waiting for their result (id → path) and the paths worked on, each once,
    in order of first success. A result answers a call of this run or of an earlier one; a refused one, or one that
    answers no file tool's call, adds nothing."""
    waiting, done = dict(pending), dict.fromkeys(worked)                     # copies: nothing given is changed
    waiting.update(calls)                                                    # this run's calls wait too
    for call_id, ok in results:                                              # each result, in order
        path = waiting.pop(call_id, None)                                    # the call it answers, if a file tool's
        if path is not None and ok:                                          # came back without an error
            done.setdefault(path, None)                                      # kept at its first success
    return waiting, tuple(done)                                              # what waits; what was worked on

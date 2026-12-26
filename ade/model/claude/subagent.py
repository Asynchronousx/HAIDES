"""A subagent as Claude Code writes it: its meta file and its transcript's lines, in the model's words. Pure.

The meta file's shape is that of `tests/fixtures/subagent-meta-after-stop.json`. What it does not say, or says with
another type, is empty: the strip shows what there is.
"""
from __future__ import annotations

import json                                                                  # a tool call's input, as text
from typing import Iterable, Mapping                                         # the meta file, parsed lines

from ade.model.conversation import Subagent                                  # what a helper is
from ade.model.subagent import Item                                          # a piece of its view


def from_meta(agent: str, meta: Mapping[str, object] | None, written_at: float | None, place: str = "") -> Subagent:
    """The subagent `agent` by its meta file (None: missing or unreadable), its transcript's last write and where that
    transcript is. Only `finished: true` says it ended: the field is true or absent on 2.1.322, and anything else
    reads as not finished."""
    said = meta if isinstance(meta, Mapping) else {}                         # the meta file is an object
    kind, asked = (v if isinstance(v, str) else "" for v in (said.get("agentType"), said.get("description")))
    return Subagent(agent, kind, asked, said.get("finished") is True, written_at, place)  # display only


def _result_text(content: object) -> str:
    """A tool result's content as text: a string, or the `text` of its blocks joined by line ends."""
    if isinstance(content, str):                                             # the fixture's shape
        return content                                                       # as written
    blocks = [b for b in content if isinstance(b, Mapping)] if isinstance(content, list) else []  # its blocks
    return "\n".join(str(b.get("text", "")) for b in blocks if b.get("type") == "text")  # their text, else ""


def _user_items(content: object) -> list[Item]:
    """A `user` line: its prompt text, or the results of tool calls."""
    if isinstance(content, str):                                             # the prompt the subagent was given
        return [Item("prompt", content)] if content.strip() else []          # an empty one shows nothing
    out = []                                                                 # its blocks, in order
    for block in content if isinstance(content, list) else []:               # text, results
        if not isinstance(block, Mapping):                                   # not a block
            continue                                                         # nothing to show
        if block.get("type") == "tool_result":                               # a tool's answer
            out.append(Item("result", _result_text(block.get("content"))))   # its text
        elif block.get("type") == "text" and str(block.get("text", "")).strip():  # prompt text in blocks
            out.append(Item("prompt", str(block.get("text"))))               # as written
    return out                                                               # possibly empty


def _assistant_items(content: object) -> list[Item]:
    """An `assistant` line: its text and its tool calls (a call as its input in JSON); thinking is not shown."""
    out = []                                                                 # its blocks, in order
    for block in content if isinstance(content, list) else []:               # text, tool_use, thinking
        if not isinstance(block, Mapping):                                   # not a block
            continue                                                         # nothing to show
        if block.get("type") == "text" and str(block.get("text", "")).strip():  # the model's words
            out.append(Item("text", str(block.get("text"))))                 # as written
        elif block.get("type") == "tool_use":                                # a tool call
            name = block.get("name") if isinstance(block.get("name"), str) else None  # the tool's name
            out.append(Item("tool", json.dumps(block.get("input"), ensure_ascii=False, sort_keys=True), name))
    return out                                                               # possibly empty


def items(lines: Iterable[Mapping[str, object]]) -> tuple[Item, ...]:
    """Prompts, text, tool calls and results of a subagent's transcript, in order, for its read-only view.
    Meta lines and every other line type (system, permission mode, …) are not items."""
    out: list[Item] = []                                                     # the view's items
    for line in lines:                                                       # every line read
        message = line.get("message")                                        # the turn's message
        content = message.get("content") if isinstance(message, Mapping) else None  # string or blocks
        if line.get("isMeta") is True:                                       # a meta line
            continue                                                         # not shown
        if line.get("type") == "user":                                       # a prompt or tool results
            out += _user_items(content)                                      # in order
        elif line.get("type") == "assistant":                                # the model's text and calls
            out += _assistant_items(content)                                 # in order
    return tuple(out)                                                        # read-only

"""Pages the claude.ai artifacts connector published, as a transcript records them. Pure; imports nothing of the app.

A publish is a `tool_use` block in an assistant line, its tool named `<server>__publish_version` (or
`__publish_files`, `__create_from_type`, `__edit_version`: the server's part differs by install), and a `tool_result`
block in a later user line answering its `id`, without `is_error: true`, whose `content` is a list of
`{type: "text", text}` (the line's `toolUseResult` mirror when the block holds no list). One text holding
`https://claude.ai/`, parsed as JSON, is an object whose `url` starts so: the page, titled by its `title`, else by
its url. The shape is recorded for `publish_version` (`tests/fixtures/transcript-connector.json`, Claude Code
2.1.x); the three other tools' results are taken to be alike until one is recorded.

A call and its result come in two lines, often two reads of a growing file, so a run's digest keeps both halves cut
to what lists a page (`cut`): a call as `{type, id, name}`, never its `input` (it holds the whole page); a result as
`{tool_use_id, content: [{type: "text", text}]}`, its text holding the url and title only; each inside its line's
own shape. The pairing is made over the kept lines (`publish_ids`, `results`).
"""
from __future__ import annotations

import json                                                                  # a result's text
from typing import Iterable, Mapping                                         # parsed lines

PUBLISH_SUFFIXES = ("__publish_version", "__publish_files", "__create_from_type", "__edit_version")  # the four tools
PAGE_PREFIX = "https://claude.ai/"                                           # a page's link starts so


def _blocks(line: Mapping[str, object]) -> list[Mapping[str, object]]:
    """The blocks of a line's `message.content` when it is a list; none otherwise."""
    message = line.get("message")                                            # the turn
    content = message.get("content") if isinstance(message, Mapping) else None  # a string or a list of blocks
    return [b for b in content if isinstance(b, Mapping)] if isinstance(content, list) else []  # objects only


def calls(line: Mapping[str, object]) -> list[dict[str, str]]:
    """The publish calls of an assistant line, each cut to `{type, id, name}`."""
    if line.get("type") != "assistant":                                      # calls are the model's
        return []                                                            # a prompt, a result, a frame line
    return [{"type": "tool_use", "id": b["id"], "name": b["name"]} for b in _blocks(line)
            if b.get("type") == "tool_use" and isinstance(b.get("id"), str) and b["id"]  # a call with its id
            and isinstance(b.get("name"), str) and b["name"].endswith(PUBLISH_SUFFIXES)]  # of one of the four tools


def _page(texts: object) -> tuple[str, str] | None:
    """`(url, title)` from the first text of a result's list that holds a claude.ai link and parses to an object
    whose `url` is one; None when no text does."""
    for item in texts if isinstance(texts, list) else []:                    # `{type: "text", text}` each
        text = item.get("text") if isinstance(item, Mapping) and item.get("type") == "text" else None  # its words
        if not isinstance(text, str) or PAGE_PREFIX not in text:             # no link: never parsed (results are large)
            continue                                                         # the next text
        try:
            value = json.loads(text)                                         # the connector's answer
        except ValueError:                                                   # not JSON
            continue                                                         # no page here
        url = value.get("url") if isinstance(value, dict) else None          # an object's link
        if isinstance(url, str) and url.startswith(PAGE_PREFIX):             # a claude.ai page
            title = value.get("title")                                       # its title, when given
            return url, title if isinstance(title, str) and title else url   # untitled: its url
    return None                                                              # nothing that names a page


def results(line: Mapping[str, object]) -> list[tuple[str, str, str]]:
    """`(tool_use_id, url, title)` of every result block of a line that names a claude.ai page: not `is_error`, its
    `content` a list (else the line's `toolUseResult` list), one of its texts the page. Whatever call it answers."""
    out = []                                                                 # in the line's order
    for block in _blocks(line):                                              # each block
        call_id = block.get("tool_use_id")                                   # the call it answers
        if not isinstance(call_id, str) or not call_id or block.get("is_error") is True:  # no result, or refused
            continue                                                         # the next block
        texts = block.get("content")                                         # the API's own list
        page = _page(texts if isinstance(texts, list) else line.get("toolUseResult"))  # else Claude Code's mirror
        if page is not None:                                                 # a page named
            out.append((call_id, *page))                                     # with the call it answers
    return out                                                               # none for any other line


def publish_ids(lines: Iterable[Mapping[str, object]]) -> frozenset[str]:
    """The ids of every publish call among `lines` (whole or cut)."""
    return frozenset(c["id"] for line in lines for c in calls(line))         # what a result must answer


def cut(line: Mapping[str, object]) -> dict[str, object] | None:
    """The line cut to what lists a page, in its own shape (`{type, message: {content: [...]}}`): its publish calls
    and its page results only; None when it holds neither."""
    found = calls(line) or [{"tool_use_id": call_id, "content": [{"type": "text", "text": json.dumps(
        {"url": url, "title": title} if title != url else {"url": url})}]} for call_id, url, title in results(line)]
    return {"type": line.get("type"), "message": {"content": found}} if found else None  # kept, or nothing

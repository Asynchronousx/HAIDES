"""Pages the claude.ai artifacts connector published, listed among a session's artifacts
(`model.claude.connector_pages`, through `model.claude.transcript.artifacts` and `digest`).

The call and its result are the recorded shape (`tests/fixtures/transcript-connector.json`, Claude Code 2.1.x, one
`publish_version`); the three other tools' results are assumed alike until one is recorded. Every expected value is
written out here.
"""
import copy                                                                  # each case changes its own copy
import json                                                                  # the fixture; lines as bytes

import pytest                                                                # tables of cases

from ade.model.claude import connector_pages                                 # under test
from ade.model.claude.transcript import artifacts, digest                    # the list and the digest
from ade.model.conversation import Artifact                                  # a page a session published

from tests.unit.model.test_transcript import recorded                       # a fixture's (kind, line) pairs

(_, CALL), (_, RESULT) = recorded("transcript-connector.json")              # the recorded call and its result
URL, TITLE = "https://claude.ai/artifact/MadeUpSlug0000000000", "Made-up page"  # what the result says
PAGE = Artifact(TITLE, URL)                                                  # the page it lists
SUFFIXES = ("__publish_version", "__publish_files", "__create_from_type", "__edit_version")  # the four tools
SERVERS = ("mcp__claude-artifacts", "mcp__made-up-server")                   # the recorded server's part, and another


def call(name: str = "mcp__claude-artifacts__publish_version", call_id: str = "toolu_made_up_0001") -> dict:
    """The recorded call line, naming `name`, with the id `call_id`."""
    line = copy.deepcopy(CALL)                                               # the case's own copy
    line["message"]["content"][0].update(name=name, id=call_id)              # the call's tool and id
    return line                                                              # one assistant line


def result(text: "str | None" = None, call_id: str = "toolu_made_up_0001", where: str = "both", **block) -> dict:
    """The recorded result line answering `call_id`; `text` replaces the result's text, in the block's `content` and
    the line's `toolUseResult` (`where`: `both`, `block` alone, `line` alone); `block` sets the block's own keys."""
    line = copy.deepcopy(RESULT)                                             # the case's own copy
    first = line["message"]["content"][0]                                    # the `tool_result` block
    first.update(tool_use_id=call_id, **block)                               # the id it answers, its own keys
    if text is not None:                                                     # another text
        first["content"][0]["text"] = line["toolUseResult"][0]["text"] = text  # in both places
    if where == "block":                                                     # the block's list alone
        del line["toolUseResult"]                                            # no mirror on the line
    if where == "line":                                                      # the line's mirror alone
        del first["content"]                                                 # the block holds no list
    return line                                                              # one user line


def text(**fields) -> str:
    """A connector result's text: a JSON object."""
    return json.dumps(fields)                                                # as the connector answers


def raw(line: dict) -> bytes:
    """One complete line as `split_complete_lines` hands it."""
    return json.dumps(line).encode()                                         # JSON


def mappings(value):
    """Every mapping nested in `value`, itself included."""
    if isinstance(value, dict):                                              # one mapping
        yield value                                                          # itself
        for inner in value.values():                                         # and what it holds
            yield from mappings(inner)
    elif isinstance(value, (list, tuple)):                                   # a sequence
        for inner in value:                                                  # each item
            yield from mappings(inner)


@pytest.mark.parametrize("server", SERVERS)
@pytest.mark.parametrize("suffix", SUFFIXES)
def test_a_publish_of_each_tool_lists_its_page(server, suffix):
    # Catches: one of the four tools left out, or the server's part of the name matched as recorded (an install
    # names its server otherwise): a page the session published missing from Artifacts.
    assert artifacts([call(server + suffix), result()]) == (PAGE,)


@pytest.mark.parametrize("line", [
    result(is_error=True),                                                   # the connector refused
    {**result(where="block"), "message": {"role": "user", "content": [         # a string `content`, no mirror
        {"type": "tool_result", "tool_use_id": "toolu_made_up_0001", "content": RESULT["toolUseResult"][0]["text"]}]}},
], ids=["is_error", "string content"])
def test_a_refused_or_plain_text_result_lists_nothing(line):
    # Catches: a refusal (`is_error: true`) or a result whose content is a plain string listed as a page.
    assert artifacts([call(), line]) == ()


@pytest.mark.parametrize("answer", [
    "https://claude.ai/artifact/x {not json",                                # the url, but no JSON
    json.dumps(["https://claude.ai/artifact/x"]),                            # JSON, not an object
    text(title="made-up", link="https://claude.ai/artifact/x"),              # no `url`
    text(url="http://claude.ai/artifact/x", title="made-up https://claude.ai/ page"),  # not https
    text(url="https://claude.ai.example/artifact/x", title="made-up"),       # another host
], ids=["bad JSON", "not an object", "no url", "http", "another host"])
def test_a_result_without_a_claude_page_lists_nothing(answer):
    # Catches: a url read from a text that is no JSON object, from another key, or a link that is not claude.ai's
    # (`https://claude.ai.example/…` passes a prefix that lacks its last `/`).
    assert artifacts([call(), result(answer)]) == ()


@pytest.mark.parametrize("name", ["mcp__claude-artifacts__read_artifact", "mcp__claude-artifacts__list_artifacts",
                                  "mcp__claude-artifacts__get_artifact"])
def test_a_read_list_or_get_lists_nothing(name):
    # Catches: a page listed because the session only read, listed or looked it up (any tool name taken).
    assert artifacts([call(name), result()]) == ()


def test_a_result_without_its_call_lists_nothing():
    # Catches: a result listed by its text alone, whatever call it answers (or none).
    assert artifacts([call(call_id="toolu_made_up_0002"), result()]) == ()   # another call's id
    assert artifacts([result()]) == ()                                       # no call at all


def test_one_url_both_kinds_first_place_latest_title():
    # Catches: a page listed twice when a `frame-link` line and a connector publish name the same url, moved to its
    # last place, or kept with its first title; a page with no title left out.
    frame = {"type": "frame-link", "frameUrl": URL, "title": "made-up first title"}  # the same url first
    other = {"type": "frame-link", "frameUrl": "https://claude.ai/made-up-other", "title": "made-up other"}
    assert artifacts([frame, other, call(), result()]) == (PAGE, Artifact("made-up other", "https://claude.ai/made-up-other"))
    later = {**frame, "title": "made-up later title"}                        # the frame line after the publish
    assert artifacts([call(), result(), later]) == (Artifact("made-up later title", URL),)
    assert artifacts([call(), result(text(url=URL))]) == (Artifact(URL, URL),)  # no title: the url


def test_call_and_result_in_two_digests_keep_only_what_lists_the_page(monkeypatch):
    # Catches: the pair lost when its call and result come in two reads; a call kept whole (its `input` holds the
    # whole page); a large tool result parsed although it holds no claude.ai link.
    parsed = []                                                              # every text given to `json.loads`
    loads = json.loads                                                       # the real one
    monkeypatch.setattr(json, "loads", lambda s, *a, **k: parsed.append(s) or loads(s, *a, **k))
    plain = text(url="https://example.invalid/made-up", note="made-up " * 50)  # a text with no claude.ai link
    first, second = digest([raw(call())]), digest([raw(result()), raw(result(plain, call_id="toolu_made_up_0009"))])
    assert artifacts(first.links + second.links) == (PAGE,)                  # listed across the two reads
    assert not [m for m in mappings(first.links + second.links) if "input" in m]  # the page's text never kept
    assert plain not in parsed                                               # never parsed
    assert first.links == ({"type": "assistant", "message": {"content": [
        {"type": "tool_use", "id": "toolu_made_up_0001", "name": "mcp__claude-artifacts__publish_version"}]}},)
    assert second.links == ({"type": "user", "message": {"content": [{"tool_use_id": "toolu_made_up_0001", "content": [
        {"type": "text", "text": json.dumps({"url": URL, "title": TITLE})}]}]}},)  # the url and title only


@pytest.mark.parametrize("where", ["block", "line"])
def test_the_blocks_content_or_else_the_lines_mirror(where):
    # Catches: a rule that reads only one of the two places a result's list is recorded in (the block's `content`,
    # the line's `toolUseResult` when the block has no list).
    assert artifacts([call(), result(where=where)]) == (PAGE,)
    assert artifacts(digest([raw(call())]).links + digest([raw(result(where=where))]).links) == (PAGE,)  # digested


def test_the_cut_line_of_anything_else_is_none():
    # Catches: a prompt, an edit or a frame line kept as a connector line (the digest would keep every line).
    edit = {"type": "assistant", "message": {"content": [{"type": "tool_use", "id": "t1", "name": "Edit",
                                                          "input": {"file_path": "/home/user/a.py"}}]}}
    for line in (edit, {"type": "user", "message": {"content": "made-up"}}, {"type": "frame-link", "frameUrl": URL}):
        assert connector_pages.cut(line) is None

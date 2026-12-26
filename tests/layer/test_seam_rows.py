"""A row's answer through the seam (gate 9): a mapping of string keys to JSON values, or None,
passed on as given under the row's `layer`; the core reads one key of it, `search`, which the sessions' filter
matches, and writes one, `failed`, on a row whose layer raised or answered what is not an answer, said once per
row and exception type, by the type's name. Every package is planted under a made-up name; every expected value is
written out here.
"""
import asyncio                                                               # the use cases are async
import importlib                                                             # the planted package, as imported
from dataclasses import replace                                              # a row with an answer

import pytest                                                                # parametrised cases

from ade.model import layer_answer, search                                   # what an answer is; the filter
from ade.model.claude.entry import row_from_entry                            # what a read gives
from tests.layer.planted import WELL, WELL_FILES, layers, plant, said, started  # made-up packages; the wiring
from tests.usecases.rig import entry                                         # list entries in the recorded shape

ROWS = [entry("0000000a"), entry("0000000b")]                                # two made-up sessions
SID_A, SID_B = "00000000-0000-4000-8000-00000000000a", "00000000-0000-4000-8000-00000000000b"  # as the rig writes them
NESTED = {"search": "made-up-word", "deep": {"list": [1, 2.5, None, True, "x"], "more": {}}, "unknown": "kept"}


async def polled(backend, times: int) -> None:
    """`times` more reads of the list."""
    for _ in range(times):                                                   # one after another
        await backend.sessions.poll_once()                                   # a poll


def test_an_answer_is_passed_on_as_given(tmp_path, monkeypatch):
    # Catches: a key the core does not know dropped, a nested value flattened or copied wrong, a None turned into {}.
    plant(tmp_path, monkeypatch, "made_up_given_layer", WELL + f"ANSWERS[{SID_A!r}] = {NESTED!r}\n", WELL_FILES)
    backend = asyncio.run(started(tmp_path, monkeypatch, "made_up_given_layer", ROWS))
    assert layers(backend) == {"0000000a": NESTED, "0000000b": None}         # exactly as answered


def test_a_raise_gives_that_row_failed_alone_said_once_per_row_and_type(tmp_path, monkeypatch):
    # Catches: a layer's raise that empties the list or another row, the exception's text logged (it may carry a
    # path), or the same failure said again at every poll.
    source = WELL + (f"ANSWERS[{SID_A!r}] = {{'search': 'fine'}}\n"
                     f"ANSWERS[{SID_B!r}] = RuntimeError('made-up text /home/user/secret.txt')\n")  # B raises
    plant(tmp_path, monkeypatch, "made_up_raising_layer", source, WELL_FILES)
    async def body():
        backend = await started(tmp_path, monkeypatch, "made_up_raising_layer", ROWS)  # the first read
        await polled(backend, 3)                                             # three more
        first = layers(backend)                                              # as pushed
        importlib.import_module("made_up_raising_layer").ANSWERS[SID_B] = ValueError("made-up other")  # another type
        await polled(backend, 2)                                             # two more
        return backend, first
    backend, first = asyncio.run(body())
    assert first == {"0000000a": {"search": "fine"}, "0000000b": {"failed": True}}  # that row alone, and nothing else
    assert layers(backend)["0000000b"] == {"failed": True}                   # still
    assert said(backend, "layer.failed") == [{"session": "0000000b", "error": "RuntimeError"},
                                             {"session": "0000000b", "error": "ValueError"}]  # once per type
    assert "secret" not in repr(backend.adapters.log.events)                 # never the text


@pytest.mark.parametrize("answer", ["'made-up text'", "[1, 2]", "{1: 'x'}", "{'x': object()}", "{'x': float('nan')}",
                                    "{'x': {'y': {1, 2}}}"])
def test_an_answer_that_is_no_mapping_of_json_values_is_treated_as_a_raise(tmp_path, monkeypatch, answer):
    # Catches: a value the page cannot read (or the state's push cannot write) passed on as an answer.
    plant(tmp_path, monkeypatch, "made_up_shapeless_layer", WELL + f"ANSWERS[{SID_A!r}] = {answer}\n", WELL_FILES)
    backend = asyncio.run(started(tmp_path, monkeypatch, "made_up_shapeless_layer", ROWS))
    assert layers(backend) == {"0000000a": {"failed": True}, "0000000b": None}  # that row, `failed` alone
    assert said(backend, "layer.failed") == [{"session": "0000000a", "error": "TypeError"}]  # once


@pytest.mark.parametrize("value, answer", [
    (None, True), ({}, True), ({"a": [1, "b", None, False, 2.5, {"c": []}]}, True), ({"a": (1, 2)}, True),
    ("text", False), ([], False), ({1: "a"}, False), ({"a": float("inf")}, False), ({"a": b"bytes"}, False),
    ({"a": {"b": set()}}, False)])
def test_what_an_answer_is(value, answer):
    # Catches: a mapping with a key that is not a string, a value JSON cannot carry, or another shape taken as one.
    assert layer_answer.is_answer(value) is answer


def test_an_answer_nested_without_end_is_not_one():
    # Catches: a loop of references that would never end, walked until the stack breaks.
    loop: dict = {}                                                          # a mapping that holds itself
    loop["self"] = loop                                                      # a loop
    assert layer_answer.is_answer(loop) is False and layer_answer.failed() == {"failed": True}


def test_search_is_matched_by_the_filter_and_nothing_else_of_the_answer():
    # Catches: the filter blind to the layer's word, or matching any other key or value of the answer.
    base = row_from_entry({"id": "0000000a", "kind": "background", "cwd": "/home/user/garden", "startedAt": 1,
                           "sessionId": SID_A, "name": "made-up parser", "state": "working", "pid": 1})
    row = replace(base, layer={"search": "dinner", "project": "kitchen", "other": ["supper"]})  # one word read
    assert [r.key for r in search.matching_rows([row], "dinner")] == ["0000000a"]  # the `search` word
    assert search.matching_rows([row], "kitchen") == () and search.matching_rows([row], "supper") == ()
    odd = replace(base, layer={"search": ["dinner"]})                        # a `search` that is no string
    assert search.matching_rows([odd], "dinner") == () and layer_answer.search_word(odd.layer) is None

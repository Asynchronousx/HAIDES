"""The paths a session worked on, and those of them it wrote (`model.worked_paths`, through
`model.claude.transcript.digest`): a file tool's call counts once its result came back without `is_error`. Every expected
value is written out here."""
import json                                                                  # lines as bytes

import pytest                                                                # tables of cases

from ade.model.claude.reading import Reading, merge                          # as the app reads a transcript
from ade.model.claude.transcript import Digest, digest                       # what a run of lines says
from ade.model.worked_paths import WORK_FIELDS, settle, work_calls, work_results  # under test


def call(call_id: str, name: str, **tool_input) -> dict:
    """An assistant line holding one tool call."""
    return {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "tool_use", "id": call_id, "name": name, "input": tool_input}]}}


def result(call_id: str, error: bool = False) -> dict:
    """A user line holding the call's result; a refusal carries `is_error`."""
    block = {"type": "tool_result", "tool_use_id": call_id, "content": "made-up result"}  # the API's shape
    return {"type": "user", "message": {"role": "user", "content": [{**block, "is_error": True} if error else block]}}


def worked(*runs: list) -> tuple:
    """The paths worked on after each run of lines was digested and settled in turn."""
    pending, paths = {}, ()                                                  # nothing seen yet
    for lines in runs:                                                       # one read each
        found = digest([json.dumps(line).encode() for line in lines])        # as a worker thread does
        pending, paths = settle(pending, paths, found.work_calls, found.work_results)  # merged on the loop
    return paths                                                             # in order of first success


def written(*runs: list) -> tuple:
    """The files that are the session's own after the same runs."""
    facts = Reading()                                                        # nothing seen yet
    for lines in runs:                                                       # one read each
        merge(facts, digest([json.dumps(line).encode() for line in lines]), "made-up.jsonl")  # as the app does
    return facts.edited                                                      # in order of first success


def test_the_four_file_tools_count_once_they_succeed():
    # Catches: a file read, written, edited or a notebook edited left out (the clone explored by Read alone never
    # listed), or `NotebookEdit` read from `file_path` instead of its own field; a file that it only read called its own, or
    # a notebook it edited left to the others.
    lines = [call("t1", "Read", file_path="/home/user/clone-1/a.py"), result("t1"),
             call("t2", "Write", file_path="/home/user/clone-2/b.py"), result("t2"),
             call("t3", "Edit", file_path="/home/user/clone-3/c.py"), result("t3"),
             call("t4", "NotebookEdit", notebook_path="/home/user/clone-4/d.ipynb"), result("t4")]
    assert worked(lines) == ("/home/user/clone-1/a.py", "/home/user/clone-2/b.py", "/home/user/clone-3/c.py",
                             "/home/user/clone-4/d.ipynb")
    assert written(lines) == ("/home/user/clone-2/b.py", "/home/user/clone-3/c.py", "/home/user/clone-4/d.ipynb")
    assert WORK_FIELDS == {"Read": "file_path", "Write": "file_path", "Edit": "file_path",
                           "NotebookEdit": "notebook_path"}


@pytest.mark.parametrize("lines", [
    [call("t1", "Write", file_path="/home/user/secret-1/k.txt"), result("t1", error=True)],  # refused
    [call("t1", "Edit", file_path="/home/user/clone-1/a.py")],               # no result (yet)
    [call("t1", "Bash", command="cd /home/user/built-1 && make"), result("t1")],  # a command
    [call("t1", "Grep", pattern="x", path="/home/user/clone-1"), result("t1")],  # a search
    [call("t1", "Read"), result("t1")],                                      # no path
], ids=["is_error", "no result", "Bash", "Grep", "no path"])
def test_a_refused_unanswered_or_other_call_counts_nothing(lines):
    # Catches: a refused write listing its folder (a denied write to a private folder offered in Files), a call
    # counted before its result, or a command or search read as work on a file; a file that somebody else changed called the
    # session's own because the session asked to write it and was refused, or still waits for the answer.
    assert worked(lines) == written(lines) == ()


def test_call_and_result_in_two_digests_count_in_order_of_first_success():
    # Catches: a call lost when its result is read in the next piece or poll, or paths ordered by their calls
    # rather than by their first success.
    first = [call("t1", "Read", file_path="/home/user/a/x.py"), call("t2", "Write", file_path="/home/user/b/y.py")]
    second = [result("t2"), result("t1"), call("t3", "Read", file_path="/home/user/b/y.py"), result("t3")]
    assert worked(first, second) == ("/home/user/b/y.py", "/home/user/a/x.py")
    assert (written(first), written(first, second)) == ((), ("/home/user/b/y.py",))  # its own from the answer on


def test_the_digest_says_calls_and_results_and_defaults_to_none():
    # Catches: a digest that drops a call's id or path, or a `Digest` built without the two fields no longer equal
    # to the digest of no lines.
    found = digest([json.dumps(call("t1", "Read", file_path="/home/user/a/x.py")).encode(),
                    json.dumps(result("t9", error=True)).encode()])
    assert (found.work_calls, found.work_results) == ((("t1", "/home/user/a/x.py"),), (("t9", False),))
    assert work_calls(call("t2", "Edit", file_path="/home/user/a/z.py")) == [("t2", "/home/user/a/z.py")]
    assert work_results(result("t2")) == [("t2", True)]
    assert digest([]) == Digest(prompt=False, links=(), mode=None, cwds=(), problem=None)

"""`model.claude.transcript.digest`: what a run of complete raw lines says, from the lines alone, so that a
worker thread can parse one piece of a large file while the loop merges the previous one. Every expected value is
written out here."""
import json                                                                  # made-up lines

from ade.model.claude.reading import Reading, merge                          # piece by piece
from ade.model.claude.transcript import Digest, digest                       # under test
from ade.model.conversation import LastTurn, answered                                  # the last turn

PROMPT = {"type": "user", "message": {"role": "user", "content": "made-up prompt"}, "cwd": "/home/user/a"}
EDIT_A = {"type": "assistant", "cwd": "/home/user/a", "message": {"role": "assistant", "content": [
    {"type": "tool_use", "id": "t1", "name": "Edit", "input": {"file_path": "/home/user/a/x.py"}}]}}
EDIT_B = {"type": "assistant", "cwd": "/home/user/b", "message": {"role": "assistant", "content": [
    {"type": "tool_use", "id": "t2", "name": "Write", "input": {"file_path": "/home/user/a/y.py"}}]}}
PAGE = {"type": "frame-link", "frameUrl": "https://example.invalid/p", "title": "made-up page"}
COUNT = {"type": "frame-link", "artifactCount": 2}                           # most such lines carry only a count
MODE_1, MODE_2 = {"type": "permission-mode", "permissionMode": "auto"}, {"type": "permission-mode", "permissionMode": "plan"}


def raw(line: dict) -> bytes:
    """One complete line, without its end (as `split_complete_lines` hands it)."""
    return json.dumps(line).encode()                                         # JSON


def test_a_run_of_lines_gives_every_fact_in_order():
    # Catches: a fact of the one-pass read lost or reordered once the read is cut in pieces (a call's place, the last
    # mode, a page line, a folder), or a bad line ending the run.
    lines = [raw(EDIT_B), raw(PROMPT), b"{not json", raw(EDIT_A), raw(MODE_1), raw(EDIT_B), raw(PAGE), raw(COUNT),
             raw(MODE_2), b"[1, 2]"]                                         # two lines that are not objects
    found = digest(lines)
    assert (found.prompt, found.links, found.mode, found.cwds) == (True, (PAGE,), "plan", ("/home/user/b", "/home/user/a"))
    assert found.writes == (("t2", "/home/user/a/y.py"), ("t1", "/home/user/a/x.py"), ("t2", "/home/user/a/y.py"))
    assert found.problem is not None and found.problem.raw == b"{not json"   # the first bad line, kept raw


def test_an_empty_run_says_nothing():
    # Catches: a digest of no lines that invents a fact (a prompt, a mode) the merge would then keep.
    assert digest([]) == Digest(prompt=False, links=(), mode=None, cwds=(), problem=None)


def turn(kind: str, content, at: object = "2026-11-12T18:56:40.500Z", **more) -> bytes:
    """One turn, complete, written at that time (2026-11-12T18:56:40.5Z is 1794509800500 ms)."""
    line = {"type": kind, "message": {"role": kind, "content": content}, **more}
    return raw(line if at is None else {**line, "timestamp": at})            # as the file holds it


STOP = [{"type": "text", "text": "[Request interrupted by user]"}]           # the line Esc writes
SAID = [{"type": "text", "text": "made-up answer"}]                          # an answer


def test_the_last_turn_says_when_and_whether_the_person_stopped_it():
    # Catches: the time of a line that is no turn taken for the turn's, a subagent's line, a quoted or an answered
    # «interrupted» read as a stop, or a time that is not one ending the read.
    note = raw({"type": "system", "content": "made-up", "timestamp": "2027-01-01T00:00:00.000Z"})
    at = 1794509800500                                                       # the turns' time, milliseconds
    assert digest([turn("user", "made-up"), turn("user", STOP), note]).last == LastTurn(at, True)
    assert digest([turn("user", STOP), turn("assistant", SAID)]).last == LastTurn(at, False)  # gone on since
    assert digest([turn("assistant", SAID), turn("user", STOP, isSidechain=True)]).last == LastTurn(at, False)
    assert digest([turn("assistant", STOP)]).last == LastTurn(at, False)     # the model's own words are no stop
    assert digest([turn("user", "why [Request interrupted by user]?")]).last == LastTurn(at, False)  # quoted
    assert digest([turn("user", "[Request interrupted by user for tool use]")]).last == LastTurn(at, True)  # a string
    assert [digest([turn("user", SAID, t)]).last for t in (None, "yesterday", 5)] == [LastTurn(None, False)] * 3
    assert digest([note]).last is None                                       # no turn


def test_the_last_answer_is_the_models_own_and_kept_from_piece_to_piece():
    # Catches: what a `/compact` writes (a summary, the command, its output: all `user` lines), a subagent's words or
    # Claude Code's own «No response requested.» taken for an answer, or an answer forgotten by the next piece.
    early, late = "2026-12-25T04:41:07.814Z", "2026-12-25T04:41:24.160Z"
    facts = Reading()
    merge(facts, digest([turn("user", SAID, late)]), "made-up.jsonl")
    assert facts.answer is None
    merge(facts, digest([turn("assistant", SAID, early)]), "made-up.jsonl")
    answer = facts.answer
    assert answer is not None and answer.at_ms == 1798173667814
    merge(facts, digest([turn("user", SAID, late), turn("assistant", SAID, late, isSidechain=True),
                         turn("assistant", [{"type": "text", "text": "No response requested."}], late)]), "made-up.jsonl")
    assert facts.answer == answer and facts.last.at_ms > answer.at_ms
    assert [answered(one, 1798173672732) for one in (None, answer, facts.last, LastTurn(None, False))] == [
        False, False, True, None]


def test_the_last_turn_is_kept_from_piece_to_piece():
    # Catches: a piece with no turn (a page, a mode) forgetting how the conversation stands, or the first piece's kept.
    facts = Reading()                                                        # nothing read yet
    stands = []                                                              # after each piece
    for piece in ([turn("assistant", SAID)], [turn("user", STOP)], [raw(MODE_1)], [turn("user", "made-up")]):
        merge(facts, digest(piece), "made-up.jsonl")                         # one more piece
        stands.append(facts.last.stopped)                                    # stopped, or not
    assert stands == [False, True, True, False]                              # as the last turn says

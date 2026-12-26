"""A transcript read piece by piece: what it said up to an offset, and how one more piece adds to it; and what its start
says of how the conversation began. Pure.

What was said is kept as the facts the rules need, never as the lines themselves: a transcript can be large. Each
function that parses shares nothing, so a worker thread may run it.
"""
from __future__ import annotations

from dataclasses import dataclass, field                                     # what one file said
from typing import Mapping                                                   # parsed lines

from ade.model.claude.transcript import (Digest, TranscriptShapeError, artifacts, digest, first_prompt,  # the rules
                                         has_prompt, in_form, last_text, parse_line, split_complete_lines)
from ade.model.conversation import Artifact, LastTurn                        # a page; the last turn
from ade.model.path_form import LINUX, inner                                 # a path's written forms
from ade.model.resumable import Opening                                      # how a conversation began
from ade.model.state import Problem                                          # a line that did not parse
from ade.model.worked_paths import settle                                    # calls paired with their results

RAW_MAX_CHARS = 2000                                                         # what a problem shows of a line


@dataclass
class Reading:
    """What one transcript said up to `offset`; `tail` is a cut last line, kept for the next read."""
    offset: int = 0                                                          # bytes read
    tail: bytes = b""                                                        # an incomplete last line
    prompt: bool = False                                                     # a prompt was seen
    unwritten: dict[str, str] = field(default_factory=dict)                  # calls that write a file, with no result yet
    edited: tuple[str, ...] = ()                                             # files written, in order of first success
    links: list[Mapping[str, object]] = field(default_factory=list)          # frame lines; connector halves, cut
    mode: str | None = None                                                  # the last permission mode
    cwds: dict[str, None] = field(default_factory=dict)                      # the folders its lines ran in
    problem: Problem | None = None                                           # the first line that did not parse
    turns: int = 0                                                           # its `user` and `assistant` lines
    pending: dict[str, str] = field(default_factory=dict)                    # file tools' calls with no result yet
    worked: tuple[str, ...] = ()                                             # paths worked on, in order of first success
    last: LastTurn | None = None                                             # the last turn so far
    answer: LastTurn | None = None                                           # the model's last one so far


def digested(tail: bytes, data: bytes, host: str = LINUX) -> tuple[Digest, bytes]:
    """In a worker thread: the complete lines of `tail + data` digested, each path in the inner form of `host`'s
    (`model.path_form`), and the cut last line for the next piece."""
    lines, rest = split_complete_lines(tail + data)                          # a line cut between pieces stays whole
    return in_form(digest(lines), host), rest                                # what they say; what waits


def parsed(tail: bytes, data: bytes, name: str) -> tuple[list[Mapping[str, object]], bytes]:
    """In a worker thread: the complete lines of `tail + data` parsed (a subagent's view), and the cut last line; a
    line that does not parse raises `ValueError` naming the file (never skipped in silence)."""
    lines, rest = split_complete_lines(tail + data)                          # complete lines only
    out = []                                                                 # the lines that read
    for raw in lines:                                                        # each line
        try:
            out.append(parse_line(raw))                                      # a JSON object
        except TranscriptShapeError as error:                                # not one: said in the view
            raise ValueError(f"{name}: {error.reason}") from error           # named
    return out, rest                                                         # parsed; what waits


def cover(data: bytes, start: int) -> list[str]:
    """In a worker thread: the cover of a file's end read from `start` (its first line dropped when the read did not
    begin at 0: it is cut)."""
    lines, _rest = split_complete_lines(data)                                # complete lines; a line being written waits
    return last_text(lines[1:] if start else lines)                          # the conversation's last words


def merge(facts: Reading, found: Digest, name: str) -> None:
    """Add what one piece said to what the file said so far, each fact as its rule keeps it (on the loop)."""
    facts.prompt = facts.prompt or found.prompt                              # once seen, a prompt stays seen
    facts.unwritten, facts.edited = settle(facts.unwritten, facts.edited, found.writes, found.work_results)  # its own files
    facts.links.extend(found.links)                                          # kept whole: titles merge by the rule
    facts.mode = found.mode or facts.mode                                    # the last one wins
    facts.cwds.update(dict.fromkeys(found.cwds))                             # each folder once, first seen first
    facts.turns += found.turns                                               # the conversation's turns so far
    facts.last = found.last or facts.last                                    # the last one wins; a run with none changes nothing
    facts.answer = found.answer or facts.answer                              # as that one
    facts.pending, facts.worked = settle(facts.pending, facts.worked, found.work_calls, found.work_results)  # paired
    if facts.problem is None and found.problem is not None:                  # the first line that did not parse
        facts.problem = Problem(kind="transcript", message=f"{name}: {found.problem.reason}",
                                raw=found.problem.raw.decode("utf-8", "replace")[:RAW_MAX_CHARS])  # kept, raw


def pages(facts: Reading) -> tuple[Artifact, ...]:
    """The pages the lines published so far."""
    return artifacts(facts.links)                                            # titles merged by the rule


def opening(session_id: str, start: bytes, written_at: float | None, host: str = LINUX) -> Opening:
    """What the start of a transcript says (at most `model.claude.transcript.START_READ_BYTES` of it; its cut last line
    dropped): the first `cwd` a line records (in the inner form of `host`'s paths) and the first prompt's opening words,
    read until both are known. A line that does not parse gives nothing. Shares nothing: a worker thread may run it."""
    cwd, prompt = None, None                                                 # nothing seen yet
    for raw in split_complete_lines(start)[0]:                               # each complete line, from the start
        try:
            line = parse_line(raw)                                           # one JSON object
        except TranscriptShapeError:                                         # cut or damaged
            continue                                                         # gives nothing
        found = line.get("cwd")                                              # where the line ran
        cwd = cwd or (inner(found, host) if isinstance(found, str) and found else None)  # the first one wins
        prompt = prompt or (first_prompt([raw]) if has_prompt([line]) else None)  # the first prompt wins
        if cwd and prompt:                                                   # both known
            break                                                            # the rest is never parsed
    return Opening(session_id, cwd, prompt, written_at)                      # as read

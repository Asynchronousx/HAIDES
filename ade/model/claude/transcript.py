"""Transcript lines → a session's artifacts, its permission mode, whether it has had a prompt, and the file tools' calls
and results that say which paths it worked on and which it wrote (`model.worked_paths`). Pure.

The line shapes are those of `tests/fixtures/transcript-lines.json` (Claude Code 2.1.322); transcripts are not a
documented interface, so a line that does not parse is an error with a type, never skipped in silence.
`digest` says what a run of raw lines says, all the rules at once, so that one piece of a large file is parsed in a
worker thread. `last_text` gives a sleeping session's cover.
"""
from __future__ import annotations

import json                                                                  # one line, one object
from dataclasses import dataclass, replace                                   # an artifact; a digest, its paths turned
from datetime import datetime                                                # when a line was written
from typing import Iterable, Mapping                                         # parsed lines in

from ade.model import worked_paths                                           # the paths worked on: a leaf
from ade.model.claude import connector_pages                                 # the connector's pages: a leaf
from ade.model.conversation import Artifact, LastTurn                        # a page it published; its last turn
from ade.model.path_form import inner                                        # a path's written forms: a leaf

COVER_LINES, COVER_BYTES = 40, 4096                                          # a cover's bounds
END_READ_BYTES = 256 * 1024                                                  # a cover's read from a file's end
START_READ_BYTES = 64 * 1024                                                 # the history's read from a file's start
PROMPT_SHOWN = 80                                                            # a first prompt's characters shown


class TranscriptShapeError(ValueError):
    """A complete line that is not a JSON object: the raw line is kept for the tab's note."""

    def __init__(self, reason: str, raw: bytes):
        """`reason` says what failed; `raw` is the line as read."""
        super().__init__(reason)                                             # the message
        self.reason, self.raw = reason, raw                                  # shown, never hidden


def split_complete_lines(buffer: bytes) -> tuple[list[bytes], bytes]:
    """The complete lines of what was read, and the cut tail to prepend to the next read (the files are
    append-only and re-read from the last offset). A line ends at `\\n` (a `\\r` before it is dropped); a
    line holding only spaces is no line at all and is left out."""
    *complete, tail = buffer.split(b"\n")                                    # the last piece has no line end yet
    lines = [line[:-1] if line.endswith(b"\r") else line for line in complete]  # without `\r\n`'s `\r`
    return [line for line in lines if line.strip()], tail                    # blank lines carry nothing


def parse_line(raw: bytes) -> Mapping[str, object]:
    """One complete line as a JSON object. Raises `TranscriptShapeError` for anything else."""
    try:                                                                     # JSON in UTF-8
        value = json.loads(raw)                                              # bytes are decoded as UTF-8
    except ValueError as error:                                              # not JSON, or not UTF-8
        raise TranscriptShapeError(f"not a JSON line: {error}", raw) from error  # the raw line kept
    if not isinstance(value, dict):                                          # a list, a string, a number
        raise TranscriptShapeError(f"not a JSON object: {type(value).__name__}", raw)  # the raw line kept
    return value                                                             # one line


def _content(line: Mapping[str, object]) -> object:
    """`message.content` of a line, or None when the line has no message object."""
    message = line.get("message")                                            # the model's or the person's turn
    return message.get("content") if isinstance(message, Mapping) else None  # a string or a list of blocks


def _blocks(content: object) -> list[Mapping[str, object]]:
    """The blocks of a list content (`text`, `tool_use`, `tool_result`, …); none for anything else."""
    return [b for b in content if isinstance(b, Mapping)] if isinstance(content, list) else []  # objects only


def _is_prompt(line: Mapping[str, object]) -> bool:
    """A `user` line that holds text someone gave (a string, or `text` blocks), and is neither a tool's result,
    nor a meta line, nor a subagent's sidechain."""
    if line.get("type") != "user" or line.get("isMeta") is True or line.get("isSidechain") is True:  # not a turn
        return False                                                         # of a person or a launch
    content = _content(line)                                                 # what was given
    if isinstance(content, str):                                             # a typed prompt (the fixture's shape)
        return bool(content.strip())                                         # an empty one is no prompt
    blocks = _blocks(content)                                                # pasted text, images, tool results
    if any(b.get("type") == "tool_result" for b in blocks):                  # a tool's result, not a prompt
        return False                                                         # (the fixture's `tool-result` line)
    return any(b.get("type") == "text" and str(b.get("text", "")).strip() for b in blocks)  # some text given


def has_prompt(lines: Iterable[Mapping[str, object]]) -> bool:
    """True when a prompt was given: a `user` line that is a person's or a launch's text, not a tool result nor a
    meta line (a session with none waits `blocked` for its first one)."""
    return any(_is_prompt(line) for line in lines)                           # one is enough


def _framed(line: Mapping[str, object]) -> list[tuple[str, str]]:
    """`(url, title)` of a `frame-link` line that carries a link (most carry only a count); a line with no title is
    titled by its link."""
    url = line.get("frameUrl") if line.get("type") == "frame-link" else None  # a published page's link
    if not isinstance(url, str) or not url:                                  # a count, or another line
        return []                                                            # no page
    title = line.get("title")                                                # its title, when given
    return [(url, title if isinstance(title, str) and title else url)]       # one page


def artifacts(lines: Iterable[Mapping[str, object]]) -> tuple[Artifact, ...]:
    """One entry per link among the `frame-link` lines and the connector's publishes (`connector_pages`: a
    result listed only when a publish call of its id is among `lines`), whole lines or cut ones (`digest`'s).

    A link published again, by either kind, keeps its first place and takes the latest title; a page with no title is
    titled by its link."""
    lines = list(lines)                                                      # walked twice: the calls first
    ids = connector_pages.publish_ids(lines)                                 # what a result must answer
    found: dict[str, str] = {}                                               # link → title, in first order
    for line in lines:                                                       # every line read
        pages = _framed(line) + [(url, title) for call_id, url, title in connector_pages.results(line)
                                 if call_id in ids]                          # a frame's page, a publish's pages
        for url, title in pages:                                             # in the line's order
            found[url] = title                                               # the latest title wins
    return tuple(Artifact(title, url) for url, title in found.items())       # one entry per link


def permission_mode(lines: Iterable[Mapping[str, object]]) -> str | None:
    """The `permissionMode` of the last `permission-mode` line, or None when there is none."""
    mode = None                                                              # nothing seen yet
    for line in lines:                                                       # every line read
        value = line.get("permissionMode") if line.get("type") == "permission-mode" else None  # only those lines
        if isinstance(value, str) and value:                                 # one that names a mode
            mode = value                                                     # the last one wins
    return mode                                                              # or None


@dataclass(frozen=True)
class Digest:
    """What a run of complete lines says (`digest`), from the lines alone; `usecases.transcripts` merges one per piece
    of a file into that file's facts."""
    prompt: bool                                                             # a prompt was seen
    links: tuple[Mapping[str, object], ...]                                  # `frame-link` lines whole, connector lines cut
    mode: str | None                                                         # the last permission mode, or None
    cwds: tuple[str, ...]                                                    # the folders its lines ran in, first seen first
    problem: TranscriptShapeError | None                                     # the first line that did not parse
    turns: int = 0                                                           # its `user` and `assistant` lines
    work_calls: tuple[tuple[str, str], ...] = ()                             # file tools' calls: (id, path)
    work_results: tuple[tuple[str, bool], ...] = ()                          # results: (the call's id, no error)
    writes: tuple[tuple[str, str], ...] = ()                                 # those of `work_calls` that write their file
    last: LastTurn | None = None                                             # its last turn, or None
    answer: LastTurn | None = None                                           # the last one of the model's, or None


def in_form(found: Digest, host: str) -> Digest:
    """`found` with each path it names (worked on, written, run in) in the inner form of `host`'s (`model.path_form`),
    two spellings of one path given once; what it was on a system whose paths have one spelling."""
    def turned(paths: Iterable[str]) -> tuple[str, ...]:
        """Each path in the one form, once, in order."""
        return tuple(dict.fromkeys(inner(path, host) for path in paths))     # two spellings: the first's place
    calls, writes = (tuple((call_id, inner(path, host)) for call_id, path in some)  # one path a call
                     for some in (found.work_calls, found.writes))           # those that write once more
    return replace(found, cwds=turned(found.cwds), work_calls=calls, writes=writes)  # the rest as it was


_TURN_TYPES = ("user", "assistant")                                          # the lines that are turns of a conversation
_INTERRUPTED = "[Request interrupted by user"                                # how Claude Code opens the line Esc writes
                                                                             # (alone, or with ` for tool use`)


_NO_ANSWER = "No response requested."                                        # written by Claude Code itself as it goes on
                                                                             # with a conversation that was cut short


def _answers(line: Mapping[str, object]) -> bool:
    """Whether a turn is an answer of the model's in the conversation itself."""
    if line.get("type") != "assistant" or line.get("isSidechain") is True:   # a person's, a tool's, a subagent's
        return False
    return [b.get("text") for b in _blocks(_content(line))] != [_NO_ANSWER]


def last_turn(line: Mapping[str, object] | None) -> LastTurn | None:
    """What a run's last turn says of itself: when it was written, and whether it is the line Claude Code writes for the
    person's Esc (a `user` line whose text begins so; one that only quotes it does not). None for no turn."""
    if line is None:                                                         # a run with no turn
        return None                                                          # says nothing of it
    content, at = _content(line), line.get("timestamp")                      # what was said; when
    texts = [content] if isinstance(content, str) else [b.get("text") for b in _blocks(content)]  # its words
    stopped = line.get("type") == "user" and any(isinstance(t, str) and t.startswith(_INTERRUPTED) for t in texts)  # Esc
    try:
        at_ms = int(datetime.fromisoformat(at).timestamp() * 1000) if isinstance(at, str) else None  # with its zone
    except ValueError:                                                       # not a date
        at_ms = None                                                         # not known
    return LastTurn(at_ms, stopped)                                          # as written


def digest(lines: Iterable[bytes]) -> Digest:
    """What a run of complete raw lines says, each fact by its own rule: whether a prompt was seen (`has_prompt`),
    the lines that publish a page (`frame-link` lines whole, a connector's publish calls and page results cut by
    `connector_pages.cut`), the last permission mode (`permission_mode`), the file tools' calls, those that write, and
    every result (`model.worked_paths`, paired over the reads), the folders (`cwd`), the turns (its
    `user` and `assistant` lines: the mark of «seen»; a `system` or `permission-mode` line is no turn), the last of them
    (a subagent's left out), and the first line that did not parse (`parse_line`), the lines after it still read (never
    skipped in silence). Shares nothing: a worker thread may run it."""
    prompt, mode, problem, turns = False, None, None, 0                      # nothing seen yet
    links: list[Mapping[str, object]] = []                                   # kept lines: titles merge by the rule
    cwds: dict[str, None] = {}                                               # ordered, each folder once
    calls: list[tuple[str, str]] = []                                        # file tools' calls, in order
    writes: list[tuple[str, str]] = []                                       # those that write
    results: list[tuple[str, bool]] = []                                     # every result, in order
    last: Mapping[str, object] | None = None                                 # the last turn's line, read once at the end
    answer: Mapping[str, object] | None = None                               # the last answer's, as well
    for raw in lines:                                                        # each complete line
        try:
            line = parse_line(raw)                                           # one JSON object
        except TranscriptShapeError as error:                                # not one
            problem = problem or error                                       # the first one is kept, raw
            continue                                                         # the rest is still read
        prompt = prompt or _is_prompt(line)                                  # once seen, a prompt stays seen
        turn = line.get("type") in _TURN_TYPES                               # a turn, or a line nobody answered
        turns += turn                                                        # one more
        last = line if turn and line.get("isSidechain") is not True else last  # the conversation's own
        answer = line if _answers(line) else answer                          # what was answered, not asked
        kept = line if _framed(line) else connector_pages.cut(line)          # a frame's page whole; a publish cut
        if kept is not None:                                                 # a line that lists a page, or half of one
            links.append(kept)                                               # kept
        mode = permission_mode([line]) or mode                               # the last one wins
        calls += worked_paths.work_calls(line)                               # a file read, written or edited
        writes += worked_paths.work_calls(line, worked_paths.WRITE_FIELDS)   # a file written or edited
        results += worked_paths.work_results(line)                           # whether each call came back
        cwd = line.get("cwd")                                                # where the line ran
        if isinstance(cwd, str) and cwd:                                     # one that names a folder
            cwds.setdefault(cwd, None)                                       # kept once
    return Digest(prompt, tuple(links), mode, tuple(cwds), problem, turns, tuple(calls), tuple(results), tuple(writes),
                  last_turn(last), last_turn(answer))                                          # the run's facts


def _said(line: Mapping[str, object]) -> tuple[bool, str] | None:
    """(the person's, its text) of a person's prompt (`_is_prompt`) or of the assistant's `text` blocks; None for any
    other line (a tool's call or result, thinking, a system, meta or subagent line)."""
    if line.get("isSidechain") is True:                                      # a subagent's line
        return None                                                          # not the conversation's
    content = _content(line)                                                 # what was said
    if _is_prompt(line):                                                     # a person's prompt
        texts = [content] if isinstance(content, str) else [str(b.get("text", "")) for b in _blocks(content)
                                                            if b.get("type") == "text"]  # typed, or pasted text
        return True, "\n".join(texts)                                       # the person's
    if line.get("type") != "assistant":                                      # a result, a system line, …
        return None                                                          # not shown
    texts = [str(b.get("text", "")) for b in _blocks(content) if b.get("type") == "text"]  # no thinking, no call
    text = "\n".join(t for t in texts if t.strip())                          # the answer's words
    return (False, text) if text.strip() else None                           # or nothing said


def _bounded(lines: list[str]) -> list[str]:
    """The newest of `lines` within `COVER_LINES` lines and `COVER_BYTES` bytes: the oldest lines go first; a last line
    longer than the bound keeps its end; no blank line on top."""
    out = lines[-COVER_LINES:]                                               # the newest lines
    while len(out) > 1 and len("\n".join(out).encode("utf-8")) > COVER_BYTES:  # past the bound in bytes
        out = out[1:]                                                        # the oldest goes
    if out and len(out[0].encode("utf-8")) > COVER_BYTES:                    # one line, longer than the bound
        out = [out[0].encode("utf-8")[-COVER_BYTES:].decode("utf-8", "ignore")]  # its end
    while out and not out[0]:                                                # a blank line between two turns, on top
        out = out[1:]                                                        # dropped
    return out                                                               # newest last


def last_text(lines: Iterable[bytes]) -> list[str]:
    """A sleeping session's cover: the conversation's last lines as plain text, the
    person's prompts each line after `> ` and the assistant's text as written, a blank line between two turns; no tool
    call, no tool result, no thinking, no system, meta or subagent line. A raw line that does not parse (the cut first
    line of a read from the file's end, a damaged line) gives nothing. At most `COVER_LINES` lines and `COVER_BYTES`
    bytes, the newest last. Shares nothing: a worker thread may run it."""
    out: list[str] = []                                                      # the text, oldest first
    for raw in lines:                                                        # each complete line
        try:
            said = _said(parse_line(raw))                                    # one JSON object, and what it says
        except TranscriptShapeError:                                         # cut or damaged
            continue                                                         # gives nothing
        if said is None:                                                     # not the person's nor the answer's
            continue                                                         # left out
        mine, text = said                                                    # who, and the words
        out += [""] if out else []                                           # a blank line between two turns
        out += [f"> {t}" if mine else t for t in text.strip("\n").split("\n")]  # line by line
    return _bounded(out)                                                     # within the bounds


def first_prompt(lines: Iterable[bytes]) -> str | None:
    """The opening words of a conversation's first prompt (for the history): the
    first line a person or a launch gave as a prompt (`_is_prompt`: no tool result, meta or subagent line), its text on
    one line (every run of white space one space), at most `PROMPT_SHOWN` characters, cut with `…`; None when no line
    of `lines` is one. A raw line that does not parse (the cut last line of a read from a file's start, a damaged line)
    gives nothing. Shares nothing: a worker thread may run it."""
    for raw in lines:                                                        # each complete line, from the start
        try:
            line = parse_line(raw)                                           # one JSON object
        except TranscriptShapeError:                                         # cut or damaged
            continue                                                         # gives nothing
        if not _is_prompt(line):                                             # not a prompt
            continue                                                         # the next line
        content = _content(line)                                             # typed, or text blocks
        text = content if isinstance(content, str) else " ".join(
            str(b.get("text", "")) for b in _blocks(content) if b.get("type") == "text")  # pasted text
        words = " ".join(text.split())                                       # one line
        return words if len(words) <= PROMPT_SHOWN else words[:PROMPT_SHOWN - 1].rstrip() + "…"  # its opening words
    return None                                                              # no prompt in this read

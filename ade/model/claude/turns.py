"""Claude Code's transcript, line by line, as the events of `model/turns`: what was asked, what was said last, when a
turn ended. Pure. The shapes are those of 2.1.357, seen in sessions of our own on 24 December 2026.

- a prompt is a `user` line whose content is text; a tool's result, a line that Claude Code wrote for the model
  (`isMeta`), a summary and a command of its own (`<command-name>`) are none;
- a skill, or a command of the person's own, that is typed (`/release`, `/init`) is one: it stands as
  `<command-message>` too, but with `origin.kind == "human"`, as every typed prompt: it begins a turn of the model's.
  Claude Code's own (`/compact`, `/context`, `/effort`) have no `origin`: it does them itself, and no turn follows that
  would ever end (records of sessions of our own, 25 December 2026);
- a pasted text stands inside `<pasted_content id="…">`;
- a turn ends with an `assistant` message whose `stop_reason` is no tool's, and then a `system` line `turn_duration`;
- one cut short ends with a `user` line `[Request interrupted by user…`, a failed one with an `isApiErrorMessage`;
- one cut short before its first word has no end: its prompt stays, and a line `last-prompt` with `rewound` names it as
  `cutUuid` (2.1.358);
- what a command of its own printed may stand a second time, for the model: `isMeta`, with `rowSource` `local`. A message
  of another session and a scheduled prompt are `isMeta` too, and begin a turn (2.1.358).

`turn_duration` comes after the Stop hooks: it stood after 130 of 131 turns that ended well and after none of 13 that
failed (2.1.358, 25 December 2026). `end_turn` alone does not say that a turn is over: a hook may still run.
"""
from __future__ import annotations

from typing import Iterable, Iterator, Mapping                               # lines; a line; its events

from ade.model.claude.transcript import last_turn                             # when a line was written
from ade.model.turns import Event, Told                                      # what a line tells

UNASKED = "bypassPermissions"                                                # a session that asks for no permission
_CUT = "[Request interrupted by user"                                        # Escape, or a refused tool
_COMMAND = ("<command-name>", "<command-message>")                           # `/…`: its own, or a skill
_ITS_OWN = ("<local-command-", "<bash-")                                     # what one printed; a line for the shell
_ENDS = ("end_turn", "stop_sequence", "max_tokens", "refusal")               # every stop that is no tool's


def events(line: Mapping[str, object], fresh: bool) -> Iterator[Event]:
    """What one line of the transcript tells; nothing, for most."""
    if line.get("isSidechain") is True:                                      # a subagent's
        return
    if isinstance(mode := line.get("permissionMode"), str):                  # on its own line, and on each prompt's
        yield Event(Told.FREEDOM, mode)
    kind = line.get("type")
    if kind == "system" and line.get("subtype") == "turn_duration":          # after the last words of a turn
        yield Event(Told.ENDED)
    elif kind == "user" and not line.get("isMeta") and not line.get("isCompactSummary"):
        yield from _user(_text(line), fresh, _by_hand(line))
    elif kind == "assistant":
        yield from _assistant(line, fresh)


def closed(newest_first: Iterable[object], since_ms: int) -> bool | None:
    """Whether the last turn is over, by the lines of the transcript from its end: the first one that tells decides.
    True: by itself (`turn_duration`, or an error's words); False: by its person's hand; None: a turn is under way
    (any other line that is the model's or for it), or it is not known. An end written before `since_ms`, the start of the
    session's process, says nothing: whatever ran beside that turn ended with the process before."""
    back: set[object] = set()                                                # the prompts that were taken back
    for line in newest_first:
        if not isinstance(line, Mapping):                                    # damaged, or still being written
            return None                                                      # nobody knows what it says
        if line.get("isSidechain") is True:                                  # a subagent's
            continue
        kind, over = line.get("type"), None
        if kind == "last-prompt" and line.get("rewound") is True:            # Escape before the first word: no end follows
            back.add(line.get("cutUuid") or "")                              # its prompt stands before this line
        if kind == "system" and line.get("subtype") == "turn_duration":      # after the last words of a turn
            over = True
        elif kind == "assistant" and line.get("isApiErrorMessage") is True:  # it failed: nothing else follows
            over = True
        elif kind == "user" and (_text(line).startswith(_CUT) or line.get("uuid") in back):
            over = False                                                     # a person pressed Escape
        elif kind not in ("user", "assistant") or _own(line, kind):          # a title, a hook's count; its own
            continue
        at = last_turn(line).at_ms
        return over if at is not None and at >= since_ms else None           # in this process
    return None                                                              # none of them told


def _own(line: Mapping[str, object], kind: object) -> bool:
    """Whether a line of the conversation is Claude Code's own: a command it does itself, what that printed, its words."""
    if kind == "assistant":
        return _made_up(line)
    if line.get("isMeta") is True and line.get("rowSource") == "local":      # what `/context` gives the model to read later
        return True
    return _does_itself(_text(line), _by_hand(line))


def _does_itself(text: str, hand: bool) -> bool:
    """Whether a `user` line's text begins no turn: `/context`, a line for the shell, what either printed."""
    return text.lstrip().startswith(_ITS_OWN if hand else (*_COMMAND, *_ITS_OWN))  # typed: a skill, for the model


def _made_up(line: Mapping[str, object]) -> bool:
    """Whether an `assistant` line holds Claude Code's own words, no model's."""
    message = line.get("message")
    return isinstance(message, Mapping) and message.get("model") == "<synthetic>"


def _user(text: str, fresh: bool, hand: bool) -> Iterator[Event]:
    """A prompt, or the mark of a turn cut short."""
    if text.startswith(_CUT):                                                # a person pressed Escape
        yield Event(Told.CUT)
    elif text.strip() and not _does_itself(text, hand):                      # for the model
        yield Event(Told.PROMPT, text, fresh=fresh, hand=hand)


def _by_hand(line: Mapping[str, object]) -> bool:
    """Whether a prompt was typed: Claude Code gives itself one when a task of its own has ended."""
    origin = line.get("origin")
    return isinstance(origin, Mapping) and origin.get("kind") == "human"


def _assistant(line: Mapping[str, object], fresh: bool) -> Iterator[Event]:
    """One part of a message: words, a tool's call, or the end of a turn."""
    message = line["message"] if isinstance(line.get("message"), Mapping) else {}  # another shape: at work
    text, stop = _text(line), message.get("stop_reason")
    if line.get("isApiErrorMessage") is True:                                # it failed: its words are an error's
        yield Event(Told.CUT)
    elif _made_up(line):                                                     # said by no model
        return
    elif stop in _ENDS:                                                      # the last message of a turn
        if text.strip():                                                     # its thinking stands on a line before
            yield Event(Told.WORDS, text, str(message.get("id") or ""), fresh=fresh)
        yield Event(Told.ENDED)
    else:                                                                    # a tool's call, or words before one
        yield Event(Told.WORK, fresh=fresh)


def _text(line: Mapping[str, object]) -> str:
    """The text of a line's message: its own, or its parts' of type `text`; empty for a tool's result."""
    message = line.get("message")
    content = message.get("content") if isinstance(message, Mapping) else None
    if isinstance(content, str):                                             # one text
        return content
    parts = content if isinstance(content, list) else ()                     # blocks
    if any(isinstance(one, Mapping) and one.get("type") == "tool_result" for one in parts):  # said by a tool
        return ""
    return "\n".join(one["text"] for one in parts if isinstance(one, Mapping) and one.get("type") == "text"
                     and isinstance(one.get("text"), str))

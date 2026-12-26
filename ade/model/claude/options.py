"""Everything else a background session of Claude Code was started with (`respawnFlags` of its job file, 2.1.358: every
option of its line, a value that begins with a dash joined by `=`), beside its mode, model and effort (`saved`): what
goes along when it goes on in another account, and what would not hold where a session of it is kept with other ones.
Pure.

An option that restricts is never lost without a word, and one that allows more never gained: of an option that is not
known here both are taken for true.
"""
from __future__ import annotations

import json                                                                  # inline settings
import re                                                                    # what an option looks like
from collections import Counter                                              # one option may stand twice
from typing import Iterable, Sequence                                        # options

from ade.model.claude.saved import NAMES, SKIPS                            # those that are read there

Options = tuple[tuple[str, ...], ...]                                        # each option, then its words

SETTINGS = "--settings"                                                      # a file, or settings in line
_OPTION = re.compile(r"(--?[A-Za-z][\w-]*)(?:=(.*))?", re.DOTALL)            # an option, with a value joined or none
_SPELT = {"--disallowed-tools": "--disallowedTools", "--allowed-tools": "--allowedTools"}  # two spellings of one
# which session it is, and where: said anew by the line it goes on with
_WHICH = frozenset({"--bg", "--background", "--resume", "-r", "--continue", "-c", "--fork-session", "--session-id",
                    "--name", "-n", "--worktree", "-w", "--tmux", "--from-pr", "--teleport"})
_LOOSENS = frozenset({"--allowedTools", "--add-dir", "--allow-dangerously-skip-permissions", "--mcp-config",
                      "--plugin-dir", "--plugin-url", "--chrome", "--ide", "--agents"})  # each only allows more
_TIGHTENS = frozenset({"--disallowedTools", "--strict-mcp-config", "--disable-slash-commands", "--safe-mode", "--bare",
                       "--restricted", "--no-chrome", "--max-budget-usd"})   # each only allows less
_NEITHER = frozenset({"--verbose", "--debug", "-d", "--debug-file", "--betas", "--fallback-model", "--autocompact",
                      "--ax-screen-reader", "--brief", "--prompt-suggestions", "--system-prompt-snapshot"})  # no matter
_SHOWN = frozenset({"--disallowedTools", "--allowedTools", "--tools", "--add-dir", "--agent"})  # with their words


def more(flags: object) -> Options | None:
    """The other options of `flags`, each with its words, as they are given again; None: another shape, nothing known."""
    if flags is None:                                                        # its file names none
        return ()                                                            # and it is woken with none
    if not isinstance(flags, list) or not all(isinstance(one, str) and "\0" not in one for one in flags):
        return None                                                          # not known
    found: list[tuple[str, ...]] = []                                        # in their order
    for word in flags:                                                       # each word
        option = _OPTION.fullmatch(word)                                     # an option, or a value
        if option is not None:                                               # one more
            name, value = _SPELT.get(option[1], option[1]), option[2]        # by one name
            found.append((name,) if value is None else (name, value))        # its first value
        elif not found:                                                      # a value of nothing
            return None                                                      # another shape
        else:
            found[-1] += (word,)                                             # one of the last option's
    apart = {*NAMES, SKIPS, *_WHICH}                                       # read elsewhere, or said anew
    return tuple(one for one in found if one[0] not in apart and not _ours(one))  # the rest


def given(options: Iterable[Sequence[str]]) -> tuple[str, ...]:
    """The options as words of a line; a value that begins with a dash is joined, or it would be read as an option."""
    line: list[str] = []                                                     # the words
    for name, *values in options:                                            # each option
        if len(values) == 1 and values[0].startswith("-"):                   # one such value
            line.append(f"{name}={values[0]}")                               # joined, as Claude Code keeps it
        else:
            line += [name, *values]                                          # as they are
    return tuple(line)


def unlike(now: Options, kept: Options) -> tuple[Options, Options]:
    """What would hold no more of a session that stands with `now` where it is woken with `kept`: the options that make a
    difference to what it may do (one that restricts or is not known, lost; one that allows more or is not known,
    gained), then those lost that only allowed more."""
    has, gets = Counter(now), Counter(kept)                                  # whatever their order
    lost, gained = tuple((has - gets).elements()), tuple((gets - has).elements())
    wider = [one for one in lost if one[0] not in _LOOSENS | _NEITHER]       # it could do more there
    wider += [one for one in gained if one[0] not in _TIGHTENS | _NEITHER]   # and there too
    return tuple(wider), tuple(one for one in lost if one[0] in _LOOSENS)    # and what it could not do there


def worded(option: Sequence[str]) -> str:
    """One option as a person reads it: its name, and which tools or folders; other values may hold a secret."""
    return " ".join(option if option[0] in _SHOWN else option[:1])           # its name alone


def _ours(option: tuple[str, ...]) -> bool:
    """Whether it is the inline settings the app itself starts a session with: the app gives its own again."""
    if option[0] != SETTINGS or len(option) != 2:                            # another one
        return False                                                         # its person's
    try:
        said = json.loads(option[1])                                         # in line
    except (ValueError, RecursionError):                                     # a file's path
        return False                                                         # its person's
    tree = said.get("worktree", {}) if isinstance(said, dict) else None      # where it edits
    return isinstance(tree, dict) and set(said) <= {"worktree", "theme"} and set(tree) <= {"bgIsolation"}

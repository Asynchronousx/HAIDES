"""What the window says of a coding CLI that is there and does not work: one that does not answer, one whose own check
line fails, one that cannot find the program it runs with. Pure; the words are the same for every CLI, and only what
mends it is told by who knows that CLI (`model.claude.supported`, `model.held.words`).

Each says which command it was, what became of it and the one thing to do next. That a CLI is not installed is another
verdict, never said of one that is there.
"""
from __future__ import annotations

import re                                                                    # the shells' sentences

from ade.model.command_line import NOT_THERE, CliResult                      # how a line ended
from ade.model.source import Verdict                                         # what is said
from ade.model.terminal.last_words import error, reason                      # which of its words say why
from ade.model.terminal.safe_text import one_line                            # a CLI's own words, made safe

SILENT, FAILS = "silent", "fails"                                            # the two cases, after the program's name
RUN = "run this in a terminal:"                                              # what comes before a command
_ENV = re.compile(r"\benv: (?:can't execute )?['‘\"]?([\w.+-]+)['’\"]?: No such file or directory")  # `#!/usr/bin/env`
_SHELL = re.compile(r"(?:^|[\s:])([\w.+-]+): (?:command )?not found$|command not found: ([\w.+-]+)$")  # sh, bash; zsh
_CMD = re.compile(r"^'([^']+)' is not recognized as an internal or external command")  # the third system's


def last_line(ran: CliResult) -> str:
    """What a line that failed said last, made safe: the last line that names an error, else the last one there is
    (`last_words.reason`); of what it printed as its errors, else of the rest. Empty when it said nothing."""
    return reason(_lines(ran))


def error_line(ran: CliResult) -> str:
    """The last line of the same that names an error, made safe; empty where none does. What comes before it may be the
    place in the program where it happened, and what comes after it the way there."""
    return error(_lines(ran))


def _lines(ran: CliResult) -> list[str]:
    """What it printed as its errors, else the rest, line by line, made safe: those that can be seen."""
    said = ([line for line in map(one_line, text.splitlines()) if line] for text in (ran.stderr, ran.stdout))
    return next(filter(None, said), [])                                      # its errors first


def lacks(ran: CliResult) -> str | None:
    """The program that a line could not find to run with (`node`, say), by the sentence of the system or of a shell;
    None: it failed for another reason, or says so in words not known here."""
    for line in map(one_line, f"{ran.stderr}\n{ran.stdout}".splitlines()):   # the sentence is not always the last
        found = _CMD.search(line) or (_ENV.search(line) or _SHELL.search(line) if ran.code == NOT_THERE else None)
        if found:                                                            # a shell's code goes with its sentence
            return next(filter(None, found.groups()))
    return None


def silent(cli: str, label: str, asked: str, seconds: float) -> Verdict:
    """The CLI `label`, whose program is `cli`, did not answer its line `asked` within `seconds`."""
    return Verdict(f"{cli}-{SILENT}",
                   f"{label} does not answer. It is asked again by itself. To see what it waits for, {RUN} {asked}",
                   f"{label} does not answer",
                   (f"`{asked}` did not end within {seconds:g} s.",
                    f"It is asked again by itself, and what you had is kept. To see what it waits for, {RUN}", asked))


def fails(cli: str, label: str, asked: str, ran: CliResult, mend: tuple[str, str] | None = None) -> Verdict:
    """The CLI `label` is there, and its line `asked` failed as `ran` says. `mend`: words before the line that mends it,
    and that line; None: nobody here knows one, and the line that failed is the one to run."""
    said, needs = last_line(ran), lacks(ran)                                 # its own words; what it misses
    how = f"`{asked}` " + (f"was ended by the system (signal {-ran.code})" if (ran.code or 0) < 0 else  # it crashed
                           f"failed with exit code {ran.code}") + (f": {said}" if said else " and printed nothing")
    way, line = mend or (f"To see the whole of it, {RUN}", asked)            # the one thing to do
    if needs is None:                                                        # it failed for a reason of its own
        return Verdict(f"{cli}-{FAILS}", f"{label} is there but does not work: {how}. {way} {line}",
                       f"{label} does not work here", (f"{how}.", way, line))
    first = f"It is there, but {needs}, which it runs with, is not on the PATH this app sees."
    return Verdict(f"{cli}-{FAILS}", f"{label} cannot find {needs}, which it runs with: {how}. {way} {line}",
                   f"{label} cannot find {needs}",
                   (first, f"{how}.", f"Put {needs} where this app finds it, or: {way[0].lower()}{way[1:]}", line))


def unstarted(cli: str, label: str, program: str, mend: tuple[str, str]) -> Verdict:
    """The system refused to start `program`, which is there: most often the first line of a script names a program that
    is not."""
    why = f"{program} is there, but the system could not start it"           # what is known
    way, line = mend
    return Verdict(f"{cli}-{FAILS}", f"{label}: {why}. {way} {line}", f"{label} could not be started",
                   (f"{why}: what it runs with may be missing.", way, line))

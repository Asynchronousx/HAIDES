"""How a coding CLI goes on with a whole conversation on another of its accounts, as its file says it: the table `[carry]`
(`model/cli_description`). Pure.

- **`file`**: where the CLI keeps what was said in a session, below its account's folder: `sessions/*/*_{id}.jsonl`. It is
  looked for by its name alone and never read, copied or written by the app.
- **`line`**: what starts a session of the other account with the whole conversation in that file, which the CLI leaves
  as it was: `["--fork", "{file}"]`.

A CLI that cannot do it whole has no such table, and its sessions stay on the account they were started on.
"""
from __future__ import annotations

import re                                                                    # the form of the path
from dataclasses import dataclass                                            # the table
from typing import Callable                                                  # the checks of the file's own reader

_PART = r"(?!\.+(?:/|$))[A-Za-z0-9._*-]*(?:\{id\})?[A-Za-z0-9._*-]*"         # a name, `*` for any, never `..`
FILE = re.compile(rf"(?=[^{{}}]*\{{id\}}[^{{}}]*$)(?!.*//)(?!/){_PART}(?:/{_PART}){{0,7}}(?<!/)")  # the id in it once


@dataclass(frozen=True)
class Carry:
    """The table."""
    file: str                                                                # the file's path, `{id}` and `*` in it
    line: tuple[str, ...]                                                    # what follows the program, `{file}` in it


def carry_of(table, line: Callable, matching: Callable) -> Carry | None:
    """The table `[carry]`, or None where there is none. `table`, `line` and `matching` are the reader's own: a table
    whose keys are taken once, the check of a list of arguments and of one text (`model/cli_description`)."""
    if table is None:                                                        # its sessions stay where they are
        return None
    carry = Carry(table.take("file", matching(FILE, "the path of a file below the account's folder, with `{id}` in it")),
                  table.take("line", line("file")))                          # the two of them, or it is refused
    table.done()                                                             # nothing else in it
    return carry


def why_not(described) -> tuple[str, str] | None:
    """What a description (`model/cli_description.Description`) with this table lacks, the key and the reason; None:
    nothing."""
    if described.carry is None:                                              # nothing is asked of it
        return None
    if described.account.variable is None:                                   # there is one account of it, ever
        return "carry", "needs the variable of [account]: without it there is no other account to go on with"
    if described.resume is None:                                             # nor could the first one come back
        return "carry", "needs an id and `resume`: a session is looked for, and opened again, by them"
    return None


def carried(line: tuple[str, ...], file: str) -> tuple[str, ...]:
    """The arguments of the line with the file's path in its place, whatever signs that path holds."""
    if "\0" in file:                                                         # it would end the argument early
        raise ValueError("an argument cannot hold a NUL character")          # refused before anything starts
    return tuple(one.replace("{file}", file) for one in line)                # in the argument it stands in, never split

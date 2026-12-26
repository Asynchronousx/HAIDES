"""The person's own environment, as their login shell sets it: what the shell printed, read, and
merged with the process's own. Pure: bytes and mappings in, a mapping out.

A program started from the desktop's launcher does not get the login shell's `PATH` (where `claude` is, on this
machine `~/.local/bin`, set by an interactive shell only). The shell's mode runs the person's shell once and has it
print its environment NUL-separated between two markers of this module's own (`adapters/login_env`):

    <whatever the shell's start prints> BEGIN \\n NAME=value \\0 NAME=value \\0 … \\n END \\n <whatever follows>

What is printed outside the markers (a banner, a greeting) is dropped; a block between both markers counts whatever
the shell's exit code. A value may hold a line break (the separator is NUL, which no value can hold).

The merge: `PATH` is the login shell's entries, then the process's own entries that are not among them, none twice
(an empty entry, which names the current folder, is dropped); every other name keeps the process's value when it has
one and takes the login shell's when it has none, except the names that describe the shell's own process
(`SHELL_OWN`: its folder, its depth, its last command), which are never taken.
"""
from __future__ import annotations

from typing import Mapping                                                   # an environment

BEGIN = "ade-login-environment-7f3a2c-begin"                                 # before the block
END = "ade-login-environment-7f3a2c-end"                                     # after it
SEPARATOR = ":"                                                              # between a PATH's entries (POSIX)
SHELL_OWN = frozenset({"PWD", "OLDPWD", "SHLVL", "_"})                       # the shell's process, not the person's


def parsed(printed: bytes) -> dict[str, str] | None:
    """The environment between the two markers of `printed`, or None when either marker is missing. Entries are
    decoded as the process's own environment is (UTF-8, undecodable bytes kept as surrogates); one without `=` is
    dropped."""
    begin, end = f"{BEGIN}\n".encode(), f"\n{END}\n".encode()                # each on a line of its own
    start = printed.find(begin)                                              # the first block
    if start < 0:                                                            # no block at all
        return None                                                          # nothing read
    body = start + len(begin)                                                # the block's first byte
    stop = printed.find(end, body)                                           # the block's end
    if stop < 0:                                                             # cut, or never ended
        return None                                                          # nothing read
    found = {}                                                               # name → value
    for entry in printed[body:stop].split(b"\0"):                            # NUL-separated
        name, sign, value = entry.decode("utf-8", "surrogateescape").partition("=")  # the first `=` splits
        if name and sign:                                                    # an entry, not the empty last one
            found[name] = value                                              # the last of a name wins
    return found                                                             # read


def merged(own: Mapping[str, str], login: Mapping[str, str]) -> dict[str, str]:
    """The process's environment `own` with the login shell's `login` merged in (the module's rule)."""
    out = {name: value for name, value in login.items() if name not in SHELL_OWN}  # the shell's, its own names out
    out.update(own)                                                          # the process's values win
    if "PATH" in own or "PATH" in login:                                     # a PATH on either side
        out["PATH"] = joined_path(login.get("PATH", ""), own.get("PATH", ""))  # the login shell's first
    return out                                                               # a new mapping


def joined_path(first: str, then: str, separator: str = SEPARATOR) -> str:
    """`first`'s entries, then `then`'s that are not among them, none twice and none empty; `separator` is what stands
    between two of them on the host whose PATH it is."""
    entries: list[str] = []                                                  # in order
    for entry in first.split(separator) + then.split(separator):             # both, the first one first
        if entry and entry not in entries:                                   # not empty, not seen
            entries.append(entry)                                            # kept
    return separator.join(entries)                                           # one PATH

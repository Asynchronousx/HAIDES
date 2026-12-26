"""An account that a person adds beside the one Claude Code already runs on: what its name and its folder may be, the id
its sessions are kept under, and what a page or a caller is told of it. Pure: nothing is looked up here, and where a
folder leads (its links followed) is given by who asks. Every refusal is a `ValueError` in words.

An account is a folder, and a name if its person gave it one; nothing else of it is kept: the login stays where the CLI
keeps it. Its id is made as it joins and never again: a name changed later moves no folder, no file and no session.
"""
from __future__ import annotations

import re                                                                    # what an id may hold
import unicodedata                                                           # `é` → `e`
from typing import Iterable, Iterator, Mapping, NotRequired, TypedDict       # the names taken; the ids; the answers

from ade.model.hostile_path import barred                                    # a path never looked up
from ade.model.path_form import LINUX, inner, is_absolute, same, unslashed   # a path's written forms
from ade.model.paths import is_inside                                        # one folder in another

NAME_MAX = 40                                                                # a name is read in a row and in a menu


class AccountState(TypedDict):
    """An account as `accounts` answers it. Never who is signed in to it: that is asked by the person alone."""
    source: str                                                              # its id, for `start`; "": the default
    name: str                                                                # as the person gave it, else its CLI's
    cli: str                                                                 # whose account it is
    folder: str | None                                                       # where its CLI keeps it
    problem: str | None                                                      # why it is not used, or what the bar says
    note: NotRequired[str]                                                   # what else there is to say of it
    made: NotRequired[bool]                                                  # `account-add`: it was not there
    signed_in: NotRequired[bool | None]                                      # `account-add`; None: not known
    unnamed: NotRequired[str]                                                # what it is called with no name, where that
                                                                             # is more than its CLI's: `Claude Code 2`
    unsigned: NotRequired[bool]                                              # it is used with nobody signed in, by a
                                                                             # key of the person's own


class AddableState(TypedDict):
    """A coding CLI that a file describes, as `accounts` answers it: what a person can add of it."""
    cli: str                                                                 # its name, for `account-add`
    label: str                                                               # the name a person reads
    program: str                                                             # what it runs
    found: bool                                                              # whether that is on the PATH the app sees
    added: bool                                                              # whether its usual account is here already
    several: bool                                                            # whether it can have one more per folder
    called: NotRequired[str]                                                 # what one more is called with no name
    sign: NotRequired[str]                                                   # the drawing that stands for it, in cells
    line: NotRequired[str]                                                   # and as a line
    letter: NotRequired[str]                                                 # or, where nobody drew one, a letter
    install: NotRequired[str]                                                # its maker's own install line for this
                                                                             # system: shown and copied, never run
    page: NotRequired[str]                                                   # where its maker says how to install it


class UnusableState(TypedDict):
    """A file that is to describe a coding CLI and cannot be used."""
    file: str                                                                # where it is
    why: str                                                                 # the wrong key, and what is wrong with it


class AccountsState(TypedDict):
    """What `accounts` answers."""
    accounts: list[AccountState]                                             # those there are, the default one first
    addable: list[AddableState]                                              # the CLIs that can be added
    unusable: list[UnusableState]                                            # the files that cannot be used


def name_of(typed: str, taken: Iterable[str]) -> str:
    """The name an account is kept under: `typed` with its spaces folded, at most `NAME_MAX` characters that can be
    seen, and none of `taken` whatever the case: a command finds an account by it. "": it has none."""
    name = " ".join(typed.split())                                           # one space between words, on one line
    if len(name) > NAME_MAX or not name.isprintable():                       # too much, or nothing to read
        raise ValueError(f"an account's name is at most {NAME_MAX} characters that can be read")  # said
    if name and name.casefold() in {one.casefold() for one in taken}:                 # which one would be meant?
        raise ValueError(f"there is an account called {name} already")       # named
    return name                                                              # as it is shown


def folder_of(typed: str, host: str = LINUX) -> str:
    """The folder of an account as it is kept: `typed` in the one form of a path, with no last slash. A path that is not
    whole is refused: its CLI would look for it wherever each session works."""
    folder = unslashed(inner(typed.strip(), host), host)                     # as every path of the app
    why = barred(folder, host)                                               # another machine, a device
    if why is not None:                                                      # never looked up
        raise ValueError(f"{typed} is {why}: an account's folder is one place on this machine")  # said
    if not typed.strip() or not is_absolute(folder, host):                   # `x`, `~/x`
        raise ValueError(f"the folder of an account is a whole path (~ is not read here): {typed!r}")  # said
    return folder                                                            # kept, and given to its CLI


def free_folder(folder: str, held: Mapping[str, str], host: str = LINUX) -> None:
    """Nothing when `folder` is nobody's: `held` is each account's name and its folder, all of them with their links
    followed. Refused: an account's own folder, one inside it, and one that holds it. A CLI would read the files of one
    account as the other's."""
    for name, theirs in held.items():                                        # each account there is
        if same(theirs, folder, host):                                       # the very one
            raise ValueError(f"that folder is the account {name} already: {folder}")  # named
        if is_inside(theirs, folder, host):                                  # in it
            raise ValueError(f"that folder is inside the folder of the account {name}: {theirs}")  # named
        if is_inside(folder, theirs, host):                                  # around it
            raise ValueError(f"the folder of the account {name} is inside that folder: {theirs}")  # named


def ids(cli: str, name: str) -> Iterator[str]:
    """The ids an account called `name` may have, the plainest first: `claude@work`, `claude@work-2`…; with no name
    `claude@2`, `claude@3`… An id stands in its sessions' keys and in its files' names, so it holds letters and digits
    of ASCII alone."""
    if not name:                                                             # the first is the usual one
        return (f"{cli}@{n}" for n in range(2, 1000))                        # as `folders` has them, one for one
    return _numbered(f"{cli}@{_plain(name)}")                                # taken already, or kept for another folder


def folders(usual: str, name: str) -> Iterator[str]:
    """Where an account called `name` can be kept beside the usual one's folder, the plainest first: `~/.claude-work`,
    `~/.claude-work-2`…; with no name `~/.claude-2`, `~/.claude-3`… In letters and digits of ASCII, whatever it is
    called."""
    if not name:                                                             # a number alone
        return (f"{usual}-{n}" for n in range(2, 1000))                      # as `ids` has them, one for one
    return _numbered(f"{usual}-{_plain(name)}")                              # one of them may be another account's


def _plain(name: str) -> str:
    """A name in small letters and digits of ASCII, with a dash for whatever else stands between them; never empty."""
    plain = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()  # accents off
    return re.sub("[^a-z0-9]+", "-", plain.lower()).strip("-") or "account"  # of a name in another script


def _numbered(stem: str) -> Iterator[str]:
    """`stem` as a person would guess it, then with a number after it."""
    yield stem                                                               # the plainest
    yield from (f"{stem}-{n}" for n in range(2, 1000))                       # until one is free


def not_given(names: Iterable[str]) -> str | None:
    """What is said of the variables of a login or a service that the app was started with (`names`) and no added account
    gets; None when there is none."""
    said = ", ".join(names)                                                  # never a value
    return f"{said}: set where HAIDES was started, and not given to this account, which runs on its own login" \
        if said else None                                                    # nothing was taken out

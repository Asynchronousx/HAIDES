"""What the tests of the accounts a person adds share: the rig of `tests/usecases/rig.py`, which any account can join
(`tests/fakes/accounts`), and what each account is when it is made: what it lists, who is signed in, what is wrong.
"""
from __future__ import annotations

from pathlib import Path                                                     # the test's folder
from typing import Callable                                                  # what an account is

from ade import launcher                                                     # the start
from ade.model.account import AccountView                                    # nobody signed in
from ade.model.row import Row                                                # a session
from ade.model.source import LOGIN, Check, Verdict, full_key                 # what is wrong; a row's key, here
from ade.model.source_list import AddedSource                                # an account, as it is kept
from ade.usecases.commands.table import PAGE_CALLER                          # a page's command
from tests.fakes.source import FakeSource                                    # an account, with nothing behind it
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes
from tests.usecases.two_rig import B, there                                  # a session of the account's

NAME, PLACE, ID = "work", "/home/user/.claude-work", "claude@work"           # an account; the id it is given
KEPT = AddedSource(ID, "claude", NAME, PLACE, number=2)                      # what the file says of it
DEFAULTS = "/home/user/.claude"                                              # the default account's folder
OUT = Verdict("claude-not-logged-in", "Claude Code (work) is not signed in · made-up line", "made-up title",
              ("made-up",), sign_in=True, lacks=LOGIN)                       # what its check says with nobody signed in


def mine(key: str) -> str:
    """The key the app holds the account's row `key` under."""
    return full_key(ID, key)                                                 # with its id


def lists(*rows: Row) -> Callable[[FakeSource], None]:
    """An account that lists `rows`, under its own keys, and is signed in."""
    return lambda source: setattr(source, "rows", rows)                      # from its first read on


def signed_out(source: FakeSource) -> None:
    """An account nobody is signed in to: its check says so, and so does what it answers."""
    source.signed_in, source.checked = AccountView("out", None, None, None), Check(OUT)  # until a login


def left(source: FakeSource) -> None:
    """An account nobody is signed in to any more, with a session in the list: what the bar says concerns its person."""
    signed_out(source)
    source.rows = (there(B),)                                                # one of its own


def rig_of(root: Path, *here: str, sources: tuple[AddedSource, ...] = (), record=None, held=None,
           **accounts: Callable[[FakeSource], None]) -> Rig:
    """The backend, nothing read yet: Claude Code lists `here`; `sources` is what an earlier start kept, `record` its
    records; `held` the CLIs that a file describes; `accounts` says what each account is, by its name, once it is
    made."""
    rig = Rig(root, [entry(key) for key in here], record=record, held=held)  # the default account's list
    rig.adapters.added.sources = sources                                     # `sources.json`
    rig.adapters.added.folders.update(one.home for one in sources if one.home)  # each one's folder is there
    rig.adapters.accounts.scripts.update(accounts)                           # done to each before it is read
    return rig                                                               # not started


async def started(rig: Rig) -> Rig:
    """The whole start, as the launcher does it, and what it set off."""
    await launcher.start(rig.backend)                                        # the accounts kept, then the lists
    await rig.settle()                                                       # the added ones' first reads
    return rig                                                               # running


async def done(rig: Rig, command: str, /, **args) -> object:
    """One command of the page, which must work; what it answers."""
    answer = await rig.table.call(command, args, PAGE_CALLER)                # as the page sends it
    assert answer["ok"] is True, (command, args, answer)                     # not refused
    return answer["result"]                                                  # for the test


async def accounts_of(rig: Rig) -> list[dict]:
    """Every account, as `accounts` answers it."""
    return (await done(rig, "accounts"))["accounts"]                         # beside what can be added


async def denied(rig: Rig, command: str, /, **args) -> str:
    """One command of the page, which must be refused; its words."""
    answer = await rig.table.call(command, args, PAGE_CALLER)                # as the page sends it
    assert answer["ok"] is False, (command, args, answer)                    # nothing done
    return answer["error"]                                                   # for the test


async def add(rig: Rig, name: str = NAME, folder: str = PLACE) -> dict:
    """One account added by the page's command, and its first read; what the command answered."""
    answer = await done(rig, "account-add", name=name, folder=folder)        # made, kept, joined
    await rig.settle()                                                       # its list, in the background
    return answer                                                            # for the test


def it(rig: Rig, name: str = NAME) -> FakeSource:
    """The account called `name`, as it was made last."""
    return rig.adapters.accounts.made[name]                                  # nothing behind it


def logged(rig: Rig, kind: str) -> list[dict]:
    """The fields of every event of this kind, in order."""
    return [fields for event, fields in rig.log.events if event == kind]     # as given

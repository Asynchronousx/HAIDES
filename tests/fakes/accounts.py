"""One more account of the default source's CLI, with nothing behind it: a `FakeSource` under the account's name and
folder. A test scripts each one by its name before it is read (`scripts`), and says which folder the default account is
in (`current`) and which credentials the app was started with (`signed`)."""
from __future__ import annotations

from typing import Callable                                                  # what a test does to a source just made

from ade.adapters.source_port import AccountMaker, SessionSource             # the port it stands for
from ade.model.account import AccountView                                    # who is signed in
from ade.model.source import Source, renamed                                 # who a source is
from ade.model.source_list import AddedSource                                # an account, as it is kept
from tests.fakes.source import FakeConversations, FakeSource                 # a source with no CLI

SIGNED_IN = AccountView("in", "made-up@example.invalid", "claude.ai", None)  # a login that is there


class FakeAccounts:
    """`made` is every source made, by its account's name, the last one of a name."""
    ADAPTER = AccountMaker                                                   # checked against it
    cli = "claude"                                                           # as the default source's
    label = "Claude Code"                                                    # and its name

    def __init__(self):
        """Each account is signed in, and lists nothing, unless a test says otherwise."""
        self.current = "/home/user/.claude"                                  # the default account's folder
        self.signed: tuple[str, ...] = ()                                    # the credentials of the start
        self.made: dict[str, FakeSource] = {}                                # name → its source
        self.scripts: dict[str, Callable[[FakeSource], None]] = {}           # name → what a test does to it first

    def folder(self) -> str | None:
        """`current`."""
        return self.current                                                  # as the test set it

    def place(self) -> str | None:
        """Where the real one keeps it below the home, whatever `current` is."""
        return "/home/user/.claude"                                          # one more goes beside it

    def left_out(self) -> tuple[str, ...]:
        """`signed`."""
        return self.signed                                                   # names

    def refuses(self, home: str | None) -> str | None:
        """An account with no folder, as the real one does."""
        return "made-up: a folder is needed" if home is None else None       # any folder will do

    async def missing(self) -> str | None:
        """Never: the default account says it."""
        return None                                                          # as the real one

    def source(self, added: AddedSource, beside: SessionSource) -> SessionSource:
        """A source that offers what the default one does, with a history of its own and its folder in its lines'
        environment."""
        one, first = FakeSource(added.id, beside.source.can, FakeConversations(added.home),
                                {"MADE_UP_HOME": added.home or ""}), beside.source  # alike but for the folder
        plain = Source(added.id, first.cli, first.cli_label or first.label, added.home, first.can, first.sign,
                       runs=first.runs)                                      # signed and run as the real one
        one.source = renamed(plain, added.label)                             # and named so
        one.signed_in = SIGNED_IN                                            # somebody is
        self.scripts.get(added.label or added.id, lambda source: None)(one)              # before anything is read
        self.made[added.label or added.id] = one                                    # for the test
        return one                                                           # as the port says

"""`--scene tests.fakes.clis.unready_accounts`: `five_accounts` where three added ones cannot be started on: Antigravity
is signed out, the program of `your-cli`, which could say who is signed in, is gone, and no file describes the CLI of a
last one any more."""
from dataclasses import replace                                              # one ability more

from ade.model.account import OUT, AccountView                               # who an account is signed in as
from ade.model.source import LOGIN, PROGRAM, Check, Verdict                  # what a check says
from ade.model.source_list import AddedSource                                # as `sources.json` keeps one
from ade.usecases.held_accounts import HeldAccounts                          # who makes the described CLIs' accounts
from tests.fakes.clis import five_accounts as five                           # the rows, the accounts

LOST = AddedSource("old-cli", "old-cli", "old-cli", None)                    # its description is not there
CHECKS = {five.AGY: Check(Verdict("login", "Antigravity is not signed in: agy login", "Antigravity is not signed in",
                                  ("Sign in to it.", "agy login"), sign_in=True, lacks=LOGIN)),
          five.YOURS: Check(Verdict("absent", "your-cli was not found", "your-cli was not found",
                                    ("Install it.", "your-cli"), lacks=PROGRAM))}  # as `model.held.words` says each


def prepare(adapters, root) -> None:
    """The five, two of them with something missing, and one that no start can use."""
    five.prepare(adapters, root)
    made = HeldAccounts.source                                               # as `five_accounts` makes one

    def source(self, added, beside):
        """The account, with what its check says."""
        one = made(self, added, beside)
        one.checked = CHECKS.get(added.id, one.checked)
        if added.id == five.AGY:                                             # its CLI says it too
            one.signed_in = AccountView(OUT, None, None, None)
        if added.id == five.YOURS:                                           # nobody is to ask it for all that
            one.source = replace(one.source, can=replace(one.source.can, account=True))
        return one
    HeldAccounts.source = source
    adapters.added.sources = (*adapters.added.sources, LOST)

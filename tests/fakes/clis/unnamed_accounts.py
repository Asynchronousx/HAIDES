"""`--scene tests.fakes.clis.unnamed_accounts`: two accounts of Claude Code that nobody gave a name, the second in a
folder of its own, beside `five_accounts`' Codex, signed out, and OpenCode, which its person uses without a sign-in."""
from dataclasses import replace                                              # the accounts, as they are here

from ade.model.account import OUT, AccountView                               # nobody is signed in
from ade.model.source import LOGIN, Check, Verdict                           # what a check says
from ade.usecases.held_accounts import HeldAccounts                          # makes a described CLI's accounts
from tests.fakes.clis import five_accounts as five                           # the scene they come from

CHECK = Check(Verdict("login", "Codex is not signed in: codex login", "Codex is not signed in",
                      ("Sign in to it.", "codex login"), sign_in=True, lacks=LOGIN))  # as `model.held.words` says it
UNNAMED = f"{five.HOME}/.claude-2"                                           # the second one's folder


def prepare(adapters, root) -> None:
    """The two without a name, and the two that something is out of the ordinary with."""
    five.having((five.USUAL, five.WORK, five.CODEX, five.OPENCODE), usual="")(adapters, root)
    adapters.accounts.scripts[five.WORK] = adapters.accounts.scripts["work"]  # found by its id: it has no name
    made = HeldAccounts.source                                               # as `five_accounts` makes one

    def source(self, added, beside):
        """The account, with what its check says."""
        one = made(self, added, beside)
        if added.id == five.CODEX:
            one.checked, one.signed_in = CHECK, AccountView(OUT, None, None, None)
        return one
    HeldAccounts.source = source
    changed = {five.WORK: {"label": "", "home": UNNAMED}, five.CODEX: {"label": ""},
               five.OPENCODE: {"label": "", "unsigned": True}}               # nobody called them anything
    adapters.added.sources = tuple(replace(one, **changed[one.id]) for one in adapters.added.sources)
    adapters.added.folders.add(UNNAMED)                                      # it is there

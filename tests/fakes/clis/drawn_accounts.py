"""`--scene tests.fakes.clis.drawn_accounts`: the accounts as the agreed picture of the box under the person icon has them.
Claude Code's «work», on a team plan, and «mine», on a max plan, whose sessions stop and start again (`carrying`); Codex,
OpenCode and Antigravity on one account each, the last one signed out. `ten` makes a scene of ten accounts of five CLIs, added in
a mixed order (`tests/fakes/clis/ten_accounts.py`)."""
from __future__ import annotations

from pathlib import Path                                                     # the app's folder

from ade.model.account import IN, OUT, AccountView                           # who an account is signed in as
from ade.model.source import LOGIN, Check, Verdict                           # what a check says
from ade.model.source_list import AddedSource                                # as `sources.json` keeps one
from ade.usecases.held_accounts import HeldAccounts                          # who makes the described CLIs' accounts
from tests.fakes.clis import five_accounts as five                           # the rows, the accounts
from tests.fakes.clis.carrying import moves, usual_moves              # sessions that stop and come

WHO, NOBODY = "made-up@example.invalid", AccountView(OUT, None, None, None)  # an address of no one; signed out
SIGN_IN = Check(Verdict("login", "Antigravity is not signed in: agy login", "Antigravity is not signed in",
                        ("Sign in to it.", "agy login"), sign_in=True, lacks=LOGIN))
CLAUDE = {"mine": "max", "client": "pro"}                                    # an added account of Claude Code's → its plan
FIRST = (AddedSource("codex", "codex", "Codex", None), AddedSource("opencode", "opencode", "OpenCode", None),
         AddedSource("agy", "agy", "Antigravity", None))


def claude(name: str) -> AddedSource:
    """One more account of Claude Code's."""
    return AddedSource(f"claude@{name}", "claude", name, f"{five.HOME}/.claude-{name}")


def scene(added: "tuple[AddedSource, ...]", clis: "tuple[str, ...]", drawn: "tuple[str, ...]"):
    """A scene's `prepare` for «work» and these accounts, with the programs of `clis` and the rows of `drawn`."""
    rows = five.having(drawn, "work", clis)

    def prepare(adapters, root: Path) -> None:
        """The accounts, and who is signed in to each."""
        rows(adapters, root)
        adapters.cli.outcomes["auth_status"] = {"loggedIn": True, "email": WHO, "authMethod": "claude.ai",
                                                "subscriptionType": "team"}
        adapters.added.sources = added                                       # in the order they were added
        adapters.added.folders.update(one.home for one in added if one.home)

        def signed(plan: str):
            """An account of Claude Code's on `plan`, whose sessions stop, come and start again."""
            def script(source) -> None:
                source.signed_in = AccountView(IN, WHO, "claude.ai", None, plan)
                moves(source)
            return script
        adapters.accounts.scripts.update({name: signed(plan) for name, plan in CLAUDE.items()})
        usual_moves(adapters)                                                # and so do the usual one's
        made = HeldAccounts.source                                           # as `five_accounts` makes one

        def source(self, one, beside):
            """Antigravity's account is signed out, by its check and by its own word."""
            it = made(self, one, beside)
            if one.id == five.AGY:
                it.checked, it.signed_in = SIGN_IN, NOBODY
            return it
        HeldAccounts.source = source
    return prepare


prepare = scene((claude("mine"), *FIRST), ("codex", "opencode", "agy"), (five.USUAL, "codex", "opencode", "agy"))

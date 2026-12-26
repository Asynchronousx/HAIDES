"""The sources the app runs over, built in one place: Claude Code in its current folder, the default one, and one more
for each account of Claude Code that a person added (`ClaudeAccounts`).
"""
from __future__ import annotations

from dataclasses import dataclass                                            # who makes an account
from typing import Callable                                                  # the host's own start

from ade.adapters.claude.added_account import AddedAccount                   # one that a person added
from ade.adapters.claude.cli import EXECUTABLE, ClaudeCli                    # its command lines
from ade.adapters.claude.conversations import ClaudeConversations            # its history
from ade.adapters.claude.fork_source import ForkSource                       # its job files
from ade.adapters.claude.source import LABEL, ClaudeSource                   # its name; its sessions
from ade.adapters.claude.transcript_reader import TranscriptReader           # its transcripts
from ade.adapters.env import Env                                             # the home, and the variables of a run
from ade.adapters.source_port import SessionSource                           # what each one is
from ade.model.path_form import LINUX, inner, native                         # the system left out: today's
from ade.model.source_list import AddedSource                                # an account a person added

USUAL = ".claude"                                                            # Claude Code's own, below the home


def sources(cli: ClaudeCli, env: Env, transcripts: TranscriptReader, forks: ForkSource | None,
            host: str = LINUX) -> dict[str, SessionSource]:
    """Source id → source, over the adapters given; `host` is the system whose paths they write. Nothing is run or
    read."""
    default = ClaudeSource(cli, env, ClaudeConversations(env, transcripts, forks))  # as the person runs it
    default.use_host(host)                                                   # each path of an answer in the one form
    return {default.source.id: default}                                      # under its id


@dataclass(frozen=True)
class ClaudeAccounts:
    """How one more account of Claude Code is made (`source_port.AccountMaker`), for who adds it (`usecases/accounts`).
    Built and asked, it runs and reads nothing."""
    env: Env                                                                 # the app's own: no account changes it
    host: str = LINUX                                                        # the system whose paths it writes
    run: Callable | None = None                                              # how a program is started there, and
    installed: Callable | None = None                                        # looked for: as `ClaudeCli` takes them
    cli = EXECUTABLE                                                         # what `sources.json` says of it
    label = LABEL                                                            # and its name

    def folder(self) -> str | None:
        """The default account's folder, which no other account may have, in the inner form of its path."""
        return inner(str(self.env.config_dir()), self.host)                  # as it is set now

    def place(self) -> str | None:
        """`~/.claude`, whatever folder the app was started with: Claude Code's own page on several accounts has the
        next one in `~/.claude-work` (code.claude.com/docs/en/authentication)."""
        return inner(str(self.env.home() / USUAL), self.host)                # in the person's home

    def left_out(self) -> tuple[str, ...]:
        """What the app was started with of a login or a service, by name: no added account gets it."""
        return self.env.credentials()                                        # never a value

    def refuses(self, home: str | None) -> str | None:
        """Its usual account is the one the app runs on: one more needs a folder."""
        return f"the app runs on the usual account of {LABEL} already: one more needs a folder of its own" \
            if home is None else None                                        # any folder will do

    async def missing(self) -> str | None:
        """None: that `claude` is not found is said of the default account, whatever else there is."""
        return None                                                          # nothing is looked for

    def source(self, added: AddedSource, beside: SessionSource) -> SessionSource:
        """The account `added`, over an environment and files of its own, `beside` the default source."""
        own = self.env.for_account(native(added.home, self.host))            # its folder, as the system writes it
        history = ClaudeConversations(own, TranscriptReader(own), ForkSource(own))  # under that folder
        cli = ClaudeCli(own, self.run, self.installed)                       # the default account's own way
        account = AddedAccount(added, cli, own, history, beside)             # every run with that folder
        account.use_host(self.host)                                          # each path of an answer in the one form
        return account                                                       # not used before its folder is known

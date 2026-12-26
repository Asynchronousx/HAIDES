"""An account of Claude Code that a person added, as a source of sessions beside the default one.

The same program over an environment of its own (`Env.for_account`): its list, its history, its login and the lines the
pane runs are the default source's, with that account's folder set. Three things are its own. Nothing is listed, built,
run or shown for it until Claude Code says that it reads that folder (`account_folder`). The version is not asked again
(`program`): what is wrong with the program is the default source's to say, for every account. And a check says only
whether anybody is signed in, by the account's name.
"""
from __future__ import annotations

from dataclasses import replace                                              # the same source, under a name of its own

from ade.adapters.claude.account_folder import OwnFolder                     # whose folder is read
from ade.adapters.claude.cli import EXECUTABLE, LOGIN_ARGS, ClaudeCli        # the command lines
from ade.adapters.claude.conversations import ClaudeConversations            # its history
from ade.adapters.claude.source import ClaudeSource                          # what every account has
from ade.adapters.env import Env                                             # the account's own variables
from ade.model.account import AccountView, account_view                      # who is signed in
from ade.model.claude.supported import signed_out                            # the words of an account nobody uses
from ade.model.command_line import CliError, CliResult, CommandLine          # a line, and how it ended
from ade.model.row import Row                                                # a session
from ade.model.source import Check, Resume, SourceRead, Start, renamed       # what is asked, and answered
from ade.model.source_list import AddedSource                                # its id, its name, its folder


class AddedAccount(ClaudeSource):
    """`ClaudeSource` for one more account, usable once its folder is known to be its own."""

    def __init__(self, added: AddedSource, cli: ClaudeCli, env: Env, conversations: ClaudeConversations,
                 beside: ClaudeSource):
        """`cli`, `env` and `conversations` are over the account's own environment; `beside` is the default source: this
        one runs its program. Nothing is run."""
        super().__init__(cli, env, conversations)                            # the lines and the abilities
        self.source = renamed(replace(self.source, id=added.id, home=added.home), added.label)  # as its person says
        self.program = beside.program                                        # one for every account
        self._folder = OwnFolder(cli, self.program, added.home)              # not known yet to be its own

    def use_host(self, host: str) -> None:
        """As the default source's, for the folder that Claude Code names too."""
        super().use_host(host)                                               # the list's paths, and the history's
        self._folder.use_host(host)                                          # and this one

    async def read_rows(self) -> SourceRead:
        """The default source's list, once the folder is known to be this account's: asked before the first list, and
        at each one until it is. A `CliError` in words, and no list, when it is not."""
        home = self._home()                                                  # where it is asked, as the list
        await self._folder.look(home)                                        # one run more, once
        if self._folder.refusal is not None:                                 # another's folder, or not known
            asked = CommandLine((EXECUTABLE, *LOGIN_ARGS), home)             # what was run; nothing it printed
            raise CliError(self._folder.refusal, CliResult(asked, None, "", ""))  # said as a list that failed
        return await super().read_rows()                                     # this account's sessions

    async def check(self) -> Check:
        """Whether nobody is signed in to this account, beyond doubt; nothing when somebody is, when it is not known, or
        when the program itself does not answer."""
        try:
            signed_in = await self._folder.signed_in(self._home())           # asked now, and whose answer it is
        except CliError:                                                     # said by the default source's check
            return Check()                                                   # nothing of this account
        if signed_in is not False:                                           # signed in, or not known
            return Check()                                                   # nothing said
        return Check(signed_out(self.source.label, self.source.home, self._host))  # its name, and how to sign in

    async def account(self) -> AccountView:
        """The default source's, from an answer read in this account's folder: another account is never shown as this
        one. A `ValueError` in words otherwise, and nothing of the answer; not known when the program does not start."""
        home = self._home()                                                  # where it is asked
        try:
            await self._folder.look(home)                                    # unless it is known already
        except CliError:                                                     # said by the default source's check
            return account_view(None)                                        # as that one's is then
        self._usable()                                                       # or refused, before it is asked for more
        said = await self._cli.auth_status(home)                             # one bounded run
        await self._folder.judge((said or {}).get("configDirectory"))        # whose answer this one is
        self._usable()                                                       # or refused
        return account_view(said)                                            # nothing else of it is kept

    def open_line(self, row: Row) -> CommandLine:
        """The default source's, or a refusal (`_usable`)."""
        self._usable()                                                       # never another account's session
        return super().open_line(row)                                        # as every account's

    def start_line(self, start: Start) -> CommandLine:
        """The default source's, or a refusal (`_usable`)."""
        self._usable()                                                       # never a session on another account
        return super().start_line(start)                                     # as every account's

    def resume_line(self, resume: Resume) -> CommandLine:
        """The default source's, or a refusal (`_usable`)."""
        self._usable()                                                       # never another account's conversation
        return super().resume_line(resume)                                   # as every account's

    async def carry_line(self, resume: Resume, file: str) -> CommandLine:
        """The default source's, or a refusal (`_usable`)."""
        self._usable()                                                       # never into another account's folder
        return await super().carry_line(resume, file)                              # as every account's

    def login_line(self) -> CommandLine:
        """The default source's, or a refusal (`_usable`)."""
        self._usable()                                                       # never another account signed in, or out
        return super().login_line()                                          # as every account's

    def logout_line(self) -> CommandLine:
        """The default source's, or a refusal (`_usable`)."""
        self._usable()                                                       # never another account signed out
        return super().logout_line()                                         # as every account's

    async def logout(self) -> CliResult:
        """The default source's, or a refusal (`_usable`)."""
        self._usable()                                                       # never another account signed out
        return await super().logout()                                        # as every account's

    def agent_view_line(self, start: Start) -> CommandLine:
        """The default source's, or a refusal (`_usable`)."""
        self._usable()                                                       # never another account's sessions
        return super().agent_view_line(start)                                # as every account's

    async def act(self, verb: str, row: Row) -> CliResult:
        """The default source's, or a refusal (`_usable`)."""
        self._usable()                                                       # never on another account's session
        return await super().act(verb, row)                                  # its words as written

    def _usable(self) -> None:
        """A `ValueError`, in words with the account's name, unless Claude Code has said that it reads its folder."""
        if self._folder.refusal is not None:                                 # another's folder, or not known yet
            raise ValueError(f"{self.source.label}: {self._folder.refusal}")  # named; nothing ran

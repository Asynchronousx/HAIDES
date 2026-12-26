"""What a source of a described CLI does about who is signed in: the same for one whose sessions the app keeps
(`usecases/held_source`) and for one that lists its own (`usecases/listed_source`).
"""
from __future__ import annotations

from ade.model.account import AccountView                                    # who is signed in
from ade.model.cli_description import Description                            # what its file says
from ade.model.command_line import CliResult, CommandLine                    # a line, and how it ended
from ade.usecases.held_account import HeldAccount                            # its program, and its short lines
from ade.usecases.held_models import HeldModels                              # what its account can choose from


class SignIns:
    """The part of a source that signs a person in and out."""
    _described: Description                                                  # its file
    _account: HeldAccount                                                    # its program, asked now
    _models: HeldModels                                                      # what hangs on the sign-in

    async def account(self) -> AccountView:
        """Signed in, signed out or not known: its file says how to ask that and no more."""
        return await self._account.view()

    def login_line(self) -> CommandLine:
        """Its own sign-in, run in the pane."""
        return self._account.signs(self._described.account.login, "sign-in")

    def choose_line(self) -> CommandLine:
        """Its own choice among the sign-ins it holds, run in the pane."""
        return self._account.signs(self._described.account.choose, "choice among its sign-ins")

    def signs_changed(self) -> None:
        """The models are those of the providers that somebody is signed in to."""
        self._models.anew()                                                  # in the background

    def logout_line(self) -> CommandLine:
        """Its own sign-out."""
        return self._account.signs(self._described.account.logout, "sign-out")

    async def logout(self) -> CliResult:
        """That line, run here."""
        return await self._account.logout()                                  # with its account's folder

"""The account's menu in the top bar: which account a source is signed in with, and the switch to another. Each act is
the default source's, unless the key of another names one (`Sources.named`): an account a person added has its own.

`read` asks the source (`SessionSource.account`) and gives the menu's facts and words (`model.account`); the address
goes back to the page and nowhere else (nothing is logged here, the command table logs no page's call). `switch` opens
the CLI's own documented login (`login_line`) in the pane, as a pty of its own kind (`PtyKind.LOGIN`,
`Terminal.open_view`, as the agent view opens): the person types into it, the app writes no byte of its own, and the
Session tab is shown. It opens over the selected row as listed, or over none: nothing needs to be selected. While it
runs the list draws no row selected; a press on any row, or a key move, ends it and opens that row; its own end gives
the pane back as a view's does (`usecases/terminal_view`), and so does `cancel`: Esc, or the `cancel` that the pane's
note ends with. Where the sign-in is the CLI's whole screen (Pi: its line is the program alone) Esc is that CLI's and
the press alone cancels. Where one account of a CLI holds several sign-ins (`login_adds`), the login adds one and
`switch` can open the CLI's own choice among them as well (`choose_line`). Whatever ran, and however it ended, the
source is told (`signs_changed`): the models it offers may be others. An account added a moment ago leaves with its
first sign-in (`Accounts.cancelled`). One that ends by itself takes its screen with it, so the window says what came of
it (`sign_in` in the pushed tree): with an error, whose it was and its CLI's own words for why, and the log nothing of
them; in order, what the CLI says once it is asked who is signed in («signed in to Codex»), the owner on 26 December:
«we have ZERO feedback; for an operation done once and this fragile, this is literally a bad ux behaviour». A live launch
in the pane refuses it (`agent_view.HELD`'s words), and a folder the pty cannot open in is said in words, the pane given
back by the attach rule. HAIDES never reads, copies or stores a CLI's login file: the login runs with the environment
every line of the source has (`environment`), so it acts on the account its sessions use. A refusal of `switch` is
words, never raised; `read` raises for a source that offers no account.

`sign_out` runs the CLI's own sign-out for that account (`logout_line`): in the pane, as the login, when it asks
something; else here, bounded. How it ended is not believed: the CLI is asked again who is signed in, and that is the
answer. Nothing it printed is shown: it may name a person. No file of the CLI is touched by HAIDES.
"""
from __future__ import annotations

import asyncio                                                               # what a cancelled one leaves
from contextlib import suppress                                              # an account that is gone
from dataclasses import asdict, dataclass                                    # the row's facts, as JSON; what runs

from ade.adapters.source_port import SessionSource                           # whose line is shown
from ade.model.account import IN, OUT, UNKNOWN, closed, ended, failed, named, shown  # the row's states and words
from ade.model.command_line import CommandLine                               # what the pane runs
from ade.model.driving import PtyKind                                        # the login's own kind
from ade.model.source import DEFAULT, SourceGone, full_key                   # whose account, when no key says it
from ade.model.session import Row                                            # the row it opens over
from ade.model.state import SignInState                                      # one that ended, told to the page
from ade.model.view import Tab, set_tab                                      # the Session tab shown
from ade.usecases.accounts import Accounts                                   # the accounts a person added
from ade.usecases.agent_view import HELD                                     # a live launch holds the pane
from ade.usecases.sessions import Sessions                                   # the selected row as listed
from ade.usecases.sources import Sources                                     # whose account it is
from ade.usecases.terminal import Terminal                                   # the pane
from ade.usecases.terminal_types import ESC_CANCELS, ESC_THEIRS              # how a note says the way out
from ade.usecases.view import ViewHub                                        # the selection, the view

LOGIN, LOGOUT, CHOICE = "login", "sign-out", "choice of a sign-in"           # what the pane runs, in its note
WANTED = {LOGIN: IN, LOGOUT: OUT}                                             # what its CLI says once it worked
NO_SIGN_IN = "no sign-in runs in the pane"                                   # nothing to cancel


@dataclass(frozen=True)
class _Runs:
    """What the pane was last opened for."""
    id: str                                                                  # the account's
    label: str                                                               # and what it was called then
    what: str                                                                # `LOGIN`, `LOGOUT` or `CHOICE`
    whole: bool                                                              # the CLI's whole screen: Esc is its own


class Account:
    """The account row's acts, each for the source its key names: its read, its switch, its sign-out; and the end of
    what runs in the pane for one of them."""

    def __init__(self, sources: Sources, terminal: Terminal, sessions: Sessions, hub: ViewHub,
                 accounts: Accounts | None = None):
        """Nothing is run until asked. `accounts`: told how a sign-in ended; None: a backend that keeps no list."""
        self._sources, self._terminal = sources, terminal                    # whose account; the pane
        self._sessions, self._hub = sessions, hub                            # the list; the selection, the view
        self._accounts = accounts                                            # those a person added
        self._runs: _Runs | None = None                                      # what was opened last
        self._opens: str | None = None                                       # the account whose line opens just now
        self._after: asyncio.Task[str | None] | None = None                  # what the last cancelled one leaves
        self._asks: asyncio.Task[None] | None = None                         # who is signed in, after the last one
        self._ends = 0                                                       # how many ends the window was told of
        terminal.on_view_ended(self._ended)                                  # by itself
        terminal.on_view_left(self._left)                                    # by the person

    async def read(self, key: str = DEFAULT) -> dict:
        """The row as the page draws it: `state`, `who`, `method`, `expires` (`model.account.AccountView`) and `shown`,
        its words; the source asked once, bounded (a CLI that is absent or silent reads as `unknown`). One that offers
        no account is refused (`Source.must_offer`), and so is one that reads another folder than its own."""
        view = await self._sources.offering("account", key).account()        # or refused; one bounded run, reduced
        return {**asdict(view), "method": named(view), "shown": shown(view)}  # the facts and the words

    async def switch(self, key: str = DEFAULT, choose: bool = False) -> str | None:
        """The source's `login_line` opened in the pane as `PtyKind.LOGIN` over the selected row as listed (or none),
        and the Session tab shown; None when open, else the refusal's words: a source that offers no account, a live
        launch that holds the pane, a home that names no folder, a pty that cannot open there (the pane then given back
        by the attach rule). `choose`: the CLI's own choice among the sign-ins it holds, in the login's place."""
        try:
            source = self._sources.offering("chooses" if choose else "account", key)  # or refused, nothing opened
            line = source.choose_line() if choose else source.login_line()   # the CLI's own
        except ValueError as error:                                          # not offered; a home that names no folder
            return str(error)                                                # said, nothing opened
        return await self._shown(source, line, CHOICE if choose else LOGIN)  # the person answers it

    async def sign_out(self, key: str = DEFAULT) -> dict[str, object]:
        """The source's own sign-out: `{pane: true}` when it asks something and was opened in the pane, else what the
        CLI says of the account afterwards (`state`: `out`, or `unknown` when it cannot say). Refused in words: a source
        that offers none, a pane that is held, and, by its end, an account that somebody is still signed in to."""
        source = self._sources.offering("logout", key)                       # or refused, nothing run
        if source.source.can.logout_asks:                                    # which login, perhaps
            refusal = await self._shown(source, source.logout_line(), LOGOUT)  # its end asks who is signed in
            if refusal is not None:                                          # a launch holds the pane, no pty
                raise RuntimeError(refusal)                                  # said, the pane as it was
            return {"pane": True}                                            # the person answers it
        ran = await source.logout()                                          # bounded; nobody types into it
        source.signs_changed()                                               # refused too: it may have changed
        state = (await source.account()).state                               # what is true now
        ended = "did not answer" if ran.code is None else f"ended with code {ran.code}"  # never its words
        if state == IN or state == UNKNOWN and ran.code != 0:                # still there, or nobody can say
            left = "somebody is still signed in" if state == IN else "whether anybody is signed in is not known"
            raise RuntimeError(f"`{' '.join(source.logout_line().argv)}` {ended}, and {left}")  # said
        return {"pane": False, "state": state}                               # nobody is, or it cannot say

    async def cancel(self) -> str:
        """The sign-in, or the sign-out, that runs in the pane ends now and the pane goes back as after its own end: what
        came of it, in words. A `RuntimeError` in words when none runs."""
        runs = self._runs                                                    # what was opened last
        if runs is None or not await self._terminal.leave_view(PtyKind.LOGIN, self._row()):  # it ended meanwhile
            raise RuntimeError(NO_SIGN_IN)                                   # said, nothing touched
        gone = None if self._after is None else await asyncio.shield(self._after)  # `_left` set it off
        if gone is not None:                                                 # nothing of it ever existed
            return f"{gone} was not added: nobody signed in"
        return closed(runs.label) if runs.whole else f"the {runs.what} was cancelled"  # somebody may have, there

    async def _shown(self, source: SessionSource, line: CommandLine, what: str) -> str | None:
        """`line` in the pane as `PtyKind.LOGIN`, the note saying `what`; None when open, else the refusal's words."""
        row, whose = self._row(), source.source                              # which the login never moves; the account
        whole = len(line.argv) == 1                                          # the CLI with nothing after it: its own screen
        way = f" · esc is {whose.cli_label or whose.label}'s here{ESC_THEIRS}" if whole else ESC_CANCELS  # the way out
        self._opens = whose.id                                               # one that runs for it is not left by this
        try:
            opened = await self._terminal.open_view(line, PtyKind.LOGIN, f"{whose.label} {what}{way}", row,  # over it
                                                    source.environment())    # as every line of this account
        except OSError as error:                                             # the home cannot be opened
            await self._terminal.attach(row, explicit=False)                 # given back by the attach rule
            return f"the {what} could not open in {line.cwd}: {error.strerror or error}; nothing was opened"
        finally:
            self._opens = None                                               # it is open, or it is not
        if not opened:                                                       # a person's start holds the pane
            return HELD                                                      # said; the launch untouched
        self._runs = _Runs(whose.id, whose.label, what, whole)               # until it ends, or another opens
        self._hub.apply(lambda view: set_tab(view, Tab.SESSION))             # shown where the pane is
        return None                                                          # open: the person answers it

    def _row(self) -> Row | None:
        """The selected row as listed, or None."""
        selected = self._hub.view.selected                                   # its key
        return next((r for r in self._sessions.rows() if r.key == selected), None) if selected else None

    def _ended(self, kind: PtyKind) -> None:
        """`Terminal.on_view_ended`'s listener: a sign-in that ended by itself was its account's first one, whatever came
        of it, an error said; one that the person ended by Ctrl+C or Ctrl+D was left, as by Esc."""
        runs, why = self._runs, self._terminal.failure()                     # what it was; None: it ended in order
        if self._terminal.cut:                                               # the last key it was given
            return self._left(kind)
        if kind is not PtyKind.LOGIN or runs is None:                        # the agent view
            return                                                           # nothing follows
        if why is not None:
            self._says(failed(runs.what, runs.label, why))
        else:                                                                # nobody waits for its CLI's answer
            self._asks = asyncio.get_running_loop().create_task(self._worked(runs))
        self._told(runs.id)
        if self._accounts is not None:
            self._accounts.signed(runs.id)                                   # one can try again

    async def _worked(self, runs: _Runs) -> None:
        """One that ended in order: its CLI is asked who is signed in, and the window is told what is true now."""
        try:
            state = (await self._sources.of(full_key(runs.id, "")).account()).state  # one bounded run
        except (SourceGone, OSError, ValueError):                            # it left, or its folder did, meanwhile
            return                                                           # nothing to say of it
        if runs.whole and state == UNKNOWN:                                  # Pi, left by a word of its own
            return self._says(closed(runs.label), "news")
        words, well = ended(runs.what, runs.label, state, WANTED.get(runs.what))
        self._says(words, "done" if well else None)

    def _says(self, words: str, tone: str | None = None) -> None:
        """The page says `words` once; `tone` as `SignInState` has it."""
        self._ends += 1                                                      # another end: said, the same words too
        told = SignInState(number=self._ends, words=words)
        self._hub.put("sign_in", told if tone is None else {**told, "tone": tone})

    def _left(self, kind: PtyKind) -> None:
        """`Terminal.on_view_left`'s listener: the person cancelled what ran, by Esc, a press on a session, or something
        else in the pane. What that leaves of the account is looked at in a task of its own: the pane waits for no
        CLI."""
        runs, self._after = self._runs, None                                 # what it was
        if kind is not PtyKind.LOGIN or runs is None:                        # the agent view
            return                                                           # nothing follows
        self._told(runs.id)                                                  # it may have worked just before
        if self._accounts is None:                                           # no list
            return
        if runs.what == LOGIN and runs.id != self._opens:                    # not for another try of the same one
            self._after = asyncio.get_running_loop().create_task(self._accounts.cancelled(runs.id, runs.whole))
        else:                                                                # a sign-out or a choice cut short: it stays
            self._accounts.again(runs.id)                                    # who is signed in now

    def _told(self, id: str) -> None:
        """The source of the account `id` hears that who is signed in may be another now."""
        with suppress(SourceGone):                                           # forgotten while its sign-in ran
            self._sources.of(full_key(id, "")).signs_changed()               # nobody waits for what it asks

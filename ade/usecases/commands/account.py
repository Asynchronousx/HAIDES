"""The commands of the account's menu (`usecases.account.Account`): `account` reads which account Claude Code is
signed in with, `account-login` opens the documented login in the pane (`PtyKind.LOGIN`); each for an added account
when it is named, else for the one the app runs on. Both are a person's only («Person only»): the table refuses them at
the control endpoint before any handler runs, so that no other session can read the person's address or start a login on
the person's screen; the table logs no page's call.

And those of the accounts a person added beside that one, of the same CLI or of another (`usecases.accounts.Accounts`):
`accounts` lists them for anybody, by name and folder and never by address, with the CLIs that can be added;
`account-add`, `account-rename`, `account-default` (which one a start that names none runs on) and `account-forget`
are the person's only, and so is `account-logout`, which runs the
CLI's own sign-out (`usecases.account.Account.sign_out`).
"""
from __future__ import annotations

from typing import Mapping                                                   # the checked arguments

from ade.model.command import Arg, Kind, Spec                                # an entry
from ade.model.source import source_of                                       # the id in a source's key
from ade.model.view_state import view_state                                  # `account-login`'s answer
from ade.usecases.accounts import Accounts                                   # the accounts a person added
from ade.usecases.commands.table import Caller, Deps, Handler, Table         # the table and its collaborators
from ade.usecases.pane_held import is_held                                   # a CLI whose terminals the app keeps

FAMILY = "account"                                                           # this file's name in a stub's message
NO_ACCOUNT = "account: this backend reads no account"                        # built without the account
MOVES = "account-forget: a session is moving to or from this account: wait for its end"
NO_ACCOUNTS = "{name}: this backend keeps no list of accounts"               # built without the list
ADDED = Arg("source", "str", help="the account's name, or its id, as `accounts` lists them")  # one that was added
SOURCE = Arg("source", "str", False, help="which account, by its name or its id as `accounts` lists them; left out: "
             "the one the app runs on")
SPECS: tuple[Spec, ...] = (
    Spec("account", Kind.PERSON, (SOURCE,), "which account a CLI is signed in with, for the account's menu: "
         "the address when it gives one, else how it is signed in, else signed out or unknown"),
    Spec("account-login", Kind.PERSON, (SOURCE, Arg("choose", "bool", False, help="true: its own choice among the "
         "sign-ins that this one account holds, where its CLI has one")), "open a CLI's own login in the pane, to sign "
         "in with another account (the account menu's act); nothing needs to be selected", changes_view=True),
    Spec("account-cancel", Kind.PERSON, (), "end the sign-in or the sign-out that runs in the pane: the pane goes back to "
         "what it showed; an account added a moment ago to which nobody signed in leaves again", changes_view=True),
    Spec("account-logout", Kind.PERSON, (SOURCE,), "sign an account out by its CLI's own sign-out: here, or in the pane "
         "where it asks something; its sessions, its folder and its conversations stay", changes_view=True,
         twice="sign out"),
    Spec("accounts", Kind.OPEN, (), "the accounts sessions can run on, the one the app started with first: each one's "
         "id, name and folder, and what is wrong with it, never who is signed in to it; then the other coding CLIs "
         "that can be added, and each file that describes one and cannot be used"),
    Spec("account-add", Kind.PERSON, (Arg("name", "str", False, help="what to call it; left out: its "
         "CLI's name stands for it"), Arg("folder", "path", False,
         help="where its CLI is to keep it: a whole path, made when it is not there; left out: its CLI's usual "
         "account, or once that is here one beside it, `~/.claude-work` for `work`, `~/.claude-2` with no name"),
         Arg("cli", "str", False, help="which coding CLI, by its name as `accounts` lists them; left out: Claude Code")), "one more account "
         "beside the others: of Claude Code in a folder of its own, or of another coding CLI; then that CLI is asked "
         "whether anybody is signed in there"),
    Spec("account-rename", Kind.PERSON, (SOURCE, Arg("name", "str", False, help="what to call it from now on; left out: "
         "its CLI's name stands for it")), "call an account something else, or nothing; its folder, its sessions and its "
         "id stay as they are"),
    Spec("account-default", Kind.PERSON, (SOURCE, Arg("on", "bool", False, help="false: no longer; left out: it is")),
         "the account that New session, and every start of yours that names none, runs on in every folder, until you "
         "choose another or none"),
    Spec("account-forget", Kind.PERSON, (ADDED,), "take an added account out of the app: its sessions leave the list; "
         "nothing is deleted, stopped or signed out", changes_view=True, twice="forget"),
)
STAGE: Mapping[str, str] = {spec.name: "4F" for spec in SPECS}               # the person family's label, read by the checks


def register(table: Table, deps: Deps) -> None:
    """Enter this family's commands: `account` is `deps.account.read`, `account-login` `deps.account.switch`; the
    others are `deps.accounts`'."""
    handlers = {"account": _read(deps), "account-login": _login(deps), "accounts": _listed(deps),  # one each
                "account-cancel": _cancel(deps), "account-logout": _logout(deps), "account-add": _add(deps), "account-rename": _rename(deps),
                "account-default": _default(deps),
                "account-forget": _forget(deps)}                             # the person's
    for spec in SPECS:                                                       # every command
        table.register(spec, handlers[spec.name])                            # bound to its collaborators


def _read(deps: Deps) -> Handler:
    """`account [source]`: the row's facts and words (`Account.read`), for the person at the window only; an added
    account's with `note`, when the app was started with a credential that it does not run with, and with `unsigned`,
    when its person uses it with nobody signed in."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """One bounded `auth status`, reduced; an absent `claude` reads as `unknown`, never an error."""
        if deps.account is None:                                             # built without it
            raise RuntimeError(NO_ACCOUNT)                                   # said
        whose = deps.sources.named(args.get("source"))                       # the account, or no such name
        read = await deps.account.read(whose)                                # `{state, who, method, expires, shown}`
        if deps.accounts is None:                                            # built without the list
            return read                                                      # there is the default one alone
        note, unsigned = deps.accounts.note(source_of(whose)), deps.accounts.unsigned(source_of(whose))  # an added one's
        return {**read, **({} if note is None else {"note": note}), **({"unsigned": True} if unsigned else {})}
    return handler                                                           # registered


def _login(deps: Deps) -> Handler:
    """`account-login [source] [choose]`: the login opened in the pane and the Session tab shown (`Account.switch`); a refusal is
    raised in its words, which the table answers `{ok: false, error}`; the answer is the view."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Opened and shown, or refused in words."""
        if deps.account is None:                                             # built without it
            raise RuntimeError(NO_ACCOUNT)                                   # said
        whose = deps.sources.named(args.get("source"))                       # the account, or no such name
        choose = args.get("choose") is True                                  # among the sign-ins there are
        refusal = await deps.account.switch(whose, choose)                   # None when opened
        if refusal is not None:                                              # a launch holds the pane, no pty
            raise RuntimeError(f"account-login: {refusal}")                  # said, the command named once
        if deps.accounts is not None and not choose:                         # somebody is to be signed in from now on
            await deps.accounts.use_unsigned(source_of(whose), False)        # the login's end judges it
        return view_state(deps.hub.view)                                     # the Session tab shown
    return handler                                                           # registered


def _cancel(deps: Deps) -> Handler:
    """`account-cancel`: the sign-in that runs in the pane ends (`Account.cancel`); the answer's `said` is what came of
    it, for the message line."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Ended, or refused in words where none runs."""
        if deps.account is None:                                             # built without it
            raise RuntimeError(NO_ACCOUNT)                                   # said
        return {"said": await deps.account.cancel()}                         # in words
    return handler                                                           # registered


def _logout(deps: Deps) -> Handler:
    """`account-logout [source]`: the CLI's own sign-out (`Account.sign_out`); its check then says so in the window."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Signed out, or shown in the pane, or refused in words."""
        if deps.account is None:                                             # built without it
            raise RuntimeError(NO_ACCOUNT)                                   # said
        whose = deps.sources.named(args.get("source"))                       # the account, or no such name
        try:
            return await deps.account.sign_out(whose)                        # what is true now
        finally:                                                             # refused too: it may have changed
            if deps.accounts is not None:                                    # each account has its check there
                deps.accounts.again(source_of(whose))                        # nobody waits for it
    return handler                                                           # registered


def _listed(deps: Deps) -> Handler:
    """`accounts`: every account, and what can be added (`Accounts.state`); nothing is run."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """As they stand now."""
        return await _accounts(deps, "accounts").state()                     # names, folders, what is wrong
    return handler                                                           # registered


def _add(deps: Deps) -> Handler:
    """`account-add`: one more account (`Accounts.add`), or why not, in words; the answer says whether anybody is signed
    in to it, never who."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Added, then asked about for the first time."""
        answer = await _accounts(deps, "account-add").add(args.get("name") or "", args.get("folder"), args.get("cli"))
        if deps.last_starts is not None:                                     # with the second one there can be a default
            await deps.last_starts.load()                                    # told with the accounts
        return answer
    return handler                                                           # registered


def _rename(deps: Deps) -> Handler:
    """`account-rename [source] [name]`: another name for an account, or none (`Accounts.rename`)."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """The account as it is called now, or why not."""
        return await _accounts(deps, "account-rename").rename(args.get("source"), args.get("name") or "")
    return handler                                                           # registered


def _default(deps: Deps) -> Handler:
    """`account-default [source] [on]`: the default account (`LastStarts.choose`), or none; the answer is the id of the
    one that is now."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Kept, or refused in words with nothing changed."""
        if deps.last_starts is None:                                         # built without them
            raise RuntimeError("account-default: this backend keeps no starts")  # said
        id, on = source_of(deps.sources.named(args.get("source"))), args.get("on") is not False  # or no such name
        return {"default": await deps.last_starts.choose(id, on)}
    return handler                                                           # registered


def _forget(deps: Deps) -> Handler:
    """`account-forget`: an added account out of the app (`Accounts.forget`); the answer is the accounts left."""
    async def handler(args: Mapping[str, object], caller: Caller) -> object:
        """Its sessions run on, out of the list."""
        accounts, name = _accounts(deps, "account-forget"), args["source"]   # refused without a list
        moves = deps.carrying is not None and deps.carrying.uses
        if moves and any(moves(one.source.id) for one in deps.sources.all()
                         if name.casefold() in (one.source.id.casefold(), one.source.account.casefold())):
            raise RuntimeError(MOVES)                                        # its session is between two accounts
        await _keeps(deps, name, person=not caller.is_session)
        return await accounts.forget(name)                                   # or no such account
    return handler                                                           # registered


async def _keeps(deps: Deps, name: str, person: bool) -> None:
    """Refused once, in words, while a program runs in a shell beside one of the account's sessions, or words that were
    not sent wait in a terminal that ends with it: Claude Code's own sessions run on, with theirs."""
    there = next((one for one in deps.sources.all()
                  if name.casefold() in (one.source.id.casefold(), one.source.account.casefold())), None)
    if there is not None and deps.thrown is not None:                        # None: it never joined
        rows = [row for row in deps.sessions.shown_rows() if source_of(row.key) == there.source.id]
        await deps.thrown.refuse("forget the account again", rows, person, words=is_held(there))


def _accounts(deps: Deps, name: str) -> Accounts:
    """The list of accounts, or a refusal in words in a backend built without it."""
    if deps.accounts is None:                                                # built without it
        raise RuntimeError(NO_ACCOUNTS.format(name=name))                    # said
    return deps.accounts                                                     # the use case

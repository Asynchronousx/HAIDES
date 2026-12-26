"""The account's menu: what `claude auth status` printed, reduced to the menu's facts (`account_view`) and the
words it shows (`shown`, `named`); what the window says of a sign-in that failed (`failed`), of one that ended in order
(`ended`) and of a CLI's whole screen that was left (`closed`). Pure: nothing is run or read here. Only five keys of the object are read, `loggedIn`,
`email`, `authMethod`, `loginExpiresAt` and `subscriptionType`; nothing else of it is kept. The address goes
to the page and nowhere else: never into an exception, a log field or a file.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # the row's facts

IN, OUT, UNKNOWN = "in", "out", "unknown"                                    # a view's states
WORDS = {OUT: "signed out", UNKNOWN: "unknown"}                              # the row's words without an account named
SIGNED_IN = "signed in"                                                      # signed in, with nothing to name it by
NAMES = ("claude.ai",)                                                       # the methods that are a name people know
PLANS = ("free", "pro", "max", "team", "enterprise")                          # the plans, as their maker names them
WITH = {"oauth_token": "with a token", "api_key": "with an API key"}         # the program's words, as a person says them


@dataclass(frozen=True)
class AccountView:
    """The row's facts: `state` (`in`, `out` or `unknown`), `who` (the address, or None), `method` (how Claude Code is
    signed in, as it names it: `claude.ai`, `api_key`…, or None), `expires` (when the login ends, as written, or None)
    and `plan` (one of `PLANS`, or None: not said, or a word nobody knows)."""
    state: str                                                               # in, out or unknown
    who: str | None                                                          # the account's address
    method: str | None                                                       # `authMethod`, as written
    expires: str | None                                                      # `loginExpiresAt`, as written
    plan: str | None = None                                                  # `subscriptionType`, one of `PLANS`


def account_view(status: object) -> AccountView:
    """The facts of `status`, the object `auth status` printed (None: nothing readable came back). `state` is `in` when
    `loggedIn` is True, `out` when it is False, else `unknown`; `who` the `email` when it is a non-empty string; `method`
    and `expires` their keys when they are strings; `plan` its key when somebody is signed in and it is one of `PLANS`;
    anything else None."""
    if not isinstance(status, dict):                                         # nothing, or not an object
        return AccountView(UNKNOWN, None, None, None)                        # unknown
    logged = status.get("loggedIn")                                          # a bool when Claude Code wrote one
    state = IN if logged is True else OUT if logged is False else UNKNOWN    # never read from a string
    who = status.get("email")                                                # the address, when there is one
    plan = _text(status.get("subscriptionType"))                             # the program's word for it
    return AccountView(state, who if isinstance(who, str) and who else None,  # an empty address is none
                       _text(status.get("authMethod")), _text(status.get("loginExpiresAt")),
                       plan if state == IN and plan in PLANS else None)      # nobody signed in has none


def shown(view: AccountView) -> str:
    """The words at the row's right: signed out or unknown said so; signed in, the address, else the method by its name
    or in words («signed in with a token»), else «signed in»: never a word of the program's own."""
    if view.state != IN:                                                     # no account to name
        return WORDS[view.state]                                             # never the method's «none»
    how = WITH.get(view.method or "")                                        # None: a name, or not known here
    return view.who or named(view) or (f"{SIGNED_IN} {how}" if how else SIGNED_IN)  # the most telling one


def named(view: AccountView) -> str | None:
    """The method, where it is a name that a person knows; None for a word of the program's."""
    return view.method if view.method in NAMES else None                     # `claude.ai`


def failed(what: str, label: str, words: str) -> str:
    """That `what`, a login say, ended by itself with an error for the account `label`; `words`: its CLI's own for why."""
    return f"the {what} for {label} failed" + (f": «{words}»" if words else ", and its CLI did not say why")


def ended(what: str, label: str, state: str, wanted: str | None) -> tuple[str, bool]:
    """That `what` ended in order for the account `label`, and whether it did what it is for. `state`: what its CLI says
    right after; `wanted`: what a login (`IN`) or a sign-out (`OUT`) is for, None for a choice. «Signed in» is said only
    where the CLI says so; one that cannot say has done its work all the same."""
    if wanted is None or state == UNKNOWN:                                   # nothing to ask, or nobody can answer
        return f"the {what} for {label} is done", True                       # as its CLI ended it
    if state == wanted:                                                      # asked, and true
        return f"signed {'in to' if state == IN else 'out of'} {label}", True
    return f"the {what} for {label} ended, and {'somebody is still' if state == IN else 'nobody is'} signed in", False


def closed(label: str) -> str:
    """That a CLI's whole screen, opened to sign in, was left: nobody can say whether anybody did."""
    return f"{label}'s login is closed: if you signed in there, you stay signed in"


def _text(value: object) -> str | None:
    """`value` when it is a non-empty string, else None."""
    return value if isinstance(value, str) and value else None              # as written

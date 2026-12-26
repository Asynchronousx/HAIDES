"""What a page is told of the coding CLIs the app runs over: who each one is and, of what the page draws or says by an
ability alone, what it offers. What a CLI does not offer is not drawn. Pure: built from values; `model/state` imports
the type.

One source alone is told as well as several, since every session's row carries the sign of its CLI: of each, which CLI
it is and what its person calls the account, and once for each CLI its name and its sign (`model/cli_sign`), which its
other accounts do not repeat. Whether there is anything to tell apart is the page's to see (`js/sources`).

A page that asked for the models of an account (`models`, `model/model_list`) learns here that its answer is no longer
true: the account's number is then another one than the answer's, and the page asks again. It never asks by the clock.
"""
from __future__ import annotations

from collections import Counter                                              # the accounts nobody named
from typing import Mapping, NotRequired, Sequence, TypedDict                 # the numbers; the sources; a JSON shape

from ade.model.cli_sign import letters                                       # for the CLIs that nobody drew a sign for
from ade.model.source import DELETE, Source, own_name                        # an act of a CLI; who it is; its name

DRAWN = ("account", "agent_view", "carry", "chooses", DELETE, "leads", "login_adds", "logout", "logout_asks", "pages",
         "told", "unsigned", "worktree")                                                         # the window's
                                                                             # account, the view's row, a forget's hint,
                                                                             # a sign-out and that it opens in the pane,
                                                                             # one more sign-in and the choice among them,
                                                                             # a session's pages, a start
                                                                             # with nobody signed in, and its line for a
                                                                             # worktree of its own. The rest
                                                                             # shows by itself: an act in its row's
                                                                             # `actions`, a choice in its list


class SourceState(TypedDict):
    """A coding CLI on one account, as a page knows it."""
    id: str                                                                  # what its rows' `source` says; "": the default
    label: str                                                               # the name a person reads
    can: list[str]                                                           # what it offers of `DRAWN`
    models: NotRequired[int]                                                 # number of what `models` answers for it;
                                                                             # absent: 0, the first answer's
    cli: str                                                                 # its CLI's command: one CLI, one command
    runs: NotRequired[str]                                                   # what starts a session of it, where that
                                                                             # is more than the command
    account: str                                                             # what its person calls it, "" for no name of
                                                                             # its own
    number: NotRequired[int]                                                 # which of its CLI's it is, from 2 on: only
                                                                             # where nobody named it and there are others
    usual: NotRequired[bool]                                                 # its CLI's usual account, which every
                                                                             # terminal uses; the default one always is
    name: NotRequired[str]                                                   # the CLI's alone, with no account in it: on
                                                                             # the first source of each CLI, as its sign
    sign: NotRequired[str]                                                   # the drawing that stands for the CLI, in
                                                                             # cells (`model/cli_cells`)
    line: NotRequired[str]                                                   # and as a line, the data of one path on a
                                                                             # grid of 14: for the setting `style`
    letter: NotRequired[str]                                                 # or, where nobody drew one, a letter
    lacks: NotRequired[str]                                                  # why nothing runs on it now, as its last
                                                                             # check found: `login`, `program`
    default: NotRequired[bool]                                               # the person's starts run on it unless they
                                                                             # name another one (`model/start_source`)


def sources_state(sources: Sequence[Source], numbers: Mapping[str, int] | None = None,
                  lacking: Mapping[str, str] | None = None, chosen: str | None = None) -> list[SourceState]:
    """Every source, in the order given (the default one first), with its number in `numbers` once it has one, and with
    what it lacks, by `lacking` (`Verdict.lacks`): nothing said is nothing wrong, or not known. `chosen`:
    the id of the default account, said where there are several."""
    offered = [_offers(one, (numbers or {}).get(one.id, 0)) for one in sources]  # each with what it offers
    missed = [{"lacks": lacking[one.id]} if one.id in (lacking or {}) else {} for one in sources]  # most of them: nothing
    marks = [{"default": True} if one.id == chosen and len(sources) > 1 else {} for one in sources]  # one, or none
    return [SourceState(**said, **who, **lacks, **mark)                      # and what it is called
            for said, who, lacks, mark in zip(offered, _named(sources), missed, marks)]


def _offers(one: Source, number: int) -> dict:
    """What one of them offers, with its number when that is not the first answer's."""
    said = {"id": one.id, "label": one.label, "can": [what for what in DRAWN if one.can.offers(what)]}
    return {**said, "models": number} if number else said                    # 0: as if nobody had asked


def _named(sources: Sequence[Source]) -> list[dict]:
    """What tells each of them from the others: which CLI it is and its account's name; on the first source of each CLI
    that CLI's own name and its sign, said once for all its accounts."""
    first = {one.cli: one for one in reversed(sources)}                      # a CLI → its first source: the last one kept
    given = letters(one.cli for one in sources if one is first[one.cli] and one.sign is None)  # as a person sees them
    many = Counter(one.cli for one in sources)                               # how many accounts of each CLI
    said = []                                                                # one for each, in the same order
    for one in sources:
        name = one.cli_label or one.label                                    # without an account's name in it
        own, more = own_name(one), {"usual": True} if one.id and one.home is None else {}  # nobody named it
        if not own and one.number > 1 and many[one.cli] > 1:                 # told apart by its number
            more["number"] = one.number
        once = {"name": name} | _signed(one, given) if one is first[one.cli] else {}  # its other accounts repeat nothing
        said.append({"cli": one.cli, "account": own} | more | ({"runs": one.runs} if one.runs else {}) | once)
    return said


def source_words(sources: Sequence[Source]) -> dict[str, tuple[str, str]]:
    """What finds the sessions of each account in the filter, by the account's id: its CLI's name and the account's own;
    nothing for one alone, whose every session such a word would find."""
    if len(sources) < 2:                                                     # nothing to tell apart
        return {}
    return {one.id: (one.cli_label or one.label, one.account) for one in sources}  # "" where nobody named it


def _signed(one: Source, given: Mapping[str, str]) -> dict:
    """The sign of its CLI: the drawing, or the letter it was given."""
    if one.sign is None:                                                     # nobody drew one
        return {"letter": given[one.cli]}
    return {"sign": one.sign} | ({"line": one.line} if one.line else {})     # as its file draws it, both ways

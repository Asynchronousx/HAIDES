"""What is kept of the starts a person made, for the next one (`model/start_source`): for each folder the account last
used there, and for each account a person added the model and the effort of its last start; and the default
account, where the person chose one. Pure;
`adapters/starts_store` keeps it. Nothing else of a start is kept: no prompt, no session, no time.

The pair of the account the app runs on is not here: it stays in the settings (`last_model`, `last_effort`), where every
version of the app has it.
"""
from __future__ import annotations

from dataclasses import dataclass, field, replace                            # the shape; one more of its models

from ade.model.source import is_id                                           # what an account's id may be

VERSION = 1                                                                  # the shape's number
FOLDERS_MAX = 300                                                            # the oldest leaves
RECENT_MAX = 5                                                               # models of one account, the last first
ACCOUNTS_MAX = 100                                                           # those that were forgotten among them


@dataclass(frozen=True)
class LastChoice:
    """What the last start on an account ran with. None: it was left to the CLI."""
    model: str | None = None                                                 # the word its line was given
    effort: str | None = None                                                # the same
    recent: tuple[str, ...] = field(default=(), compare=False)               # the models its last starts named, the
                                                                             # last one first: another list only with
                                                                             # another model

    def since(self, before: LastChoice) -> LastChoice:
        """This choice, with the models that were named until now behind its own."""
        named = (self.model, *before.recent) if self.model else before.recent
        return replace(self, recent=tuple(dict.fromkeys(named))[:RECENT_MAX])  # each once


@dataclass(frozen=True)
class Starts:
    """All that is kept, each list with the last start at its end."""
    folders: tuple[tuple[str, str], ...] = ()                                # a folder, the id of the account
    accounts: tuple[tuple[str, LastChoice], ...] = ()                        # an account's id, its last choice
    default: str | None = None                                               # the account every start of the person's
                                                                             # runs on unless it names one; None: none

    def after(self, folder: str, source: str, choice: LastChoice | None) -> Starts:
        """With one more start: in `folder`, on the account of the id `source`, with `choice`; None: its choice is kept
        elsewhere."""
        folders = (*(one for one in self.folders if one[0] != folder), (folder, source))  # the last one now
        accounts = self.accounts if choice is None else (
            *(one for one in self.accounts if one[0] != source), (source, choice.since(self.choice(source))))
        return replace(self, folders=folders[-FOLDERS_MAX:], accounts=accounts[-ACCOUNTS_MAX:])  # no more than these

    def choice(self, source: str) -> LastChoice:
        """The last choice on the account of the id `source`; an empty one when there was none."""
        return dict(self.accounts).get(source, LastChoice())                 # left to the CLI


def parsed(data: object) -> Starts:
    """A parsed file as what it keeps; `ValueError`, in words, for anything else. A field that a later version added is
    passed over; of a list that is too long the last are taken."""
    if not isinstance(data, dict) or data.get("version") != VERSION:
        raise ValueError("another version or shape")                         # not this file
    folders = tuple((_text(one, "folder"), _id(one)) for one in _list(data, "folders"))  # in their order
    accounts = tuple((_id(one), LastChoice(_word(one, "model"), _word(one, "effort"), _recent(one)))
                     for one in _list(data, "accounts"))                     # in theirs
    default = None if data.get("default") is None else _id({"source": data["default"]})  # not there: none was chosen
    return Starts(folders[-FOLDERS_MAX:], accounts[-ACCOUNTS_MAX:], default)  # each as it stands there


def stored(starts: Starts) -> dict[str, object]:
    """The file's content: `parsed` undone. What could not be read again raises `ValueError`."""
    data = {"version": VERSION, "folders": [{"folder": folder, "source": id} for folder, id in starts.folders],
            "accounts": [{"source": id, "model": one.model, "effort": one.effort,
                          **({"recent": list(one.recent)} if one.recent else {})} for id, one in starts.accounts],
            **({} if starts.default is None else {"default": starts.default})}  # a version before it passes it over
    parsed(data)                                                             # refused before a file is touched
    return data                                                              # plain values


# ---- one entry of the file ------------------------------------------------------------------------------------------
def _list(data: dict, field: str) -> list[dict]:
    """The list `field` of the file, of objects alone."""
    found = data.get(field)                                                  # as stored
    if not isinstance(found, list) or not all(isinstance(one, dict) for one in found):
        raise ValueError(f"{field} is not a list of objects")                # named
    return found


def _text(one: dict, field: str) -> str:
    """A text that is not empty."""
    if not isinstance(one.get(field), str) or not one[field]:
        raise ValueError(f"no {field} in {one!r}")                           # shown: it holds no secret
    return one[field]


def _id(one: dict) -> str:
    """The id of an account; the one the app runs on has an empty one."""
    if not isinstance(one.get("source"), str) or not is_id(one["source"]):
        raise ValueError(f"not the id of an account in {one!r}")             # shown as well
    return one["source"]


def _recent(one: dict) -> tuple[str, ...]:
    """The models that were named last; none in a file of a version that did not keep them."""
    found = one.get("recent", [])
    if not isinstance(found, list) or not all(isinstance(each, str) and each for each in found):
        raise ValueError(f"recent is not a list of words in {one!r}")        # shown: it holds no secret
    return tuple(found[:RECENT_MAX])


def _word(one: dict, field: str) -> str | None:
    """A word for a start, or None."""
    return None if one.get(field) is None else _text(one, field)             # left to the CLI, or said

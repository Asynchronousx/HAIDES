"""The sources a person added beside the default one (`model.source`): which CLI, the name a person reads, and the
folder of its account. Pure. A name and a path, never a login: what is secret stays where the CLI keeps it.

The default source is there without being added, so it is not in the list: of it the file keeps its name alone, where
its person gave it one (`first_name_of`). `adapters/sources_store` keeps the file.

An account may have no name. The file then says so (`unnamed`) and holds its id in the name's place: a version from
before that takes an empty name for a damaged file, and would lose every account of it.

One that nobody named is told by its number («Claude Code 2»): each account has one, given as it is added and kept with
it, the lowest that no other of its CLI has (`next_number`). The first one's is 1, which nobody reads; so is the default
source's, which is not in the list.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, fields, replace                   # a source as its fields
from typing import Sequence                                                  # the list, in the order of adding

from ade.model.source import DEFAULT, is_id                                  # what an id may be

VERSION = 1                                                                  # the shape's number


@dataclass(frozen=True)
class AddedSource:
    """One source a person added. Its id never changes, for it stands in its rows' keys and in its files' names; its
    label may."""
    id: str                                                                  # never the default's
    cli: str                                                                 # the CLI's own name
    label: str                                                               # the name its person gave it; "": none
    home: str | None                                                         # its account's own folder; None: the CLI's
                                                                             # default one, with nothing set
    unsigned: bool = False                                                   # the person's word that it works with
                                                                             # nobody signed in; never by which key
    number: int = 0                                                          # which of its CLI's it is; 0: a file from
                                                                             # before numbers (`numbered` gives it one)

    def __post_init__(self):
        """What could not be a source, or could be taken for the default one, is refused."""
        texts = (self.id, self.cli, *(() if self.home is None else (self.home,)))  # every one a text, and none empty
        named = isinstance(self.label, str)                                  # it may have no name
        if not named or not all(isinstance(text, str) and text for text in texts) or not is_id(self.id):
            raise ValueError(f"not a source that can be added: {self.id!r}")  # named


_MARKS = ("unsigned", "number")                                              # what a file may leave out
_FIELDS = tuple(field.name for field in fields(AddedSource) if field.name not in _MARKS)  # what is kept of each
FIRST = "first_name"                                                         # the default source's name, in the file
UNNAMED = "unnamed"                                                          # that an account has none


def parsed(data: object) -> tuple[AddedSource, ...]:
    """A parsed file as its list, in its order; `ValueError`, in words, for anything else. A field that a later version
    added is passed over, so that going back a version loses no account."""
    if not isinstance(data, dict) or data.get("version") != VERSION or not isinstance(data.get("sources"), list):
        raise ValueError("another version or shape")                         # not this file
    for one in data["sources"]:                                              # each as stored
        if not isinstance(one, dict) or not set(_FIELDS) <= set(one):        # a field is missing
            raise ValueError(f"not a source of {', '.join(_FIELDS)}: {one!r}")  # shown: it holds no secret
    sources = tuple(AddedSource(**{name: one[name] for name in _FIELDS} | ({"label": ""} if one.get(UNNAMED) is True
                                else {}), unsigned=one.get("unsigned") is True, number=_number(one.get("number")))
                    for one in data["sources"])                              # checked; most say nothing of a sign-in
    if len({source.id for source in sources}) != len(sources):               # two would write one file
        raise ValueError("one id stands for two sources")                    # which is right is not known
    return sources                                                           # as added


def _number(value: object) -> int:
    """An account's number as a file has it; 0, for none, where it is anything else: no account is lost by it."""
    return value if type(value) is int and 0 < value < 10_000 else 0         # `True` is no number


def next_number(sources: Sequence[AddedSource], cli: str, first: str) -> int:
    """The number of one more account of `cli`: the lowest that none of `sources` has. `first`: the default source's
    CLI, whose 1 is taken."""
    taken = {one.number for one in sources if one.cli == cli} | ({1} if cli == first else set())  # while they are here
    return next(n for n in range(1, len(taken) + 2) if n not in taken)       # one more than there are is enough


def numbered(sources: Sequence[AddedSource], first: str) -> tuple[AddedSource, ...]:
    """`sources`, each with a number that no other of its CLI has: those a file has stay, one from before numbers gets
    its own in the file's order, and so does the second of two that have the same. `first` as `next_number` has it."""
    seen = {(first, 1)}                                                      # whose each number is
    kept = []                                                                # the numbers that stay, in the file's order
    for one in sources:
        twice = (one.cli, one.number) in seen                                # by hand
        seen.add((one.cli, one.number))
        kept.append(replace(one, number=0) if twice else one)
    for at, one in enumerate(kept):                                          # now those that have none
        if not one.number:
            kept[at] = replace(one, number=next_number(kept, one.cli, first))
    return tuple(kept)                                                       # in the same order


def first_name_of(data: object) -> str:
    """The name the default source has in a parsed file; "" where nobody gave it one, or it is no text."""
    name = data.get(FIRST) if isinstance(data, dict) else None               # most files say nothing of it
    return name if isinstance(name, str) else ""                             # no account is lost by it


def stored(sources: Sequence[AddedSource], first_name: str = "") -> dict[str, object]:
    """The file's content: `parsed` and `first_name_of` undone. A list that could not be read again raises
    `ValueError`."""
    named = {FIRST: first_name} if first_name else {}                        # beside the list: passed over by an older
    data = {"version": VERSION, **named, "sources": [_kept(source) for source in sources]}  # version, as a field is
    parsed(data)                                                             # refused before a file is touched
    return data                                                              # plain values


def _kept(source: AddedSource) -> dict[str, object]:
    """One of them as the file holds it: every field, in its order; a mark only where it is set."""
    kept = {name: value for name, value in asdict(source).items() if name in _FIELDS or value}  # `_MARKS`
    return kept if source.label else {**kept, "label": source.id, UNNAMED: True}  # its id where an older version looks

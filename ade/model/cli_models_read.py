"""What is taken from the list of models that a described CLI prints (`model/cli_models` says how it is written). Pure.

An answer is a program's word and no more: an id that could be read as an option is passed over, a name is made safe
to show, and of a list without end the first `MODELS_MAX` are taken.
"""
from __future__ import annotations

import json                                                                  # one of the three ways a list is printed
import re                                                                    # what an id can be; columns
from dataclasses import dataclass                                            # one of them
from typing import TYPE_CHECKING, Iterable, Iterator                         # what a path leads to

from ade.model.terminal.safe_text import one_line                            # a name, made safe

if TYPE_CHECKING:                                                            # it reads with this module
    from ade.model.cli_models import Models

JSON, LINES, TABLE = "json", "lines", "table"                                # the three ways
FORMS = (LINES, JSON, TABLE)                                                 # nothing else
MODELS_MAX, EFFORTS_MAX = 3000, 16                                           # a provider lists hundreds, and there may
#                                                                              be some; words for how hard to think
NAME_MAX = 80                                                                # characters of a name
ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@+~-]{0,127}")                    # one word, and never an option
COLUMN = re.compile(r"[\w-]+")                                               # a name in a table's head

_COLUMNS = re.compile(r"\s{2,}|\t")                                          # between an id and its name
_PLACE = re.compile(r"\{([\w-]+)\}")                                         # a column, in the form of an id


@dataclass(frozen=True)
class Model:
    """One of them."""
    id: str                                                                  # what a start is given
    name: str                                                                # what a person reads
    efforts: tuple[str, ...] = ()                                            # how hard it can be told to think; empty:
                                                                             # nothing is said of that
    group: str = ""                                                          # its provider; "": nobody said

    @property
    def bare(self) -> str:
        """The id without its provider, where that stands before it."""
        rest = self.id.removeprefix(self.group) if self.group else ""
        return rest[1:] if rest != self.id and rest[1:] and not rest[0].isalnum() else self.id


def read(by: "Models", printed: str) -> tuple[Model, ...]:
    """The models in what the line printed, in the CLI's own order, each once; none in an answer of another form."""
    found: dict[str, Model] = {}
    for one in {JSON: _of_json, TABLE: _of_table, LINES: _of_lines}[by.form](by, printed):
        if ID.fullmatch(one.id) and ID.fullmatch(one.bare):                  # a head, a sentence, an option: no id
            name, group = one_line(one.name, NAME_MAX), one_line(one.group, NAME_MAX)  # what a person reads
            found.setdefault(one.id, Model(one.id, name or one.id, one.efforts, group))
        if len(found) == MODELS_MAX:
            break
    return tuple(found.values())


def names(printed: str, model: Model) -> bool:
    """Whether an answer names this model: an object of a JSON answer that holds its id, or its provider and the id
    without it; else a line that begins with its id."""
    try:
        left = [json.loads(printed)]
    except (ValueError, RecursionError):                                     # for people
        return any(_COLUMNS.split(line.strip())[0] == model.id for line in printed.splitlines())
    while left:                                                              # from the outside in
        one = left.pop()
        if isinstance(one, dict):
            said = {value for value in one.values() if isinstance(value, str)}
            if model.id in said or model.group and {model.group, model.bare} <= said:
                return True
        left.extend(one.values() if isinstance(one, dict) else one if isinstance(one, list) else ())
    return False


def _of_lines(by: "Models", printed: str) -> Iterator[Model]:
    """Each line's id and name. Where the file says what ends the provider in an id, a word without it is no model."""
    for line in printed.splitlines():
        id, *names = _COLUMNS.split(line.strip())
        group, sign, bare = id.partition(by.group) if by.group else ("", "", id)
        if not by.group or sign and group and bare:
            yield Model(id, names[0] if names else bare, group=group)


def _of_table(by: "Models", printed: str) -> Iterator[Model]:
    """Each row below the first line that names every column the file does. A row with another number of columns than
    the head has cannot be told apart, and is none."""
    needed = {*_PLACE.findall(by.id), *filter(None, (by.name, by.group)), *dict(by.thinks)}
    head: list[str] = []                                                     # not seen yet
    for line in printed.splitlines():
        cells = _COLUMNS.split(line.strip())
        if not head:                                                         # what stands above it is no model
            head = cells if needed <= set(cells) else []
        elif len(cells) == len(head):
            row = dict(zip(head, cells))
            thinks = by.levels and all(row[key] == wanted for key, wanted in by.thinks)
            yield Model(_PLACE.sub(lambda place: row[place[1]], by.id), row.get(by.name, ""),
                        by.levels if thinks else (), row.get(by.group, ""))


def _of_json(by: "Models", printed: str) -> Iterator[Model]:
    """Each one's id, name, efforts and provider, of those that say what `only` asks."""
    try:
        answer = json.loads(printed)
    except (ValueError, RecursionError):                                     # cut short, or something else
        return
    for one in under([answer], by.at):
        if all(wanted in _texts(under([one], key)) for key, wanted in by.only):
            efforts = _texts(under([one], by.efforts)) if by.efforts else ()
            yield Model(first(one, by.id), first(one, by.name),            # an empty id is none
                        tuple(effort for effort in efforts if ID.fullmatch(effort))[:EFFORTS_MAX],
                        first(one, by.group))


def first(one: object, key: str) -> str:
    """The first text that `key` leads to in one of them; "" where the file names no key, or there is none."""
    return next(iter(_texts(under([one], key))), "") if key else ""


def under(values: Iterable[object], path: str) -> list[object]:
    """What `path` leads to below each of these; a list on the way, or at its end, is taken apart."""
    values = list(_apart(values))
    for key in filter(None, path.split(".")):                                # none: they themselves
        values = list(_apart(one[key] for one in values if isinstance(one, dict) and key in one))
    return values


def _apart(values: Iterable[object]) -> Iterator[object]:
    """These, and in the place of a list what it holds."""
    for one in values:
        yield from one if isinstance(one, list) else (one,)


def _texts(values: Iterable[object]) -> tuple[str, ...]:
    """The texts among them, each once; `true` and `false` as they are written."""
    said = (json.dumps(one) if isinstance(one, bool) else one for one in values)
    return tuple(dict.fromkeys(one for one in said if isinstance(one, str)))

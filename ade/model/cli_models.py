"""The models a described CLI has for an account: what its file says of them (the table `[models]`), and what gives a
start one of them. What is taken from the CLI's own list is `model/cli_models_read`. Pure: the lines are run by
`usecases/held_models`.

HAIDES has no list of its own for any CLI. A CLI lists its models and takes one, on the line of a start (`model`) or by
a line that is run before the session's terminal opens (`before`); or it takes one and lists none, and a person names
it.
"""
from __future__ import annotations

import re                                                                    # the checks of a value
from dataclasses import dataclass                                            # the shapes
from typing import Callable                                                  # a check of a value

from ade.model import cli_models_read as reading                             # what a list prints
from ade.model.cli_models_read import (COLUMN, EFFORTS_MAX, FORMS, ID, JSON, LINES, MODELS_MAX, NAME_MAX, TABLE,
                                       Model)                                # one of them, and how a list is written
from ade.model.cli_models_set import SetBy, set_of                           # which one a person has set there
from ade.model.cli_table import (KEYS, VARIABLE, DescriptionError, Table, flag, key_path, line_of, matching, one_text,
                                 table_of, words)                                 # one table, its values checked
from ade.model.line_fill import check_places, filled_in                      # the line `before`

__all__ = ("EFFORTS_MAX", "FORMS", "JSON", "LINES", "MODELS_MAX", "NAME_MAX", "TABLE", "Model", "Models", "models_of")
PLACES = ("id", "folder", "model", "provider", "bare")                       # what the line `before` can hold
SETUP_MAX = 120                                                              # characters: a part of one sentence

_FORM = re.compile(r"[A-Za-z0-9._:/@-]*(?:\{[\w-]+\}[A-Za-z0-9._:/@-]*)+")   # an id, put together from columns
_SIGN = re.compile(r"[/:]")                                                  # between a provider and its model
_SHOWN = re.compile(rf"(?!\s)[^\x00-\x1f\x7f-\x9f\u200b-\u200f\u2028-\u202e\u2066-\u2069]{{1,{SETUP_MAX}}}")  # words


@dataclass(frozen=True)
class Models:
    """The table `[models]`. In a list printed for people each line is an id, and perhaps its name in the next column;
    in a table the head names the columns; in JSON the file names the keys of the answer, those on the way to one with
    dots between them."""
    listed: tuple[str, ...] = ()                                             # the line that prints them; empty: none
                                                                             # does, and a person names one
    model: tuple[str, ...] = ()                                              # what gives a start one: `{model}`; empty:
                                                                             # `before` does
    effort: tuple[str, ...] | None = None                                    # and one of its efforts: `{effort}`
    form: str = LINES                                                        # one of `FORMS`
    at: str = ""                                                             # where the list is; empty: it is the whole
    id: str = ""                                                             # in one of them: its id; of a table: how
                                                                             # it is put together, `{provider}/{model}`
    name: str = ""                                                           # its name; empty: it has none
    efforts: str = ""                                                        # its efforts; empty: it names none
    only: tuple[tuple[str, str], ...] = ()                                   # what one says that is meant for people
    group: str = ""                                                          # its provider: a key, a column, or in a
                                                                             # list the sign that ends it in the id
    thinks: tuple[tuple[str, str], ...] = ()                                 # of a table: what one says that can think
    levels: tuple[str, ...] = ()                                             # and the efforts that it then takes
    before: tuple[str, ...] = ()                                             # run before the terminal of a session that
                                                                             # is to have a model: `PLACES`
    before_effort: tuple[str, ...] = ()                                      # the same line where an effort is set too:
                                                                             # `{effort}`
    ready: tuple[str, ...] = ()                                              # asked again and again before a first
                                                                             # prompt, until its answer names the model
    forgets: bool = False                                                    # a session opened again has not the model
                                                                             # it was started with: it is given anew
    variables: tuple[tuple[str, str], ...] = ()                              # what the lines that only ask, `listed`
                                                                             # and that of `set_by`, run with as well
    setup: str = ""                                                          # where a person sets models up in the CLI
    set_by: SetBy | None = None                                              # how to know which one is set there

    def read(self, printed: str) -> tuple[Model, ...]:
        """The models in what the line printed, in the CLI's own order, each once; none in an answer of another form."""
        return reading.read(self, printed)

    def words(self, known: tuple[Model, ...], model: str | None, effort: str | None) -> tuple[str, ...]:
        """The arguments that give a start this model and this effort; they stand before its own. `known`: what the CLI
        has listed, empty while that is not known: then anything that can be an id is passed on, and the CLI judges.
        Raises `ValueError` with what is wrong."""
        given, chosen = (), [one for one in known if model in (None, one.id)]  # without a model: the CLI's own
        if model is not None:
            if not ID.fullmatch(model) or known and not chosen:
                raise ValueError(f"no model of that name: {model!r}")
            given += tuple(one.replace("{model}", model) for one in self.model)
        if effort is not None:
            if self.effort is None:                                          # it has no such choice
                raise ValueError("it is not asked for an effort")
            if not ID.fullmatch(effort) or known and not any(effort in one.efforts for one in chosen):
                raise ValueError(f"no effort of that name: {effort!r}")
            given += tuple(one.replace("{effort}", effort) for one in self.effort)
        return given

    def asks(self, model: Model, folder: str) -> tuple[str, ...]:
        """The line that says whether the CLI has this model in `folder` by now; `reading.names` reads its answer."""
        return filled_in(self.ready, {"folder": folder, "model": model.id, "provider": model.group, "bare": model.bare})

    def first(self, model: Model, id: str, folder: str, effort: str = "") -> tuple[str, ...]:
        """The line that gives the session `id` in `folder` this model, and this effort where one is set and the file
        has a line for it."""
        return filled_in(self.before_effort if effort and self.before_effort else self.before, {
            "id": id, "folder": folder, "model": model.id, "provider": model.group, "bare": model.bare,
            "effort": effort})


# ---- the table ----------------------------------------------------------------------------------------------------
def models_of(table: Table | None, ours: bool) -> Models | None:
    """The table `[models]`, for a CLI whose start can be given a model; None without one. `ours`: the app makes the id
    of a session, so a line can be run on it before there is one."""
    if table is None:                                                        # nothing said
        return None
    listed = table.take("list", line_of(), False) or ()                      # none: a person names one
    form = table.take("read", matching(re.compile("|".join(FORMS)), f"one of {', '.join(FORMS)}"), bool(listed))
    if form is not None and not listed:                                      # there is nothing to read
        raise DescriptionError("models.list", "is missing")
    keys = {JSON: _json_keys, TABLE: _table_keys, LINES: _lines_keys}.get(form, lambda table: {})(table)
    efforts = bool(keys.get("efforts") or keys.get("levels"))                # it names some
    effort = table.take("effort", line_of("effort"), efforts)                # what it names can be given
    if effort is not None and not efforts:                                   # and what can be given is named
        raise DescriptionError("models.effort", "needs `efforts`: the key of a JSON answer that names them, or beside "
                                                "a table the words themselves")
    before = table.take("before", _before(*PLACES), False) or ()
    before_effort = table.take("before_effort", _before(*PLACES, "effort"), False) or () if before else ()
    ready = table.take("ready", _ready, False) or () if before else ()       # of a session that is made first
    model = table.take("model", line_of("model"), not before) or ()
    forgets = table.take("forgets", flag, False) or False
    if forgets and not model:                                                # `before` makes a session with its model
        raise DescriptionError("models.forgets", "needs `model`: what gives a session its model again")
    _fits(before, model, listed, keys.get("group", ""), ours)
    models = Models(listed, model, effort, form or LINES, before=before, before_effort=before_effort, ready=ready,
                    forgets=forgets, variables=table.take("variables", _variables, False) or (),
                    set_by=set_of(table.table("set", False)),
                    setup=table.take("setup", matching(_SHOWN, f"{SETUP_MAX} characters of text at most"), False) or "",
                    **keys)
    table.done()                                                             # nothing else in it
    return models


def _json_keys(table: Table) -> dict[str, object]:
    """The keys of a JSON answer."""
    return {**{key: table.take(key, key_path, key == "id") or "" for key in ("at", "id", "name", "efforts", "group")},
            "only": table.take("only", _said, False) or ()}


def _table_keys(table: Table) -> dict[str, object]:
    """The columns of a table that is printed for people, by their names in its head."""
    column = matching(COLUMN, "a column's name, one word of the head")
    thinks = table.take("thinks", _said, False) or ()
    levels = table.take("efforts", _levels, bool(thinks)) or ()              # each goes with the other
    if levels and not thinks:
        raise DescriptionError("models.thinks", "is missing: it says which of them take `efforts`")
    return {"id": table.take("id", matching(_FORM, "made of columns, as `{provider}/{model}`")),
            "name": table.take("name", column, False) or "", "group": table.take("group", column, False) or "",
            "thinks": thinks, "levels": levels}


def _lines_keys(table: Table) -> dict[str, object]:
    """What there is to say of a line for each model."""
    sign = matching(_SIGN, "the sign after the provider in an id, `/` or `:`")
    return {"group": table.take("group", sign, False) or ""}


def _levels(key: str, value: object) -> tuple[str, ...]:
    """The words for how hard a model can be told to think."""
    levels = words(key, value)
    if not levels or len(levels) > EFFORTS_MAX or not all(ID.fullmatch(one) for one in levels):
        raise DescriptionError(key, f"is not a list of 1 to {EFFORTS_MAX} words")
    return levels


def _before(*places: str) -> Callable[[str, object], tuple[str, ...]]:
    """A check of the line that is run before a session's terminal opens."""
    def check(key: str, value: object) -> tuple[str, ...]:
        """The arguments; they say whose model it is, and which."""
        line = words(key, value)
        held = check_places(key, line, places)
        if "id" not in held or not held & {"model", "bare"} or "effort" in places and "effort" not in held:
            raise DescriptionError(key, "does not hold {id} and {model}, or {id} and {bare}"
                                        + (", and {effort}" if "effort" in places else ""))
        return line
    return check


def _ready(key: str, value: object) -> tuple[str, ...]:
    """The line that is asked whether a model is there yet."""
    check_places(key, line := words(key, value), PLACES[1:])                 # there is no session yet
    return line


def _variables(key: str, value: object) -> tuple[tuple[str, str], ...]:
    """Variables, each with its text."""
    name = matching(VARIABLE, "a table of variables")
    return tuple((name(key, of), one_text(key, one)) for of, one in table_of(key, value).items())


def _fits(before: tuple[str, ...], model: tuple[str, ...], listed: tuple[str, ...], group: object, ours: bool) -> None:
    """What the line `before` needs beside it."""
    if not before:
        return
    if model:                                                                # said twice, perhaps not the same
        raise DescriptionError("models.model", "has no meaning beside `before`, which gives a session its model")
    if not ours:                                                             # nobody knows the session yet
        raise DescriptionError("models.before", "needs an id that is known before the session: [id] from = \"ours\"")
    if not listed:                                                           # the list is what judges a name
        raise DescriptionError("models.list", "is missing: `before` is run only for a model that the CLI lists")
    if not group and any(place in one for one in before for place in ("{provider}", "{bare}")):
        raise DescriptionError("models.group", "is missing: it tells the provider that `before` holds")


def _said(key: str, value: object) -> tuple[tuple[str, str], ...]:
    """What a model must say: each key of the answer, or each column, with its text, or with true or false."""
    name = matching(KEYS, "a table of keys of the answer")
    return tuple((name(key, of), str(one).lower() if isinstance(one, bool) else one_text(key, one))
                 for of, one in table_of(key, value).items())

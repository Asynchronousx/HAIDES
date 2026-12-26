"""The shape of a command-table entry and of its answer; argument checking. Pure.

A `Spec` is entered once and its name never changes afterwards. The page and the control endpoint send
`{name, args}` and get the same `Answer`.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # the entry
from enum import Enum                                                        # the three kinds
from typing import Mapping, NotRequired, Sequence, TypedDict                 # arguments in, JSON out

from ade.model.state import TrustOffer                                       # a refusal's offer

ARG_TYPES = ("str", "int", "bool", "path", "session", "choice", "names", "text")  # `names`: a list of names; `text`:
#                                                                              read by the client on standard input


class Kind(str, Enum):
    """The three kinds of command; which session may call one is `model/may`'s."""
    OPEN = "open"                                                            # the window and the person's terminals
    LEAD = "lead"                                                            # only the session that leads the others
    PERSON = "person"                                                        # only the window


@dataclass(frozen=True)
class Arg:
    """One argument of a command."""
    name: str                                                                # its key in `args`
    type: str                                                                # one of ARG_TYPES
    required: bool = True                                                    # False: may be left out
    choices: tuple[str, ...] = ()                                            # for `choice`
    help: str = ""                                                           # one line
    open: bool = False                                                       # for `choice`: other words go through, for
                                                                             # its command to judge (`one_of`)


@dataclass(frozen=True)
class Spec:
    """One command: its name, its kind, its arguments and one line of help."""
    name: str                                                                # never changed once entered
    kind: Kind                                                               # who may call it
    args: tuple[Arg, ...]                                                    # in the order the client takes them
    help: str                                                                # one line, read by a managing session
    changes_view: bool = False                                               # refused to callers in the quiet period
    view_if: str | None = None                                               # a bool argument that makes it change the view
    twice: str = ""                                                          # a person is asked for a second press: what it
    #                                                                          does, after «again to»; "": one is enough


class ArgError(ValueError):
    """An argument that is missing, unknown or of the wrong type; the message names it."""


class ArgInfo(TypedDict):
    """An argument as the table's listing gives it."""
    name: str
    type: str
    required: bool
    choices: list[str]
    help: str


class SpecInfo(TypedDict):
    """A command as the table's listing gives it: what `ade` prints and a managing session reads."""
    name: str
    kind: str
    args: list[ArgInfo]
    help: str
    twice: NotRequired[str]                                                  # there for an act a person presses twice


class Answer(TypedDict, total=False):
    """What every call answers, by either way in: `{ok: true, result}` or `{ok: false, error}`; a resume refused for
    its folder also carries the offer apart from its words (`trust`, `model/trust`). `before`: what the session that
    leads the others reads before its first answer (`usecases/lead`)."""
    ok: bool
    result: object
    error: str
    trust: TrustOffer
    before: str


_EXPECTED = {                                                                # each type, as the refusal names it
    "str": "a string", "int": "an integer", "bool": "true or false", "path": "a non-empty path",
    "session": "a session's id, prefix or name", "choice": "one of the choices", "names": "a list of key names",
    "text": "a text on standard input",
}


def _fits(arg: Arg, value: object) -> bool:
    """True when `value` has the argument's type. Strict: `"14"` is not an integer and `1` is not a boolean, so a
    client converts its strings by the spec before it sends them."""
    if arg.type == "int":                                                    # a whole number, not a boolean
        return isinstance(value, int) and not isinstance(value, bool)        # `True` is an int in Python
    if arg.type == "bool":                                                   # JSON true or false
        return isinstance(value, bool)                                       # never 0, 1 or "yes"
    if arg.type == "names":                                                  # a list of named keys
        return isinstance(value, (list, tuple)) and all(isinstance(v, str) and v for v in value)  # each a name
    if not isinstance(value, str):                                           # the other types are strings     
        return False                                                         # a number, a list, an object
    if arg.type == "path":                                                   # names a file or a folder
        return value != "" and "\x00" not in value                           # never empty, never a NUL
    if arg.type == "session":                                                # resolved later by `find_row`
        return value.strip() != ""                                           # an empty name names nobody
    if arg.type == "choice":                                                 # one of a list, closed unless it is `open`
        return arg.open or value in arg.choices                              # exactly as written
    return True                                                              # `str`, `text`: any text


def _short(value: object) -> str:
    """A value as a refusal quotes it: its repr, cut at 60 characters."""
    text = repr(value)                                                       # what was sent
    return text if len(text) <= 60 else text[:57] + "..."                    # never a whole pasted file


def _wrong(command: str, arg: Arg, choices: Sequence[str], value: object) -> ArgError:
    """The refusal of a value: the command, the argument, what it must be, and the value."""
    listed = f" {list(choices)}" if arg.type == "choice" else ""             # the choices, when there are some
    return ArgError(f"{command}: argument {arg.name!r} must be {_EXPECTED[arg.type]}{listed}, not {_short(value)}")


def one_of(command: str, name: str, choices: Sequence[str], value: object) -> None:
    """For the command of an `open` choice, once it knows from the other arguments which words there are: `ArgError`, in
    the words of `check_args`, when the argument `name` is none of `choices`."""
    if value not in choices:                                                 # exactly as written
        raise _wrong(command, Arg(name, "choice"), choices, value)           # named, with those there are


def check_args(spec: Spec, args: Mapping[str, object]) -> dict[str, object]:
    """Check `args` against the spec and return them complete: an unknown or missing name, a wrong type or a value
    outside `choices` raises `ArgError`; an optional one left out is absent from the result. A `session` stays the
    string the caller gave: `model.session.find_row` resolves it in the handler.

    A null value counts as left out. Types are strict (see `_fits`); a `names` list comes back as a list."""
    if not isinstance(args, Mapping):                                        # `args` must be an object
        raise ArgError(f"{spec.name}: the arguments are not an object: {_short(args)}")  # named
    known = {a.name: a for a in spec.args}                                   # the spec's arguments by name
    unknown = [k for k in args if k not in known]                            # names the spec does not have
    if unknown:                                                              # refused, the first one named
        raise ArgError(f"{spec.name}: unknown argument {_short(unknown[0])}")  # with what was sent
    out: dict[str, object] = {}                                              # the checked arguments
    for arg in spec.args:                                                    # in the spec's order
        value = args.get(arg.name)                                           # null and absent read alike
        if value is None:                                                    # left out
            if arg.required:                                                 # but it may not be
                raise ArgError(f"{spec.name}: argument {arg.name!r} is missing")  # named
            continue                                                         # absent from the result
        if arg.type not in _EXPECTED:                                        # a spec with a type of no meaning
            raise ArgError(f"{spec.name}: argument {arg.name!r} has an unknown type {arg.type!r}")
        if not _fits(arg, value):                                            # the wrong type, or not a choice
            raise _wrong(spec.name, arg, arg.choices, value)                 # named, with the value
        out[arg.name] = list(value) if arg.type == "names" else value        # a tuple of names becomes a list
    return out                                                               # complete and checked


def spec_info(spec: Spec) -> SpecInfo:
    """A spec as plain JSON, for `Table.listing`."""
    args = [ArgInfo(name=a.name, type=a.type, required=a.required, choices=list(a.choices), help=a.help)
            for a in spec.args]                                              # each argument, in order
    info = SpecInfo(name=spec.name, kind=spec.kind.value, args=args, help=spec.help)  # the listing's entry
    return {**info, "twice": spec.twice} if spec.twice else info             # said only where it is asked


def ok(result: object = None) -> Answer:
    """The answer of a call that ran."""
    return Answer(ok=True, result=result)                                    # `{ok: true, result}`


def refused(error: str) -> Answer:
    """The answer of a call that was refused or failed, with the reason as written."""
    return Answer(ok=False, error=error)                                     # `{ok: false, error}`

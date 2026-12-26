"""A coding CLI as a file describes it: its names, the drawing that stands for it (`model/cli_sign`), its program, what
to pass it to start a session, to take one up again and to show its own overview, how to know that its server runs,
where a session's id comes from, what ends a turn, how it lists the models of an account (`model/cli_models`) and its
own sessions, when it does (`model/cli_sessions`), and where its own record of a session is (`model/cli_answer`). Pure:
the files are read by `adapters/descriptions`; those of the app are in `ade/clis/`.

The file is TOML, data and never code:
- **a line is a list of arguments**, what follows the program and never the program itself: no file can make the app run
  anything but the one program it names, and nothing in it is text for a shell;
- **`{prompt}` and `{id}`**, and `{model}` and `{effort}`, are filled inside the argument they stand in, which is never
  split: a prompt is one argument whatever it holds;
- **two keys of `[lines]` are typed in the CLI's terminal**, when a person stops a session, and nothing else of the file
  ever is: `interrupt`, the control keys that end a turn, and `end_commands`, its own command that ends what a turn cut
  short leaves running;
- **the lines of `[install]` are shown to a person**, who copies one and runs it, or not: the app runs neither;
- **a file is taken whole or not at all**: a key that is unknown, missing or wrong refuses it, by the key's name, and so
  does one that would do nothing beside another.
"""
from __future__ import annotations

import json                                                                  # a listing that is one answer
import re                                                                    # the shapes of names, ids and places
import tomllib                                                               # text to a table: nothing is read here
from dataclasses import dataclass                                            # the description
from typing import Callable, Mapping                                         # a check of a value; a table

from ade.model.cli_answer import Answer, answer_of                           # and of what was said in one
from ade.model.cli_carry import Carry, carry_of, why_not                     # how one goes on with another account
from ade.model.cli_cells import cells_of                                     # its sign in cells, as a page draws one
from ade.model.cli_models import Models, models_of                           # what it says of the models it has
from ade.model.cli_models_read import first, under                            # a way through a printed answer
from ade.model.cli_sessions import PLAIN_ID, REASONS, STATES, Sessions       # and of the sessions it lists itself
from ade.model.cli_sign import PATH, PATH_MAX                                # the drawing that stands for it
from ade.model.cli_table import (BESIDE, JSON_LINES, PLACE, PLAIN, VARIABLE, WORD, DescriptionError, Table, flag,
                                 key_path, line_of, matching, one_text, table_of, words)  # one table, its values checked
from ade.model.path_form import LINUX, MACOS, WINDOWS                        # the systems' names

OURS, REPORT, LIST, NONE = "ours", "report", "list", "none"                  # where an id comes from: see `Ids`
SOURCES = (OURS, REPORT, LIST, NONE)                                         # nothing else
LABEL_MAX = 40                                                               # what a row and a menu have room for
KEYS_MAX = 4                                                                 # pressed to end a turn
SYSTEMS = (LINUX, MACOS, WINDOWS)                                            # where one can run

_NAME = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")                               # a source's id and a file's name hold it
_PROGRAM = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,63}")                   # a name to look up, never a path
_DIGITS = re.compile(r"\{hex:([1-9][0-9]?)\}")                               # in a shape: so many hexadecimal digits
_SIGNS = re.compile(r"\{(hex|word):([1-9][0-9]?)\}")                         # those, or so many letters and digits
_SETS = {"hex": "[0-9a-f]", "word": "[A-Za-z0-9]"}                           # what each of them stands for
_COLUMNS = re.compile(r"\s{2,}|\t")                                          # between two columns of a listing
_TITLE = re.compile(r"[^{}]*\{name\}(?:[^{}]+\{folder\})?")                  # the form of a window title
_SIGN = re.compile(r"[^\w\s]\s+")                                            # one sign alone, before a name
_FOLDER = re.compile(r"(?!\.+(?:/|$))[A-Za-z0-9._-]+(?:/(?!\.+(?:/|$))[A-Za-z0-9._-]+){0,7}")  # one below another
_LINES_FILE = re.compile(rf"{_FOLDER.pattern}(?<=[A-Za-z0-9_-][.]{JSON_LINES})")  # such a file, below a folder
_KEY = re.compile(r"[\x01-\x08\x0b\x0c\x0e-\x1f]")                           # Escape, Ctrl+C …: no letter, no Tab and
                                                                             # no Enter, which can answer a question
_SHOWN = re.compile(r"[!-~](?:[ -~]{0,298}[!-~])?")                          # ASCII alone: none that looks like another
_WEB = re.compile(r"https://[a-z0-9.-]+(?:/[A-Za-z0-9._~/#-]*)?")            # no user in it, no question
_COMMAND = re.compile(r"/[a-z][a-z0-9-]{0,31}")                              # one of the CLI's own, no words for its
                                                                             # model


@dataclass(frozen=True)
class Server:
    """The CLI's own server, which keeps its sessions when their terminals close."""
    start: tuple[str, ...]                                                   # starts it; one that runs is left alone
    check: tuple[str, ...]                                                   # says whether it runs
    running: str                                                             # what the check prints only when it does
    needed: bool = False                                                     # its program shows nothing without it


@dataclass(frozen=True)
class IdFile:
    """A file that the CLI keeps of its sessions, for an id its program does not always tell: a JSON object on each
    line, and of two lines with one id the later one counts. Only its end is ever read (`usecases/held_ids`)."""
    path: str                                                                # below the account's folder: `….jsonl`
    id: str                                                                  # the key of a session's id
    name: str                                                                # and of its name, as the terminal tells it


@dataclass(frozen=True)
class Ids:
    """Where the id of a session comes from:

    - `OURS`: the app makes it, and the CLI takes it at the start;
    - `REPORT`: the program tells it to its terminal, in how to resume (OSC 7577);
    - `LIST`: a line of the CLI prints its sessions, each on a line of its own that ends with its title, or all in one
      JSON answer (`key` and `name` are there then), and the one a terminal shows is found by the title it tells;
    - `NONE`: it is never known, and such a session cannot be taken up again.

    A person can go on to another session inside a terminal. `told` is there when the program then says which, with its
    state (the `id` of OSC 7501)."""
    source: str = NONE                                                       # one of `SOURCES`
    shape: str | None = None                                                 # `ses_{hex:24}`; None: any plain word
    listed: tuple[str, ...] = ()                                             # the line that prints them, for `LIST`
    told: str | None = None                                                  # the shape of those the CLI makes itself;
                                                                             # None: an `id` told so is no session's
    file: IdFile | None = None                                               # beside a `REPORT`, where that is not told
    folders: tuple[str, ...] = ()                                            # options of a `REPORT`, each before a
                                                                             # folder: where the CLI keeps the session
    at: str = ""                                                             # where the list is in a JSON answer; "":
                                                                             # the answer is the list
    key: str = ""                                                            # of an id there; "": lines are printed
    name: str = ""                                                           # and of the title

    @property
    def digits(self) -> int:
        """How many hexadecimal digits one of these ids needs."""
        return sum(int(size) for size in _DIGITS.findall(self.shape or ""))  # none without a shape

    def made(self, digits: str) -> str:
        """An id of this shape out of `digits` hexadecimal digits, given at random by the caller."""
        left = iter(digits)                                                  # taken in order, each once
        return _DIGITS.sub(lambda one: "".join(next(left) for _ in range(int(one[1]))), self.shape or "")

    def fits(self, text: str) -> bool:
        """Whether `text` can be one of these ids. What a program says of itself is only a claim: nothing else may ever
        stand in a line."""
        return any(_pattern(shape).fullmatch(text) for shape in (self.shape, self.told or self.shape))  # all of it

    def titles(self, text: str) -> dict[str, str]:
        """The sessions in what the listing line printed: each id and the title at the end of its line; empty when the
        id stands there alone. Columns are two blanks or a tab apart."""
        if self.key:                                                         # one JSON answer
            return self._answered(text)
        found: dict[str, str] = {}                                           # in the order of the listing
        for line in text.splitlines():                                       # a head and an empty line hold no id
            columns = _COLUMNS.split(line.strip())
            ids = [one for one in columns if self.fits(one)] if self.shape else []  # any word would do without one
            if len(ids) == 1:                                                # a session
                found.setdefault(ids[0], columns[-1] if columns[-1] != ids[0] else "")  # the first of each stays
        return found

    def _answered(self, text: str) -> dict[str, str]:
        """The same from one JSON answer; none from what is no JSON."""
        try:
            sessions = under([json.loads(text)], self.at)
        except (ValueError, RecursionError):                                 # cut short, or something else
            return {}
        found = ((first(one, self.key), first(one, self.name)) for one in sessions)
        return {id: name for id, name in found if self.fits(id)}             # one without a name has ""


def _pattern(shape: str | None) -> re.Pattern[str]:
    """A shape as a pattern: its words as they are, `{hex:n}` and `{word:n}` as so many characters."""
    if shape is None:                                                        # none given
        return PLAIN_ID                                                      # a plain word
    parts = _SIGNS.split(shape)                                              # a text, a kind, a size, a text, …
    return re.compile("".join(re.escape(parts[n]) if n % 3 == 0 else f"{_SETS[parts[n]]}{{{parts[n + 1]}}}"
                              for n in range(len(parts)) if n % 3 != 2))     # a size goes with its kind


@dataclass(frozen=True)
class Account:
    """How a person signs in, and how a second account is kept apart."""
    variable: str | None = None                                              # names the folder of an account; None: the
                                                                             # CLI has no such variable
    login: tuple[str, ...] | None = None                                     # run in the pane; the CLI's own sign-in
    status: tuple[str, ...] | None = None                                    # exit 0: signed in, 1: signed out
    folder: str | None = None                                                # of the usual account, below the person's
                                                                             # home; None: not known
    logout: tuple[str, ...] | None = None                                    # signs it out; None: a session of it does
    logout_asks: bool = False                                                # it asks something: run in the pane
    login_adds: bool = False                                                 # one more sign-in keeps those before it
    choose: tuple[str, ...] | None = None                                    # opens the CLI's own choice among them, in the pane

    def place(self, variables: Mapping[str, str], home: str) -> str | None:
        """Where the CLI keeps the files of the account that its programs use with these variables; None: its file does
        not say."""
        usual = f"{home}/{self.folder}" if self.folder else None             # where no variable names another
        return variables.get(self.variable or "") or usual


@dataclass(frozen=True)
class Install:
    """How a person gets the CLI, in its maker's words. Shown and copied, never run by the app."""
    page: str                                                                # where its maker says it, `https://…`
    unix: str | None = None                                                  # its line for macOS and Linux; None: the
                                                                             # page alone
    windows: str | None = None                                               # and for Windows

    def for_system(self, host: str) -> str | None:
        """The one for this system."""
        return self.windows if host == WINDOWS else self.unix


@dataclass(frozen=True)
class Description:
    """One CLI. A line that is None is one the CLI does not have."""
    name: str                                                                # its file's name, and its source's id
    label: str                                                               # the name a person reads
    program: str                                                             # looked up on the PATH
    versions: tuple[str, ...]                                                # those it was run with
    start: tuple[str, ...]                                                   # a session that waits for a prompt; empty:
                                                                             # `sessions` says how
    prompt: tuple[str, ...] | None = None                                    # one that starts with it
    resume: tuple[str, ...] | None = None                                    # one taken up again
    overview: tuple[str, ...] | None = None                                  # the CLI's own view of all of them
    interrupt: tuple[str, ...] = ()                                          # what a person presses to end a turn, each
                                                                             # by itself; none: only a person can
    end_commands: str | None = None                                          # `/stop`: ends the commands that go on
                                                                             # when a turn is cut short; None: none does
    worktree: tuple[str, ...] = ()                                           # added to a start: the session has a Git
                                                                             # worktree of its own; empty: no such line
    server: Server | None = None                                             # None: sessions end with their terminals
    ids: Ids = Ids()                                                         # where a session's id comes from
    account: Account = Account()                                             # signing in
    models: Models | None = None                                             # None: a start is given no model
    history: bool = False                                                    # its terminal keeps lines above the screen
    title: str | None = None                                                 # its window title, `{name} | {folder}`,
                                                                             # when a session's name is told there and
                                                                             # not with its state (OSC 7501)
    waits: bool = False                                                      # it tells each wait for an answer, for any
                                                                             # reason; while it has said nothing yet,
                                                                             # no text is put in its input then
    marks: tuple[str, ...] = ()                                              # the variables it sets for the commands of
                                                                             # a session; the first tells one by itself
    sessions: Sessions | None = None                                         # None: it lists none, and the app keeps
                                                                             # their terminals itself
    answer: Answer | None = None                                             # None: nobody knows what was said in one,
                                                                             # and no other session gives it work
    carry: Carry | None = None                                               # None: a session stays on its account
    sign: str | None = None                                                  # None: a letter of its program stands for it
    place: int | None = None                                                 # among those that can be added, 1 the first;
                                                                             # None: after all that have one
    install: Install | None = None                                           # None: its file does not say
    systems: tuple[str, ...] = SYSTEMS                                       # those it runs on; on another it is no CLI
                                                                             # that a person can add

    @property
    def drawing(self) -> str | None:
        """Its sign as a page draws it in cells (`model/cli_cells`). None: nobody drew one."""
        return self.sign and cells_of(self.sign)                             # counted once for all who ask

    def name_in(self, title: str, folder: str = "") -> str:
        """The session's name in a window title of the form `title`; empty when it holds none. What stands before it
        there, a notice or a sign that turns while the program works, is no part of it. `folder`: the name of the one
        it works in, where that is known: it may hold the signs that stand between the two."""
        before, _, after = (self.title or "").partition("{name}")            # what the form has around it
        after = after.partition("{folder}")[0]                               # what stands between the two
        if after and folder and title == before + folder:                    # the folder alone
            return ""
        if after and folder and title.endswith(after + folder):              # known to its end: one plain word for it
            title = title[:-len(folder)] + "x"
        if not self.title or not title.startswith(before) or after not in title:  # another title: no session yet
            return ""
        name = title[len(before):]                                           # to the end, where nothing follows it
        if after:                                                            # the part before the last; a notice stands
            name = name.rpartition(after)[0]                                 # in front only of a form that begins with
            name = name if before else name.rpartition(after)[2]             # the name
        return _SIGN.sub("", name, count=1) if _SIGN.match(name) else name   # without its sign


def filled(line: tuple[str, ...], prompt: str = "", id: str = "") -> tuple[str, ...]:
    """The arguments of a line, `{prompt}` and `{id}` filled. In one pass over the file's own words: a prompt that holds
    `{id}` keeps it as it was typed. A NUL, which no argument can carry, raises `ValueError`."""
    if "\0" in prompt or "\0" in id:                                         # it would end the argument early
        raise ValueError("an argument cannot hold a NUL character")          # refused before anything starts
    values = {"prompt": prompt, "id": id}                                    # the two places
    return tuple(PLACE.sub(lambda place: values.get(place[1], place[0]), one) for one in line)  # one stays one


def parse(text: str, stem: str) -> Description:
    """The description in `text`, the content of the file `<stem>.toml`. Raises `DescriptionError`."""
    try:
        top = Table(tomllib.loads(text))                                     # its keys, taken one by one
    except (tomllib.TOMLDecodeError, RecursionError) as error:               # not TOML, or nested without end
        raise DescriptionError("", f"not TOML: {error}") from error          # with the line, as the reader says it
    name = top.take("name", matching(_NAME, "small letters, digits and dashes, 32 at most"))
    if name != stem:                                                         # two files could claim one name
        raise DescriptionError("name", f"is {name!r}, but the file is {stem}.toml")
    head = {"name": name, "label": top.take("label", _label), "program": top.take("program", matching(
        _PROGRAM, "a program's name, looked up on the PATH, never a path")), "versions": top.take("versions", words)}
    sessions = _sessions(top.table("sessions", False))                       # those it lists itself
    lines = top.table("lines", sessions is None) or Table({})                # none is needed beside such a list
    if sessions is not None:                                                 # what would do nothing then
        top.without("id", "server", "title", "history", "carry")
        lines.without("start", "prompt", "resume", "interrupt", "end_commands", "worktree")
    head |= {"history": bool(top.take("history", flag, False)), "waits": bool(top.take("waits", flag, False)),
             "marks": top.take("marks", _variables, False) or (),
             "title": top.take("title", matching(_TITLE, "a form as `{name} | {folder}`"), False),
             "systems": top.take("systems", _systems, False) or SYSTEMS,
             "sign": top.take("sign", _path, False), "place": top.take("place", _ordinal, False)}
    ids = _ids(top.table("id", False))                                       # before the lines, which hold them
    held = ("id",) if ids.source == OURS else ()                             # an id of ours is in every start
    described = Description(
        **head, ids=ids, sessions=sessions,
        start=lines.take("start", line_of(*held), sessions is None) or (),   # the one line of a CLI without a list
        prompt=lines.take("prompt", line_of("prompt", *held), False), resume=lines.take("resume", line_of("id"), False),
        overview=lines.take("overview", line_of(), False), interrupt=lines.take("interrupt", _keys, False) or (),
        end_commands=lines.take("end_commands", matching(_COMMAND, "a command of the CLI, as `/stop`"), False),
        worktree=lines.take("worktree", line_of(), False) or (),             # before all the rest of a start
        server=_server(top.table("server", False)),
        account=_account(top.table("account", False)), models=models_of(top.table("models", False), ids.source == OURS),
        answer=answer_of(top.table("answer", False)), install=_install(top.table("install", False)),
        carry=carry_of(top.table("carry", False), line_of, matching))
    if (wrong := why_not(described)) is not None:                            # it could never be done
        raise DescriptionError(*wrong)
    if ids.file is not None and described.account.folder is None:            # it would be read for some accounts only
        raise DescriptionError("account.folder", "is missing: the file that [id.file] names is below it")
    if described.answer is not None and sessions is None and ids.source == NONE:  # it is found by the id
        raise DescriptionError("answer", "needs an id, and [id] says where it comes from")
    if described.resume is not None and ids.source == NONE:                  # it could never be filled
        raise DescriptionError("lines.resume", "needs an id, and [id] says where it comes from")
    if described.end_commands and not (described.interrupt and described.resume):  # typed after the keys, in a new
        raise DescriptionError("lines.end_commands", "needs `interrupt` and `resume` beside it")  # terminal of it
    for table in (lines, top):                                               # what nobody took
        table.done()                                                         # refused by name
    return described                                                         # whole


def _ordinal(key: str, value: object) -> int:
    """A place in a row, counted from 1."""
    if isinstance(value, bool) or not isinstance(value, int) or not 1 <= value <= 99:  # `true` is a number to Python
        raise DescriptionError(key, "is not a whole number from 1 to 99")
    return value


def _systems(key: str, value: object) -> tuple[str, ...]:
    """The systems a CLI runs on: one of them at least."""
    if not isinstance(value, list) or not value or any(one not in SYSTEMS for one in value):  # `win32`, `[]`
        raise DescriptionError(key, f"is not a list of {', '.join(SYSTEMS)}, one of them at least")
    return tuple(value)


def _label(key: str, value: object) -> str:
    """What a person reads: no control character, and none that turns the direction of what follows."""
    if not isinstance(value, str) or not value.strip() or not value.isprintable() or len(value) > LABEL_MAX:
        raise DescriptionError(key, f"is not a name of 1 to {LABEL_MAX} characters")
    return value


_path = matching(PATH, f"the path of a drawing, as `M4 12h16`: SVG path data alone, {PATH_MAX} characters at most")


def _install(table: Table | None) -> Install | None:
    """The table `[install]`: the page, and a line for each system that has one."""
    if table is None:                                                        # nothing said
        return None
    line = matching(_SHOWN, "one line of text, 300 characters at most")      # read by a person before it is used
    install = Install(table.take("page", matching(_WEB, "an address, as `https://…`")), table.take("unix", line, False),
                      table.take("windows", line, False))
    table.done()                                                             # nothing else in it
    return install


def _variables(key: str, value: object) -> tuple[str, ...]:
    """A list of variables' names."""
    return tuple(matching(VARIABLE, "a list of variables' names")(key, one) for one in words(key, value))


def _server(table: Table | None) -> Server | None:
    """The table `[server]`: whole, or not there."""
    if table is None:                                                        # sessions end with their terminals
        return None
    server = Server(table.take("start", line_of()), table.take("check", line_of()), table.take("running", one_text),
                    bool(table.take("needed", flag, False)))
    table.done()                                                             # nothing else in it
    return server


def _keys(key: str, value: object) -> tuple[str, ...]:
    """A list of control keys. The app presses them itself, so none may be one that says «yes»."""
    if not isinstance(value, list) or not 0 < len(value) <= KEYS_MAX or \
            not all(isinstance(one, str) and _KEY.fullmatch(one) for one in value):  # a letter, Enter, two in one
        raise DescriptionError(key, f"is not a list of 1 to {KEYS_MAX} control keys, as \"\\u001b\" for Escape; Enter "
                                    "is none, for it could answer a question")
    return tuple(value)


def _ids(table: Table | None) -> Ids:
    """The table `[id]`; without it no id is ever known."""
    if table is None:                                                        # nothing said
        return Ids()
    source = table.take("from", matching(re.compile("|".join(SOURCES)), f"one of {', '.join(SOURCES)}"))
    signs = _DIGITS if source == OURS else _SIGNS                            # what one of ours can be made of
    shape = table.take("shape", _shape(signs), source in (OURS, LIST))       # nothing to make or to look for without it
    listed = table.take("list", line_of(), source == LIST) if source == LIST else ()  # refused below for the others
    told = table.take("told", _shape(_SIGNS), False)                         # those the CLI makes itself
    file = _id_file(table.table("file", False)) if source == REPORT else None  # as `list`: refused below for others
    folders = table.take("folders", words, False) or () if source == REPORT else ()  # as `file`
    key = table.take("id", key_path, False) or "" if source == LIST else ""  # refused below for the others
    at = table.take("at", key_path, False) or "" if key else ""              # nothing without it
    name = table.take("name", key_path) if key else ""                       # by which one is found
    table.done()                                                             # nothing else in it
    return Ids(source, shape, listed, told, file, folders, at, key, name)


def _id_file(table: Table | None) -> IdFile | None:
    """The table `[id.file]`: whole, or not there."""
    if table is None:                                                        # it keeps none
        return None
    key = matching(WORD, "one key of an object")
    path = matching(_LINES_FILE, f"the path of a file below the account's folder, `….{JSON_LINES}`")
    file = IdFile(table.take("path", path), table.take("id", key), table.take("name", key))
    table.done()                                                             # nothing else in it
    return file


def _shape(signs: re.Pattern[str]) -> Callable[[str, object], str]:
    """A check of the shape of an id: plain characters and what `signs` takes, one of them at least, and never an
    option's dash first."""
    def check(key: str, value: object) -> str:
        """The shape as it stands."""
        shape = one_text(key, value)                                         # one text
        if not signs.search(shape) or not PLAIN.fullmatch(signs.sub("", shape)) or shape[0] in "-._":
            kinds = "{hex:n}" if signs is _DIGITS else "{hex:n} or {word:n}"  # an id of ours is made of digits
            raise DescriptionError(key, f"is not letters, digits, dots, dashes and at least one {kinds}")
        return shape
    return check


def _sessions(table: Table | None) -> Sessions | None:
    """The table `[sessions]`, for a CLI that lists its sessions wherever they were started."""
    if table is None:                                                        # the app keeps their terminals itself
        return None
    lines = {"listed": table.take("list", line_of()), "attach": table.take("attach", line_of("id")),
             "start": table.take("start", line_of(), False), "prompt": table.take("prompt", line_of("prompt"), False),
             **{act: table.take(act, line_of("id"), False) for act in ("stop", "delete", "output")}}
    keys = {key: table.take(key, key_path, key in ("id", "state", "folder")) or ""  # those three each session has
            for key in ("at", "id", "state", "folder", "reason", "name", "started", "updated", "process")}
    states, reasons = (table.take(key, _meaning(ours), False) or () for key, ours in (("states", STATES),
                                                                                     ("reasons", REASONS)))
    if reasons and not keys["reason"]:                                       # words of a key that nobody named
        raise DescriptionError("sessions.reasons", "needs `reason`, the key of the answer that says what one waits for")
    table.done()                                                             # nothing else in it
    return Sessions(**lines, **keys, states=states, reasons=reasons)


def _meaning(ours: tuple[str, ...]) -> Callable[[str, object], tuple[tuple[str, str], ...]]:
    """A check of a table that gives each of the CLI's own words the one of `ours` that it stands for."""
    one = matching(re.compile("|".join(ours)), f"one of {', '.join(ours)}")
    return lambda key, value: tuple((one_text(key, word), one(f"{key}.{word}", mine))
                                    for word, mine in table_of(key, value).items())


def _account(table: Table | None) -> Account:
    """The table `[account]`, each of its keys left out where the CLI has no such thing."""
    if table is None:                                                        # nothing said
        return Account()
    account = Account(table.take("variable", matching(VARIABLE, "a variable's name"), False),
                      table.take("login", line_of(), False), table.take("status", line_of(), False),
                      table.take("folder", matching(_FOLDER, "a folder below the person's home"), False),
                      table.take("logout", line_of(), False), bool(table.take("logout_asks", flag, False)),
                      bool(table.take("login_adds", flag, False)), table.take("choose", line_of(), False))
    table.done()                                                             # nothing else in it
    return account

"""`ade <command> [arguments]`: find the running backend, send the command, print the answer as JSON; an answer that is
a text for a session to read is printed as it stands.

With no backend running it starts nothing and says so. With no command at all, `ade/__main__.py` runs
the launcher instead. This module is the one stated exception to «no network import»: it posts one request to
the loopback (`tests/guard/exceptions.py`).

The client holds no list of commands: before a command with arguments it asks the backend's table (`commands`) and
converts its strings by that command's argument types, because the table is strict (`"14"` is not an integer). A
value it cannot convert is sent as written, and the table refuses it in its own words. An argument of type `text` is
read on standard input, or from the file that `--file <path>` names: on a command line a shell would have read it first. Requests go through no proxy
and follow no redirect: the token goes to the loopback address of the control file and nowhere else.
"""
from __future__ import annotations

import json                                                                  # the request and the answer
import os                                                                    # what stands on standard input
import re                                                                    # an integer; a list of key names
import sys                                                                   # standard error
import threading                                                             # a read that may never end
import urllib.error                                                          # the error of the one request
import urllib.request                                                        # the one request, to the loopback
from typing import Mapping, Sequence                                         # arguments

from ade.adapters.control_file import ControlFile, ControlInfo               # where the backend is
from ade.adapters import boxed, hosted                                       # a sandbox around us; the host's halves
from ade.adapters.callers import session_variables                           # which session calls, if one does
from ade.adapters.env import Env                                             # the process's own environment
from ade.model.command import Answer, refused                                # what comes back

EXIT_OK, EXIT_REFUSED, EXIT_NO_BACKEND = 0, 1, 2                             # the tool's exit codes
_ROUTE = "/control"                                                          # `api.control.ROUTE` (no import across api and cli)
_SEND_TIMEOUT_S, _PROBE_TIMEOUT_S = 120.0, 2.0                               # a command may start a session; a probe is quick
_TRUE, _FALSE = frozenset({"true", "yes", "on"}), frozenset({"false", "no", "off"})  # a boolean as typed
_OR_BOXED = ", or this command runs in a sandbox and has to run outside it"  # where neither can be told from the other
_INPUT = "standard input"                                                    # as a refusal calls it
_TOO_MANY = "{name}: too many arguments: {value!r}"
_ON_LINE = ("{name}: give the text on standard input or with --file <path>: a shell would change what stands "
            "on its line")                                                   # also of a text without its `--text`
STDIN_MAX, STDIN_WAIT_S = 256 * 1024, 10.0                                   # bytes of a text; for one that never comes
_INTEGER, _NAMES = re.compile(r"[+-]?[0-9]+"), re.compile(r"[\s,]+")         # an integer; the separators of key names


class NoBackend(RuntimeError):
    """No control file: no backend runs. Nothing is started."""


class StaleBackend(RuntimeError):
    """A control file whose backend is gone: reported, not followed."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect is an answer, never followed: the token would go with it."""

    def redirect_request(self, *_args, **_kwargs):
        """Follow nothing."""
        return None                                                          # urllib then raises the 3xx as an error


_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect())  # no proxy, no redirect


def main(argv: Sequence[str], env: Env | None = None, control: ControlFile | None = None) -> int:
    """Run one command line: `argv[0]` is the command's name and the rest are its arguments, positional in the
    order of the command's `Spec` or as `--name value`. `find_backend`, `send` with `session_variables(env)`,
    `print_answer`; `NoBackend` and `StaleBackend` are said on stderr and return `EXIT_NO_BACKEND`. `env` and
    `control` default to the real ones."""
    env = hosted.env() if env is None else env                               # the process's own environment
    control = ControlFile(env) if control is None else control               # the runtime folder's file
    if not argv:                                                             # `ade` alone is `__main__`'s
        print("haides: give a command; `haides commands` lists them", file=sys.stderr)  # said
        return EXIT_REFUSED                                                  # nothing sent
    name, rest = argv[0], list(argv[1:])                                     # the command; its strings
    try:
        caller = session_variables(env)                                      # who asks; refused where no folder is known
        info = find_backend(control)                                         # a backend that runs and answers
        args = _arguments(info, name, rest, caller) if rest else {}          # converted by the table's own spec
        return print_answer(send(info, name, args, caller))                  # the table's answer, printed
    except ValueError as problem:                                            # a command line the client cannot place
        return print_answer(refused(str(problem)))                           # answered as the table would, nothing sent
    except (NoBackend, StaleBackend) as error:                               # no backend to send to
        print(f"haides: {error}; nothing was started", file=sys.stderr)      # said, never the token
        return EXIT_NO_BACKEND                                               # 2


def find_backend(control: ControlFile) -> ControlInfo:
    """`control.read()`, checked: raises `NoBackend` when there is no file and `StaleBackend` when the file's
    process is gone, its address does not answer, or this process stands in a sandbox and can tell neither."""
    info = control.read()                                                    # None: no file, or one that does not parse
    if info is None:                                                         # nothing to follow; `ade` alone starts one
        raise NoBackend(f"no backend runs: there is no control file{_OR_BOXED if boxed.own_pids() else ''}")
    seen, silence = hosted.alive(info.pid), _silence(info.address)           # its process; its port
    if words := boxed.denied(silence):                                       # forbidden: a sandbox
        raise StaleBackend(f"this command runs in a sandbox, from which HAIDES cannot be reached ({words}): "
                           "ask to run it outside the sandbox")
    if not seen:                                                             # the backend ended without removing it
        raise StaleBackend(f"the control file names a backend whose process {info.pid} is gone"
                           f"{_OR_BOXED if boxed.own_pids() else ''}: it is not followed")
    if silence is not None:                                                  # its process lives, its port is silent
        raise StaleBackend(f"the backend of the control file does not answer at {info.address}: it is not followed")
    return info                                                              # a backend that runs


def send(info: ControlInfo, command: str, args: Mapping[str, object], caller: Mapping[str, str]) -> Answer:
    """`POST <address>/control` with `Authorization: Bearer <token>` and `{command, args, caller, pid}`; the
    table's answer comes back unchanged. `pid`: this process, for a caller with no variable (`usecases/who_calls`)."""
    body = json.dumps({"command": command, "args": dict(args), "caller": dict(caller), "pid": os.getpid()}).encode("utf-8")
    request = urllib.request.Request(info.address + _ROUTE, data=body, method="POST", headers={
        "Authorization": f"Bearer {info.token}", "Content-Type": "application/json"})  # the token, in its header only
    try:
        with _open(request, _SEND_TIMEOUT_S) as response:                    # the one request
            return _answer(response.status, response.read(), info.token)     # 200: the table's answer
    except urllib.error.HTTPError as error:                                  # refused before the table, or not ade
        return _answer(error.code, error.read(), info.token)                 # its JSON, or what it said
    except (urllib.error.URLError, OSError) as error:                        # nothing answered
        reason = getattr(error, "reason", error)                             # the socket's own words
        raise StaleBackend(f"the backend at {info.address} does not answer: {reason}") from None


def in_utf8() -> None:
    """What this process prints from now on is UTF-8, as JSON between programs is (RFC 8259, 8.1): a system that gives
    its pipes an older code has no letter there for most of what the app says."""
    if hasattr(sys.stdout, "reconfigure"):                                   # the process's own stream, not a check's
        sys.stdout.reconfigure(encoding="utf-8")                             # before its first letter


def print_answer(answer: Answer) -> int:
    """Print the answer as JSON on stdout, a text alone as it stands, and return `EXIT_OK` for `ok`, else
    `EXIT_REFUSED`."""
    first_words(answer)                                                      # what the lead reads once
    in_utf8()                                                                # read by a program
    if isinstance(said := answer.get("result"), dict) and set(said) == {"text"}:  # words for a session to read
        print(said["text"], flush=True)                                      # as they stand: no quotes, no `\\n`
        return EXIT_OK
    print(json.dumps(answer, ensure_ascii=False, indent=2), flush=True)      # what a calling session reads
    return EXIT_OK if answer.get("ok") is True else EXIT_REFUSED             # 0 or 1


def first_words(answer: Answer) -> None:
    """Print what comes before an answer, and take it out: the page for the session that leads the others, which the
    backend gives with its first answer, that to this client's own question for the table included."""
    if before := answer.pop("before", None):
        in_utf8()                                                            # its signs
        print(before, flush=True)                                            # as it stands


def _open(target: "urllib.request.Request | str", timeout_s: float):
    """One request through this client's own opener (no proxy, no redirect), for this call alone: nothing is
    installed for the rest of the process (the guard pins this one call by name)."""
    return _OPENER.open(target, timeout=timeout_s)                           # the response, to be closed by the caller


def _silence(address: str) -> Exception | None:
    """None when something answers HTTP at `address` (any status: the page's guard answers 404 there), else why
    nothing did. The token is not sent."""
    try:
        with _open(address + "/", _PROBE_TIMEOUT_S):                         # a plain GET of the root
            return None                                                      # answered
    except urllib.error.HTTPError:                                           # an answer with a status
        return None                                                          # something serves there
    except Exception as error:                                               # noqa: BLE001 — refused, too late, no HTTP
        return error                                                         # nothing answers


def _answer(status: int, data: bytes, token: str) -> Answer:
    """The backend's JSON answer as it is; anything else becomes a refusal saying what came back (the token cut out,
    should a server ever say it back)."""
    try:
        value = json.loads(data.decode("utf-8"))                             # the table's answer, or a refusal's
    except ValueError:                                                       # not JSON (a page's 404 text)
        value = None                                                         # said below
    if isinstance(value, dict) and isinstance(value.get("ok"), bool):        # `{ok, result}` or `{ok: false, error}`
        return value                                                         # unchanged
    text = data[:200].decode("utf-8", "replace").replace(token, "…").strip()  # bounded, never the token
    return refused(f"the backend answered HTTP {status}, not a command's answer: {text}")  # said as it came


def _arguments(info: ControlInfo, name: str, rest: list[str], caller: Mapping[str, str]) -> dict[str, object]:
    """The command's arguments from its strings, by the argument types the backend's table lists for it; an
    unknown command gets none (the table then says it is unknown). Raises `ValueError` for a line it cannot place."""
    listing = send(info, "commands", {}, caller)                             # the table, as the backend has it
    first_words(listing)                                                     # it is given once: never lost here
    if listing.get("ok") is not True or not isinstance(listing.get("result"), list):  # not listed
        raise ValueError(f"{name}: the table could not be listed: {listing.get('error')}")  # said
    spec = next((s for s in listing["result"] if isinstance(s, dict) and s.get("name") == name), None)  # this one
    if spec is None:                                                         # the table says that it is unknown
        return {}
    texts = [one["name"] for one in spec.get("args", []) if one.get("type") == "text"]  # read, never written there
    rest, file = _filed(name, rest) if texts else (rest, None)               # `--file <path>`
    places = [one for one in spec.get("args", []) if one["name"] not in texts]  # what stands on the line
    given = _converted(name, places, rest, _ON_LINE if texts else _TOO_MANY)  # by its own types
    if any(one in given for one in texts):                                   # `--text …`
        raise ValueError(_ON_LINE.format(name=name))
    return {**given, **{one: _standard_input(name) if file is None else _file(name, file) for one in texts}}


def _filed(name: str, rest: list[str]) -> tuple[list[str], str | None]:
    """The line without `--file <path>`, and that path; None when it does not name one."""
    kept, path, tokens = [], None, iter(rest)
    for token in tokens:
        key, equals, value = token.partition("=")
        if key != "--file":
            kept.append(token)
        elif not (path := value if equals else next(tokens, "")):            # the line ended
            raise ValueError(f"{name}: --file needs a path")
    return kept, path


def _file(name: str, path: str) -> str:
    """The text of the file at `path`, as this process finds it."""
    try:
        with open(path, "rb") as file:
            data = file.read(STDIN_MAX + 1)
    except (OSError, ValueError) as error:                                   # none there, a folder, no path at all
        raise ValueError(f"{name}: {path} cannot be read: {getattr(error, 'strerror', None) or error}") from None
    return _text(name, data, path)


def _text(name: str, data: bytes, where: str) -> str:
    """`data` as UTF-8, with or without its mark; refused as a whole when it is not, or is too long. Windows' shells
    pass a text on in an older code, or in UTF-16, whose letters are cut by a zero."""
    if len(data) > STDIN_MAX:                                                # no order is that long
        raise ValueError(f"{name}: more than {STDIN_MAX} bytes {'on' if where == _INPUT else 'in'} {where}")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = "\0"
    if "\0" in text:                                                         # never sent with signs in the letters' place
        raise ValueError(f"{name}: {where} is not UTF-8: write the text into a file as UTF-8, and run "
                         f"`haides {name} … --file <path>`")
    return text


def _standard_input(name: str) -> str:
    """What stands on standard input, to its end; empty in a terminal, where nobody has given any. `ValueError` for too
    much, and for a pipe that stays open and says nothing."""
    if sys.stdin is None or sys.stdin.isatty():                              # nothing was given
        return ""
    source, held = sys.stdin.fileno(), []                                    # read past Python's buffer: a thread that is
    #                                                                          left behind holds no lock of it

    def read() -> None:
        """Every byte, to the end or to one more than there may be."""
        while sum(map(len, held)) <= STDIN_MAX and (data := os.read(source, 65536)):
            held.append(data)
    reader = threading.Thread(target=read, daemon=True)                      # ends with this process
    reader.start()
    reader.join(STDIN_WAIT_S)
    data = b"".join(held)
    if reader.is_alive():                                                    # a pipe that nobody closes
        raise ValueError(f"{name}: standard input did not end within {STDIN_WAIT_S:.0f} s: give the text as "
                         f"`haides {name} … <<'EOF'`")
    return _text(name, data, _INPUT)


def _converted(name: str, specs: list[dict], rest: list[str], over: str) -> dict[str, object]:
    """`rest` placed on the spec's arguments: `--name value` or `--name=value` by name, the others in the spec's
    order; more positional values than arguments join a last argument of type `names`, else are refused in the words
    `over`."""
    given: dict[str, list[str]] = {}                                         # texts by argument name, in order
    positional, tokens = [], iter(rest)                                      # values without a name; the line
    for token in tokens:                                                     # left to right
        if token.startswith("--") and len(token) > 2:                        # a named value
            key, equals, value = token[2:].partition("=")                    # `--name=value`
            value = value if equals else next(tokens, None)                  # or `--name value`
            if value is None:                                                # the line ended
                raise ValueError(f"{name}: --{key} needs a value")           # said
            given.setdefault(key, []).append(value)                          # kept
        else:                                                                # a positional value
            positional.append(token)                                         # placed below
    free = [a["name"] for a in specs if a["name"] not in given]              # the arguments still open, in order
    last = specs[-1] if specs else None                                      # a list of key names takes the rest
    for value in positional:                                                 # in order
        if free:                                                             # the next open argument
            given[free.pop(0)] = [value]                                     # takes it
        elif last is not None and last["type"] == "names" and last["name"] in given:  # the rest are key names
            given[last["name"]].append(value)                                # joined
        else:                                                                # no place for it
            raise ValueError(over.format(name=name, value=value))            # refused, nothing sent
    types = {a["name"]: a["type"] for a in specs}                            # each argument's type
    return {key: _typed(types.get(key), values) for key, values in given.items()}  # converted


def _typed(kind: str | None, values: list[str]) -> object:
    """The value the table takes for an argument of `kind` (the last text given, or all of them for `names`); a
    text that is not of that type is left as written, for the table to refuse by name."""
    if kind == "names":                                                      # key names, split at commas and blanks
        return [piece for value in values for piece in _NAMES.split(value) if piece]  # a list
    text = values[-1]                                                        # a name given twice: the last
    if kind == "int" and _INTEGER.fullmatch(text):                           # a whole number
        return int(text)                                                     # an integer
    if kind == "bool" and text.lower() in _TRUE | _FALSE:                    # true or false, as typed
        return text.lower() in _TRUE                                         # a boolean
    return text                                                              # a string, or a value the table refuses

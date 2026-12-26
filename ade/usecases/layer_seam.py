"""The one seam of an optional layer: the app reaches a layer only through it, and names none.

At start (`launcher.start`, once, after the settings are loaded) `install(backend, name, files)` imports the package
`name` and calls its `install(backend)`:
- absent (a `ModuleNotFoundError` whose `name` is exactly the package's), or no name given: no layer, no failure;
- present: its `install` returns None (the layer chose to stay off) or ONE object with `state(session_id, cwd)` (the
  `Layer` protocol of `usecases.row_facts`) and two attributes read once, `web` (a folder of page files, or None) and
  `modules` (a tuple of addresses). The seam, never the layer, then puts the addresses of the one form (`ADDRESS`)
  into the state's `extensions`, hands the object to `Sessions.use_layer`, and fills `files` (the mapping
  `api.server` serves under `layer/`) with the files directly in `web` whose names end in `.js`, `.mjs` or `.css`;
- anything else raised by the import or by `install` (an `ImportError` of another module, a `SyntaxError`, any
  exception): the app starts without a layer, and nothing of it is wired.
Exactly one log event per start says which, `start.layer {state}`: `none`, `off`, `failed` with `error` (the
exception's type name: never its text, never a path), or `installed` with `count` (the modules refused by their
address).

A row's answer (`row_answer`) is passed on as given when it is one (`model.layer_answer.is_answer`); a raise, or what
is not an answer, gives that row `{"failed": True}` alone, said once per row and exception type, by the type's name.
"""
from __future__ import annotations

import importlib                                                             # the optional package, by its name
import re                                                                    # the one form of a module's address
from pathlib import Path                                                     # the layer's page files
from types import ModuleType                                                 # the package, imported
from typing import Any, MutableMapping                                       # the backend; the served mapping

from ade.adapters.log import Log                                             # where a row's failure is said
from ade.model.layer_answer import failed, is_answer                         # what an answer is
from ade.model.session import Row                                            # a row, as the poll read it

ADDRESS = re.compile(r"^\.\./layer/[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*\.m?js$")  # the page's `js/main` tests the same
SUFFIXES = (".js", ".mjs", ".css")                                           # what a layer's page file may be
NONE, OFF, FAILED, INSTALLED = "none", "off", "failed", "installed"          # the start's four outcomes


def imported(name: str | None) -> ModuleType | None:
    """The package `name`, imported; None when no name is given or no package of exactly that name exists. Any
    other exception of the import (a module missing inside it, a `SyntaxError`, anything) is raised."""
    if name is None:                                                         # no package asked for
        return None                                                          # no layer
    try:
        return importlib.import_module(name)                                 # its code runs here
    except ModuleNotFoundError as error:                                     # absent, or a module missing inside it
        if error.name != name:                                               # inside: the package is broken
            raise                                                            # a failure, not an absence
        return None                                                          # absent: no layer


def extensions(modules: object) -> tuple[list[dict[str, str]], int]:
    """The state's `extensions` for the addresses `modules` (a tuple or a list), each of the one form `ADDRESS`, once,
    named by its file without the suffix; and how many were refused (another form, or not a string)."""
    if not isinstance(modules, (tuple, list)):                               # not a sequence of addresses
        raise TypeError("a layer's modules are a tuple of addresses")        # the layer fails, by this type's name
    kept = [m for m in dict.fromkeys(modules) if isinstance(m, str) and ADDRESS.fullmatch(m)]  # the one form, once
    named = [{"name": m.rsplit("/", 1)[1].rsplit(".", 1)[0], "module": m} for m in kept]  # `../layer/a.b.js` → `a.b`
    return named, len(modules) - len(kept)                                   # kept; refused


def files_of(web: object) -> dict[str, Path]:
    """The layer's page files: name → file, for each regular file directly in `web` (a folder, or None for none)
    whose name ends in one of `SUFFIXES` and whose links stay inside the folder; listed once, at install."""
    if web is None:                                                          # a layer with no page files
        return {}                                                            # nothing served
    folder = Path(web).resolve(strict=True)                                  # the folder as it is on disk
    found = {}                                                               # name → the file it leads to
    for path in sorted(folder.iterdir()):                                    # what is directly in it
        real = path.resolve()                                                # its links followed
        if path.suffix in SUFFIXES and real.parent == folder and real.is_file():  # a page file of this folder
            found[path.name] = real                                          # served under its own name
    return found                                                             # nothing else of the folder


def _wired(backend: Any, name: str | None, files: MutableMapping[str, Path]) -> tuple[str, dict[str, object]]:
    """Import, install and check the layer, then wire it whole, or not at all: the outcome and its log fields."""
    try:
        module = imported(name)                                              # absent, or its code run
        layer = None if module is None else module.install(backend)          # its one call
        if layer is None:                                                    # absent, or staying off
            return (NONE if module is None else OFF), {}                     # nothing wired
        if not callable(getattr(layer, "state", None)):                      # not a layer
            raise TypeError("a layer has a state(session_id, cwd)")          # failed, by this type's name
        kept, refused = extensions(layer.modules)                            # read once
        served = files_of(layer.web)                                         # read once, listed once
    except Exception as error:                                               # noqa: BLE001 — a layer never stops the start
        return FAILED, {"error": type(error).__name__}                       # the type's name alone
    files.update(served)                                                     # served under `layer/` from now on
    backend.hub.put("extensions", kept)                                      # the page loads these
    backend.sessions.use_layer(layer)                                        # asked for each row from the next poll
    return INSTALLED, {"count": refused}                                     # the refused addresses counted


def install(backend: Any, name: str | None, files: MutableMapping[str, Path]) -> str:
    """The start's one call: the package `name` on the seam (`_wired`), said in exactly one `start.layer` event; the
    outcome (`NONE`, `OFF`, `FAILED` or `INSTALLED`). `backend` is the launcher's `Backend`, read by its attributes."""
    state, fields = _wired(backend, name, files)                             # the whole of it
    backend.adapters.log.event("start.layer", state=state, **fields)         # once per start
    return state                                                             # for a caller that checks it


async def row_answer(layer: Any, row: Row, log: Log, said: set[tuple[str, str]]) -> object:
    """`layer.state(row.session_id, row.cwd)` as given when it is an answer; `{"failed": True}` when it raises or
    answers anything else (said once per row and exception type in `said`, by the type's name, never its text)."""
    try:
        answer = await layer.state(row.session_id, row.cwd)                  # the layer's, for this row
        if not is_answer(answer):                                            # another shape: treated as a raise
            raise TypeError("not a layer's answer")                          # said by this type's name
        return answer                                                        # as given
    except Exception as error:                                               # noqa: BLE001 — a layer never breaks the list
        once = (row.key, type(error).__name__)                               # this row, this type
        if once not in said:                                                 # not said yet
            said.add(once)                                                   # remembered for the backend's life
            log.event("layer.failed", session=row.key, error=once[1])        # the type's name, never its text
        return failed()                                                      # this row alone

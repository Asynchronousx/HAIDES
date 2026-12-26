"""Rules of the guard on Claude Code, one coding CLI among those the app may run over: what only it writes is read in
the modules made for it, `ade/model/claude/` and `ade/adapters/claude/`, and the rest of the app knows it by its port
alone (`ade/adapters/source_port.py`, `ade/model/source.py`).
"""
from pathlib import Path                                                     # the root

from tests.guard.pywalk import py_files                                      # the walkers

HOMES = ("ade/model/claude/", "ade/adapters/claude/")                        # where they belong
FIELDS = frozenset({"waitingFor", "sessionId", "forkParentSessionId"})       # its list's and its job files' fields
SUFFIX = ".jsonl"                                                            # its transcripts' file names
MODEL, ADAPTER = "ade.model.claude", "ade.adapters.claude"                   # the same homes, as an import names them
MAY_NAME_IT = ("ade/adapters/", "ade/launcher.py")                           # the sources' builder, an adapter that
                                                                             # looks for its program; the root


def claude_fields(root: Path) -> "list[str]":
    """A string of the app that is one of Claude Code's field names, or holds its transcripts' suffix, outside `HOMES`;
    docstrings and comments may name both."""
    return [f"{f.rel}:{line}: {text!r} is Claude Code's own: only {' and '.join(HOMES)} may read it"
            for f in py_files(root, "ade") if not f.rel.startswith(HOMES)   # every other module of the app
            for text, line in f.strings() if text in FIELDS or SUFFIX in text]  # each literal


def claude_behind_its_port(root: Path) -> "list[str]":
    """An import of `ade.model.claude` outside `HOMES`, or one of `ade.adapters.claude` in a model, a use case, an
    endpoint or the client: each asks the port instead, whichever CLI is behind it."""
    out = []                                                                 # violations
    for f in py_files(root, "ade"):                                          # every module of the app
        if f.rel.startswith(HOMES):                                          # its own modules
            continue                                                         # they know each other
        denied = (MODEL,) if f.rel.startswith(MAY_NAME_IT) else (MODEL, ADAPTER)  # what this one may not name
        lines = {line for module, line in f.imports() if f"{module}.".startswith(tuple(f"{d}." for d in denied))}
        out += [f"{f.rel}:{line}: imports Claude Code's own modules: ask its port, ade/adapters/source_port.py"
                for line in sorted(lines)]                                   # one for each statement
    return out                                                               # empty when the port is the only way

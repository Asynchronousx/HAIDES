"""The rule of the guard on where git is asked: `ade/usecases/_asked.py` answers whether it may be, and nobody goes past it.

Git obeys the settings of the folder it runs in. So the app has one module that has it run (`ASKED`), after a look at the
folder; the reader is made once, by the launcher, and whoever is handed it on the way only hands it on. A new caller that
would run git by itself fails here, whatever it calls it by: it cannot import the reader, nor be given it, nor keep it.
Proved to bite in `tests/guard/test_matchers.py`.
"""
import ast                                                                   # a name that is read, or given a value
from pathlib import Path                                                     # the root

from tests.guard.pywalk import PyFile, py_files                              # the walkers
from tests.guard.rules_py import GIT_HOME                                    # the one module that starts git

READER = "ade.adapters.git_reader.GitReader"                                 # what runs git
ASKED = "ade/usecases/_asked.py"                                             # the one module that has it run
MAKER = "ade/launcher.py"                                                    # makes the one reader
LOCATOR = "ade/usecases/_checkout.py"                                        # says whose folder a checkout is
HANDED = frozenset({MAKER, LOCATOR, "ade/usecases/changes.py", "ade/usecases/worktree.py"})  # name it, to hand it on
TAKERS = frozenset({"Adapters", "Changes", "Worktrees", "Locator", "Asked"})  # what it may be handed to, by name
NAMES = frozenset({"git", "_git"})                                           # what it is called wherever it is held
OWN = "._asked.own"                                                          # git with no look before: the session's own
OWN_SITES = (f"{LOCATOR}::Locator.ask", f"{LOCATOR}::Locator._located")      # folder, which its CLI asked about


def _held(f: PyFile) -> "list[str]":
    """Each use of the reader in one module that is not a handing on: a method called on it, a name or a field it is kept
    under, a call that is given it and is not one of `TAKERS`."""
    handed = {id(arg) for use in f.calls() if use.attr in TAKERS             # the calls that may be given it
              for arg in (*use.node.args, *(k.value for k in use.node.keywords))}  # and what each is given
    out = []                                                                 # violations
    for use in f.names():                                                    # each name and each chain of names
        if use.attr not in NAMES or id(use.node) in handed:                  # another one, or handed on as it may be
            continue                                                         # the next one
        kept = isinstance(use.node.ctx, ast.Store)                           # given a value here
        if not (kept and f.rel == MAKER):                                    # the launcher makes it, and names it
            out.append(f"{f.rel}:{use.line}: {'keeps' if kept else 'uses'} the git reader as {use.name}: only {ASKED} "
                       f"has git run, and it is handed on to {', '.join(sorted(TAKERS))} alone")
    return out                                                               # empty when it only passes through


def git_asked(root: Path) -> "list[str]":
    """Git is run by `usecases/_asked` alone, which looks at a folder first; with no look (`own`) in the two places that
    ask a session's own folder; and a `Checkout`, which says whose folder it is, is made by the locator alone."""
    out = []                                                                 # violations
    for f in py_files(root, "ade"):                                          # every module of the app
        if f.rel in (GIT_HOME, ASKED):                                       # the reader's own, and the one that asks
            continue                                                         # judged by their own tests
        out += [f"{f.rel}:{line}: imports the git reader: only {sorted(HANDED)} are handed it"  # a new holder
                for module, line in f.imports() if module == READER and f.rel not in HANDED]
        out += _held(f)                                                      # what each does with it
        out += [f"{f.rel}:{use.line}: asks git with no look at the folder in {use.scope}: only {list(OWN_SITES)} may"
                for use in f.calls() if use.name.endswith(OWN) and f"{f.rel}::{use.scope}" not in OWN_SITES]
        out += [f"{f.rel}:{use.line}: makes a Checkout: only {LOCATOR} says whose folder one is"  # with no `home`, the
                for use in f.calls() if use.attr == "Checkout" and f.rel != LOCATOR]  # session's own: asked with no look
    return out                                                               # empty when each folder is looked at first

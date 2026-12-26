"""Rules of the guard on the Python tree: budgets, the layers, the pty, the pinned call sites, named executables.

Each rule takes the repository's root and returns its violations as text, one per line; an empty list is a pass.
Each rule is proved to bite in `tests/guard/test_matchers.py`.
"""
import ast                                                                   # the allow-list's literal
from pathlib import Path                                                     # the root

from tests.guard.exceptions import PENDING_SITES, excepted                   # what is listed, with its reason
from tests.guard.pywalk import PyFile, py_files                              # the walkers

MODULE_LINES, FUNCTION_LINES = 500, 50                                       # the budgets, as `wc -l` counts
SIZE_ROOTS = ("ade", "extras", "tests/e2e", "tests/fakes", "tests/guard")    # the app, its extras, the tests' support
LAYER = {"model": 0, "adapters": 1, "usecases": 2, "api": 3, "cli": 3}       # imports point to a lower number
TOP = {"ade/launcher.py": "launcher", "ade/__main__.py": "__main__",         # above every layer; the shell's
       "ade/shell_mode.py": "shell_mode", "ade/serving.py": "serving"}       # mode's assembly; a backend's life
PACKAGE, PACKAGE_HOME = "ade_layer", "ade/launcher.py"                       # the optional package; its one home in ade/
PACKAGE_LINE = f'LAYER_PACKAGE = "{PACKAGE}"'                                # the constant, the one line that names it
TEXT_SUFFIXES = frozenset({".py", ".js", ".mjs", ".css", ".html", ".json"})  # the app's source files
MODEL_DENIED = frozenset({"os", "sys", "io", "shutil", "tempfile", "glob", "socket", "asyncio", "threading", "signal",
                          "logging", "subprocess", "select", "selectors", "fcntl", "termios"})  # I/O: never in a rule
PURE_PATHS = frozenset({"pathlib.PurePosixPath", "pathlib.PurePath"})        # path arithmetic touches no disk
PTY_HOMES = {"ade/adapters/pty_bridge.py": frozenset({"os.write"}),          # the one module that writes to a pty
             "ade/adapters/windows/pseudoconsole.py": frozenset({"os.write"}),  # and the third host's
             "ade/adapters/posix/tty.py": frozenset({"pty", "os.openpty", "os.forkpty"})}  # the one that makes it
PTY_NAMES = frozenset({"pty", "os.write", "os.openpty", "os.forkpty"})       # each belongs to its home, only
SITES = {                                                                    # method → where it may be called
    "feed_pty": ("ade/usecases/terminal.py::Terminal.send_input",
                 "ade/usecases/shell.py::Shells.type_in", "ade/usecases/shell_tab.py::TabShells.type_in",  # the shells
                 "ade/usecases/held_view.py::HeldView.feed_pty",             # the pane's bytes for a held view, and
                 "ade/usecases/held_view.py::HeldView._answer",              # what the backend answers for its terminal
                 "ade/usecases/held_view.py::HeldView.type_line",            # an order, or a line for the lead,
                 "ade/usecases/held_view.py::HeldView.press"),               # and what ends a turn there
    "type_line": ("ade/usecases/typing_rule.py",),                           # a line of HAIDES's own, by its one rule
    "press": ("ade/usecases/held_stop.py",),                                 # at a person's or a caller's stop only
    "send_input": ("ade/api/term_socket.py",),                               # the terminal socket's binary frames
    "type_in": ("ade/api/shell_socket.py",),                                 # the shell socket's binary frames: a page's only
}
LITERAL_HOMES = {"claude": ("ade/adapters/claude/cli.py",), "git": ("ade/adapters/git_reader.py",),  # executable →
                 "fc-list": ("ade/adapters/font_lister.py",),
                 "fc-match": ("ade/adapters/font_lister.py",), "dconf": ("ade/adapters/terminal_profiles.py",),
                 "systemd-run": ("ade/adapters/outlive.py",)}                # its homes
GIT_HOME = "ade/adapters/git_reader.py"                                      # the one module that runs git
GIT_READ_ONLY = frozenset({"status", "diff", "rev-parse", "merge-base", "worktree list", "show"})  # git's reads only


def py_sizes(root: Path) -> "list[str]":
    """A module over 500 lines or a function over 50, comments and docstrings included."""
    out = []                                                                 # violations
    for f in py_files(root, *SIZE_ROOTS):                                    # the app and the tests' support code
        if f.lines > MODULE_LINES:                                           # the module's budget
            out.append(f"{f.rel}: {f.lines} lines, over {MODULE_LINES}")     # named with its size
        out += [f"{f.rel}::{name}: {last - first + 1} lines, over {FUNCTION_LINES}"  # the function's budget
                for name, first, last in f.functions() if last - first + 1 > FUNCTION_LINES]
    return out                                                               # empty when all fit


def _layer_of(rel: str) -> "tuple[int, str] | None":
    """(rank, package) of a file of the app: model 0 … api and cli 3, the launcher and `__main__` 4."""
    if rel in TOP:                                                           # the composition root, the entry point
        return 4, TOP[rel]                                                   # above everything
    parts = rel.split("/")                                                   # ade, <package>, …
    return (LAYER[parts[1]], parts[1]) if len(parts) > 2 and parts[1] in LAYER else None  # a layer, or no rule


def _target_of(module: str) -> "tuple[int, str] | None":
    """(rank, package) of an imported module of the app, or None for anything else."""
    parts = module.split(".")                                                # ade, <package>, …
    if parts[0] != "ade" or len(parts) < 2:                                  # the standard library, a dependency
        return None                                                          # no layer
    if parts[1] in TOP.values():                                             # the top
        return 4, parts[1]                                                   # nothing below may import it
    return (LAYER[parts[1]], parts[1]) if parts[1] in LAYER else None        # its layer


def _model_io(f: PyFile) -> "list[str]":
    """No I/O in a pure rule: no module of the outside world, no `open`, no `print`."""
    out = []                                                                 # violations
    for module, line in f.imports():                                         # what it imports
        denied = module.split(".")[0] in MODEL_DENIED or (module.startswith("pathlib") and module != "pathlib"
                                                          and module not in PURE_PATHS)  # pathlib: pure paths only
        if denied:                                                           # an I/O module in a pure rule
            out.append(f"{f.rel}:{line}: a model imports {module}: no I/O in model")
    out += [f"{f.rel}:{use.line}: a model calls {use.name}(): no I/O in model"  # the two built-in doors
            for use in f.calls() if use.name in ("open", "print", "input")]
    return out                                                               # empty for a pure module


def layers(root: Path) -> "list[str]":
    """Imports point one way (model ← adapters ← usecases ← api, cli); `model` does no I/O."""
    out = []                                                                 # violations
    for f in py_files(root, "ade"):                                          # every module of the app
        own = _layer_of(f.rel)                                               # its own layer
        for module, line in f.imports():                                     # each import
            target = _target_of(module)                                      # the imported module's layer
            if own and target and (target[0] > own[0] or (target[0] == own[0] == 3 and target[1] != own[1])):
                out.append(f"{f.rel}:{line}: {own[1]} imports {module}: imports point one way")  # upward or sideways
        if own and own[1] == "model":                                        # a pure rule
            out += _model_io(f)                                              # checked for I/O
    return out                                                               # empty when the direction holds


def layer_package(root: Path) -> "list[str]":
    """No module of `ade/` imports the optional package statically, and its name appears under `ade/` in the launcher
    alone, on one line, the constant `LAYER_PACKAGE` (the seam takes the name as a parameter)."""
    out = [f"{f.rel}:{line}: imports {module}: the optional package is never imported statically"
           for f in py_files(root, "ade") for module, line in f.imports() if module.split(".")[0] == PACKAGE]
    files = sorted(p for p in (root / "ade").rglob("*") if p.suffix in TEXT_SUFFIXES) if (root / "ade").is_dir() else []
    for path in files:                                                       # every source file of the app
        rel, lines = path.relative_to(root).as_posix(), path.read_text(encoding="utf-8").splitlines()  # its lines
        named = [(n, line) for n, line in enumerate(lines, 1) if PACKAGE in line]  # where the name stands
        if rel == PACKAGE_HOME and [line.split("#")[0].strip() for _, line in named] == [PACKAGE_LINE]:  # the constant
            continue                                                         # its one home
        out += [f"{rel}:{n}: names the optional package {PACKAGE!r}: only {PACKAGE_HOME}'s {PACKAGE_LINE} may"
                for n, _ in named]                                           # anywhere else, or twice
    return out                                                               # empty when the core does not know it


def hidden_functions(root: Path) -> "list[str]":
    """A name that a function gives a value to and calls as well, while its module has a function of that name: the call
    reaches the value. What runs on another system alone would say so there first."""
    out = []                                                                 # violations
    for f in py_files(root, "ade", "extras", "tests", "tools", "packaging"):  # the checks of the other systems too
        functions = (ast.FunctionDef, ast.AsyncFunctionDef)                  # both kinds
        own = {node.name for node in f.tree.body if isinstance(node, functions)}  # the module's own
        for node in (node for node in ast.walk(f.tree) if isinstance(node, functions)):  # each function, nested too
            inside = list(ast.walk(node))                                    # all of it
            given = {n.id for n in inside if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}  # a value
            called = {n.func.id for n in inside if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}  # a call
            out += [f"{f.rel}::{node.name}: {name} hides the module's own function, and is called"  # both at once
                    for name in sorted(own & given & called)]                # named
    return out                                                               # empty when each call reaches a function


def _with_another(node: ast.AST) -> bool:
    """Whether a function shares its name on purpose: a property's setter, or one form of an overloaded function."""
    names = {n.attr if isinstance(n, ast.Attribute) else getattr(n, "id", "") for n in node.decorator_list}  # above it
    return bool(names & {"setter", "deleter", "overload"})                   # one thing with the first


def defined_twice(root: Path) -> "list[str]":
    """Two functions or classes of one name in one class or one module: the second takes the first's place, whoever
    calls the first reaches the second, and of two tests of one name one never runs."""
    out, kinds = [], (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)   # violations; what has a name of its own
    for f in py_files(root, "ade", "extras", "tests", "tools", "packaging"):  # the checks too
        for owner in (f.tree, *(node for node in ast.walk(f.tree) if isinstance(node, ast.ClassDef))):  # each scope
            seen, scope = {}, f"{owner.name}." if isinstance(owner, ast.ClassDef) else ""  # name → its line
            for node in (node for node in owner.body if isinstance(node, kinds) and not _with_another(node)):
                if node.name in seen:                                        # a second one
                    out.append(f"{f.rel}:{node.lineno}: {scope}{node.name} takes the place of the one in line "
                               f"{seen[node.name]}")                         # both named
                seen[node.name] = node.lineno                                # the last one counts
    return out                                                               # empty when every name is one thing


def _given(tree: ast.Module) -> "set[str]":
    """The names that a module's own level gives to whoever imports from it: defined, set or imported there, also under
    an `if` or a `try`; `*` stands for those that it takes from a module whole."""
    names, todo = set(), list(tree.body)                                     # what is found; what is looked at
    while todo:                                                              # until nothing is left
        node = todo.pop()                                                    # one of them
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)                                             # its own names are not the module's
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names |= {(alias.asname or alias.name).split(".")[0] for alias in node.names}  # handed on
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
            names.add(node.id)                                               # set there
        else:
            todo += ast.iter_child_nodes(node)                               # what stands inside
    return names


def names_not_there(root: Path) -> "list[str]":
    """A name imported from a module of ours that has none of that name: the file cannot be loaded, and where only a slow
    run loads it, as with a browser test, nobody hears of it. The parts of old releases under `tests/fixtures` are left
    out."""
    out, files = [], [f for f in py_files(root, "ade", "extras", "tests", "tools", "packaging")  # violations; ours
                      if not f.rel.startswith("tests/fixtures/")]
    dotted = {f: f.rel.removeprefix("extras/").removesuffix(".py").removesuffix("/__init__").replace("/", ".") for f in files}
    given = {dotted[f]: _given(f.tree) for f in files}                       # a module → the names it gives
    within = {name.rsplit(".", n)[0] for name in given for n in range(name.count(".") + 1)}  # the packages and modules
    for f in files:
        for node in (n for n in ast.walk(f.tree) if isinstance(n, ast.ImportFrom)):
            module = f._absolute(node)                                       # dots resolved
            if module not in given or "*" in given[module]:                  # another's, or one that hands on a whole module
                continue
            out += [f"{f.rel}:{node.lineno}: {module} has no {alias.name}" for alias in node.names
                    if alias.name != "*" and alias.name not in given[module] and f"{module}.{alias.name}" not in within]
    return out                                                               # empty when every file can be loaded


def pty_only_in_bridge(root: Path) -> "list[str]":
    """`os.write` appears only in `adapters/pty_bridge` and the third host's `windows/pseudoconsole`, the module `pty`
    and a new pty only in `adapters/posix/tty`: none does another's part."""
    out = []                                                                 # violations
    for f in py_files(root, "ade"):                                          # every module of the app
        denied = PTY_NAMES - PTY_HOMES.get(f.rel, frozenset())               # what belongs elsewhere
        home = {name: " and ".join(rel for rel, names in PTY_HOMES.items() if name in names)  # named in the message
                for name in PTY_NAMES}                                       # each with every home it has
        out += [f"{f.rel}:{line}: imports pty: only {home['pty']} may"       # the module `pty`
                for module, line in f.imports() if module.split(".")[0] == "pty" and "pty" in denied]
        out += [f"{f.rel}:{use.line}: calls {use.name}: only {home[use.name]} may"  # a write, or a new pty
                for use in f.calls() if use.name in denied]
    return out                                                               # empty when each stays in its module


def call_sites(root: Path, pending: "dict[str, str] | None" = None) -> "list[str]":
    """`feed_pty` is called in `send_input`, the two shells' `type_in` (the drawer's, the Shell tab's) and a held
    view's three (what the pane hands on, what the backend answers, what ends a turn) only, `send_input` in
    `api/term_socket` only, `type_in` in `api/shell_socket` only (no
    command and no outside caller ever types into a shell) and `press` in `usecases/held_stop` only, each exactly once;
    a site not built yet is listed as pending."""
    pending = PENDING_SITES if pending is None else pending                  # the real list unless a test gives one
    found = {name: [] for name in SITES}                                     # method → the sites that call it
    for f in py_files(root, "ade"):                                          # every module of the app
        for use in f.calls():                                                # each call
            if use.attr in SITES:                                            # one of the pinned methods
                found[use.attr].append(f"{f.rel}::{use.scope}" if use.attr == "feed_pty" else f.rel)  # where
    out = []                                                                 # violations
    for name, allowed in SITES.items():                                      # each pinned method
        out += [f"{name} is called at {site}: only {list(allowed)} may" for site in found[name] if site not in allowed]
        for site in allowed:                                                 # each place it must be called from
            count, key = found[name].count(site), f"{name}@{site}"           # how often; its key in the pending list
            if count > 1:                                                    # exactly one call per site
                out.append(f"{key}: called {count} times, exactly one call site is allowed")
            if count == 0 and key not in pending:                            # missing, and nobody says it is to come
                out.append(f"{key}: the pinned call site is missing and not listed as pending")
            if count and key in pending:                                     # built: the exception must go
                out.append(f"{key}: built, but still listed as pending in tests/guard/exceptions.py")
    return out                                                               # empty when the sites are as pinned


def named_executables(root: Path) -> "list[str]":
    """A string literal equal to `claude`, `git`, `fc-list`, `fc-match` or `dconf` appears only in the adapter that runs it."""
    out = []                                                                 # violations
    for f in py_files(root, "ade", "tools"):                                 # the app, and the tools kept beside it
        for text, line in f.strings():                                       # each literal that is not a docstring
            homes = LITERAL_HOMES.get(text, ())                              # the adapters of that executable
            if homes and f.rel not in homes and not excepted(f"literal:{text}", f.rel):
                out.append(f"{f.rel}:{line}: the literal {text!r} belongs to {', '.join(homes)} only")
    return out                                                               # empty when each name has one home


def git_allow_list(root: Path) -> "list[str]":
    """`adapters/git_reader.ALLOWED` holds read-only subcommands of the guard's own list, and nothing else."""
    path = root / GIT_HOME                                                   # the adapter
    if not path.is_file():                                                   # a tree without it
        return []                                                            # nothing to check
    value = PyFile(root, path).assigned("ALLOWED")                           # the literal assigned to ALLOWED
    if value is None:                                                        # the list must be there
        return [f"{GIT_HOME}: ALLOWED is not assigned at module level"]      # the violation
    names = [n.value for n in ast.walk(value) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    return [f"{GIT_HOME}: git subcommand {name!r} is not in the guard's read-only list {sorted(GIT_READ_ONLY)}"
            for name in names if name not in GIT_READ_ONLY]                  # an addition enters both lists at once

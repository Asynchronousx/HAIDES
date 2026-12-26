"""Every call of a path rule says whose paths it reads. A rule of `ade/model` or `ade/usecases` that depends on the system
takes it as `host`, and so does what builds the sources; left out, it is today's system, so that whatever was written
before the others reads as it did. A caller that forgets it would read every path as today's system writes it, in
silence: this finds such a caller, in the syntax tree (nothing of the app is imported or run)."""
import ast                                                                   # the syntax tree
from pathlib import Path                                                     # the repository

from tests.guard.pywalk import PyFile, py_files                              # the guard's own walkers

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
RULES = ("ade/model", "ade/usecases", "ade/adapters/sources.py", "ade/adapters/claude")  # where the rules are
CALLERS = ("ade",)                                                           # who may call them
DEFS = (ast.FunctionDef, ast.AsyncFunctionDef)                               # a function, either kind
SAID = {"host", "_host", "LINUX", "MACOS", "WINDOWS"}                        # what a call names the system by
KNOWN = {                                                                    # a place that gives no host, and why
    "ade/adapters/autostart.py: shown_path": "the start file of the first system: the others have no such file",
}


def _names(node: ast.AST) -> "list[str]":
    """The parameters of a function, in order."""
    return [a.arg for a in (*node.args.posonlyargs, *node.args.args, *node.args.kwonlyargs)]  # as a call gives them


def _is_data(node: ast.ClassDef) -> bool:
    """True for a data class: it is called with its fields."""
    return any("dataclass" in ast.unparse(d) for d in node.decorator_list)   # by its decorator


def takers(files: "list[PyFile]") -> "dict[str, int]":
    """Each function, class and method of `files` that takes `host` → its place among a call's arguments; a method as
    `.name`, its `self` left out, a constructor by its class's name. `use_host` is how the system is told, not a rule."""
    found = {}                                                               # whole name → place
    for file in files:                                                       # each module
        for node in file.tree.body:                                          # its top level
            if isinstance(node, DEFS) and "host" in _names(node):            # a rule
                found[f"{file.module}.{node.name}"] = _names(node).index("host")
            if not isinstance(node, ast.ClassDef):                           # nothing more in it
                continue                                                     # the next one
            fields = [n.target.id for n in node.body if isinstance(n, ast.AnnAssign)]  # in order
            if _is_data(node) and "host" in fields:                          # built by its fields
                found[f"{file.module}.{node.name}"] = fields.index("host")
            for method in (m for m in node.body if isinstance(m, DEFS) and m.name != "use_host"):  # each method
                if "host" in _names(method):                                 # it takes one
                    built = method.name == "__init__"                        # called by the class's name, never by its own
                    found[f"{file.module}.{node.name}" if built else f".{method.name}"] = _names(method).index("host") - 1
    return found                                                             # every one


def _home(name: str, modules: "dict[str, PyFile]") -> str:
    """The whole name where it is defined: a module that only passes a name on is followed to the one that has it."""
    for _step in range(4):                                                   # one module to the next, bounded
        module, _, last = name.rpartition(".")                               # where it is said to be
        name = modules[module].aliases().get(last, name) if module in modules else name  # imported there too, or there
    return name                                                              # defined there, or not the app's


def _called(file: PyFile, node: ast.AST, modules: "dict[str, PyFile]", known: "dict[str, int]") -> "str | None":
    """Which of `known` the expression `node` of `file` names, or None."""
    name = _home(file.dotted(node), modules)                                 # aliases resolved, to where it is defined
    method = "." + name.rpartition(".")[2] if "." in name and name.partition(".")[0] != "ade" else ""  # of an object
    return next((n for n in (name, f"{file.module}.{name}", method) if n in known), None)  # or its own module's


def _says(args: "list[ast.expr]", keywords: "list[ast.keyword]", at: int) -> bool:
    """Whether a call names the system: by the word `host`, or in the parameter's own place."""
    by_word = [k.value for k in keywords if k.arg == "host"]                 # `host=…`
    spread = any(isinstance(a, ast.Starred) for a in args)                   # `*values`: places cannot be counted
    given = by_word or (args[-1:] if spread else args[at:at + 1])            # what it is given
    return bool(given) and ast.unparse(given[0]).rpartition(".")[2].removesuffix("()") in SAID  # a system, not a path


def silent(files: "list[PyFile]", known: "dict[str, int]") -> "list[str]":
    """Every place in `files` that uses one of `known` and does not say the system, as `file: rule`: a call, a function
    handed to a worker thread with its arguments, or a rule handed on by name."""
    modules, out = {file.module: file for file in files}, []                 # by dotted name; what was found
    for file in files:                                                       # each module
        seen = set()                                                         # the names a call accounts for
        for use in file.calls():                                             # each call
            node, args = use.node.func, use.node.args                        # what is called, with what
            if use.attr == "to_thread" and args:                             # `asyncio.to_thread(rule, …)`
                node, args = args[0], args[1:]                               # the rule and its own arguments
            rule = _called(file, node, modules, known)                       # one of them?
            seen.add(id(node))                                               # accounted for
            if rule is not None and not _says(args, use.node.keywords, known[rule]):  # and no system said
                out.append(f"{file.rel}: {rule.rpartition('.')[2]}")         # found
        for use in file.names():                                             # a name that is read, and no callee
            read = isinstance(use.node.ctx, ast.Load) and id(use.node) not in seen  # not a field's, not a variable's
            rule = _called(file, use.node, modules, known) if read else None  # one of them?
            if rule is not None and rule[0] != "." and rule.rpartition(".")[2][0].islower():  # a function, handed on
                out.append(f"{file.rel}: {rule.rpartition('.')[2]}")         # its call is somewhere else
    return sorted(set(out))                                                  # each place once


def test_every_rule_that_depends_on_the_system_is_told_it():
    # Catches: a new caller (or a changed one) that leaves the host out: right on this machine, wrong on the others.
    known = takers(py_files(REPO, *RULES))                                   # the rules
    assert len(known) > 60 and "ade.model.path_form.inner" in known and ".claim" in known  # really found
    assert silent(py_files(REPO, *CALLERS), known) == sorted(KNOWN)          # and no known place that is gone


def test_a_caller_that_forgets_it_is_found(tmp_path):
    # Catches: this check blind to one way of calling: through a module, by a name passed on, in a thread, a method, a
    # data class, a class with a constructor, a system's place taken by another argument, or a rule handed on by name.
    # And one that takes every constructor for the one that is told the system.
    (tmp_path / "ade" / "model").mkdir(parents=True)                         # a small tree
    (tmp_path / "ade/model/rules.py").write_text(
        "from dataclasses import dataclass\nLINUX = 'linux'\n"
        "def turned(path, host=LINUX):\n    return path\n"
        "@dataclass\nclass Claim:\n    folder: str\n    host: str = LINUX\n"
        "class Keeper:\n    def kept(self, path, host=LINUX):\n        return turned(path, host)\n"
        "class Server:\n    def __init__(self, line, host=LINUX):\n        super().__init__()\n        self.line = line\n")
    (tmp_path / "ade/model/passing.py").write_text("from ade.model.rules import turned\n")  # only passes it on
    (tmp_path / "ade/caller.py").write_text(
        "import asyncio\nfrom ade.model import rules\nfrom ade.model.passing import turned as t\n"
        "from ade.model.rules import Claim, Server\n"
        "def good(self, x, host, keeper, some):\n"
        "    t(x, host); rules.turned(x, host=self._hub.host); Claim(x, host); Claim(*some, host); keeper.kept(x, host)\n"
        "    Server(x, host); Server(x, host=host)\n"
        "    return asyncio.to_thread(t, x, self._host())\n")                # each says it
    known = takers(py_files(tmp_path, "ade/model"))                          # the four
    assert known == {"ade.model.rules.turned": 1, "ade.model.rules.Claim": 1, ".kept": 1, "ade.model.rules.Server": 1}
    assert silent(py_files(tmp_path, "ade"), known) == []                    # nothing to say
    for forgot, rule in (("t(x)", "turned"), ("rules.turned(x)", "turned"), ("rules.turned(x, x)", "turned"),
                         ("Claim(x)", "Claim"), ("Claim(*some)", "Claim"), ("keeper.kept(x)", "kept"), ("Server(x)", "Server"),
                         ("asyncio.to_thread(t, x)", "turned"), ("map(t, some)", "turned")):  # each way to forget
        (tmp_path / "ade/caller.py").write_text(
            "import asyncio\nfrom ade.model import rules\nfrom ade.model.passing import turned as t\n"
            f"from ade.model.rules import Claim, Server\ndef bad(x, keeper, some):\n    return {forgot}\n")
        assert silent(py_files(tmp_path, "ade"), known) == [f"ade/caller.py: {rule}"], forgot  # found

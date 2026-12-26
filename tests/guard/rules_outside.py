"""Rules of the guard on outside calls: processes, the environment, clocks, file writes, dependencies,
network imports, the name of the system; the word that left with the optional layer, in every tracked file outside `docs/`; and the rule on
the tests themselves (no skip, no xfail).

Each rule takes the repository's root and returns its violations as text; an empty list is a pass.
"""
import ast                                                                   # an `open` call's mode
from pathlib import Path                                                     # the root

from tests.guard.exceptions import excepted                                  # what is listed, with its reason
from tests.guard.listing import tracked                                      # the files of git's index, never a walk
from tests.guard.pywalk import PyFile, Use, py_files                         # the walkers

ENV_HOME, CLOCK_HOME = "ade/adapters/env.py", "ade/adapters/clock.py"        # the two single readers
FROZEN_HOME = "ade/adapters/self_exec.py"                                    # whether the app is packaged
FROZEN_NAMES = frozenset({"sys.frozen", "sys._MEIPASS"})                     # what a packaged interpreter sets
FROZEN_ASKS = frozenset({"getattr", "hasattr"})                              # `getattr(sys, "frozen", False)`
HOST_HOME, HOSTED_HOME = "ade/adapters/host.py", "ade/adapters/hosted.py"    # names the system; the one asking it
HOST_SEAM, SYSTEM_MODULE = "ade.adapters.host", "platform"                   # its module; the system's own
HOST_NAMES = frozenset({"sys.platform", "os.uname", "os.name", "sysconfig.get_platform"})  # the other ways to ask
WRITERS = ("ade/adapters/settings_store.py", "ade/adapters/control_file.py", "ade/adapters/log.py",
           "ade/adapters/seen_store.py",                                     # who writes files; `seen.json`
           "ade/adapters/client_launcher.py",                                # the client's launcher, packaged
           "ade/adapters/record_store.py", "ade/adapters/autostart.py",      # `record.json`; the autostart entry
           "ade/adapters/diff_seen_store.py",                                # `diff_seen.json`
           "ade/adapters/ready_store.py",                                    # `ready.json`
           "ade/adapters/windows/claim.py",                                  # another host's claim: its lock file
           "ade/adapters/_moved.py",                                         # a written file over the old one
           "ade/adapters/sources_store.py",                                  # `sources.json`
           "ade/adapters/starts_store.py",                                   # `starts.json`
           "ade/adapters/held_store.py",                                     # `held-<source>.json`
           "ade/adapters/first_offer_file.py",                               # `first_offer.json`
           "ade/adapters/carry_file.py",                                     # `carry.json`
           "ade/adapters/groups_file.py",                                    # `groups.json`
           "ade/adapters/lead_file.py",                                      # `lead.json`
           "ade/adapters/claude/second_name.py",                             # a conversation's name in another account
           "ade/adapters/scratch.py")                                        # an empty folder for a CLI that is tried
PROCESS_PREFIXES = ("os.exec", "os.spawn", "os.posix_spawn", "asyncio.create_subprocess")  # families of calls
PROCESS_CALLS = frozenset({"os.system", "os.popen", "os.fork", "os.forkpty"})  # single calls
PROCESS_ATTRS = frozenset({"subprocess_exec", "subprocess_shell"})           # the event loop's own two
ENV_NAMES = frozenset({"os.environ", "os.environb", "os.getenv", "os.getenvb", "os.putenv", "os.unsetenv"})
CLOCK_NAMES = frozenset({"datetime.datetime.now", "datetime.datetime.utcnow", "datetime.datetime.today",
                         "datetime.date.today"})                             # the instants `datetime` reads
WRITE_NAMES = frozenset({"os.mkdir", "os.makedirs", "os.replace", "os.rename", "os.remove", "os.unlink", "os.rmdir",
                         "os.chmod", "os.open"})                             # calls that change the disk
WRITE_ATTRS = frozenset({"write_text", "write_bytes", "mkdir", "touch", "unlink", "rmdir", "symlink_to", "hardlink_to"})
WRITE_MODULES = frozenset({"shutil", "tempfile"})                            # modules whose job is to change the disk
OPENERS = {"open": 1, "io.open": 1, "codecs.open": 1}                        # callee → position of its mode
DEPENDENCY_HOMES = {"aiohttp": ("ade/api/", "ade/launcher.py", "ade/serving.py"),
                    "watchfiles": ("ade/adapters/fs_watch.py", "ade/adapters/_watch_helper.py"),  # its helper
                    "winpty": (),                                            # `pywinpty`: its files, never its code
                    "pygments": ("ade/adapters/highlighter.py",)}            # dependency → where it may be imported
NETWORK = ("socket", "socketserver", "ssl", "http", "urllib.request", "urllib.error", "urllib3", "requests", "httpx",
           "ftplib", "smtplib", "poplib", "imaplib", "telnetlib", "xmlrpc", "websockets", "websocket", "paramiko")
RETIRED_WORD = "compan" "ion"                                                # left with the layer; in two pieces, so
                                                                             # that this file never holds it
WORD_EXEMPT = {"ade/model/settings.py": "RETIRED = ",                        # path → the one line that may hold it:
               "tests/layer/test_retired_key.py": "RETIRED_KEY = ",          # the retired key, its one check,
               "tests/contracts.lock": ""}                                   # and the lock, any of its lines
SKIPS = frozenset({"skip", "skipif", "xfail", "importorskip", "skipTest", "SkipTest", "expectedFailure"})
TEST_ROOTS = ("pytest.", "_pytest.", "unittest.", "self.")                   # where such a name comes from


def _under(rel: str, homes: "tuple[str, ...]") -> bool:
    """True when `rel` is one of `homes` or lies in one that names a folder."""
    return any(rel == home or (home.endswith("/") and rel.startswith(home)) for home in homes)  # a file or a folder


def _mode_writes(use: Use, position: int) -> bool:
    """True unless the call's mode is a literal that only reads (`r`, `rb`, or no mode at all)."""
    call = use.node                                                          # the call expression
    mode = next((k.value for k in call.keywords if k.arg == "mode"), None)   # mode=…
    if mode is None and len(call.args) > position:                           # or the positional mode
        mode = call.args[position]                                           # taken from its place
    if mode is None:                                                         # no mode: reading
        return False                                                         # not a write
    return not (isinstance(mode, ast.Constant) and isinstance(mode.value, str) and not set(mode.value) & set("wax+"))


PATH_OPEN_KEYWORDS = frozenset({"mode", "buffering", "encoding", "errors", "newline"})  # `Path.open`'s own


def _foreign_keywords(use: Use) -> bool:
    """A method `open(…)` given a keyword `Path.open` does not take (`pty.open(argv=…)`): the matcher cannot tell
    it from a write, so it is a violation unless its site is pinned (the keyword form would dodge the rule)."""
    return any(k.arg not in PATH_OPEN_KEYWORDS for k in use.node.keywords)   # `**kwargs` (arg None) too


def _own_function(f: PyFile, use: Use) -> bool:
    """True for a call of a bare name bound by `from ade.… import <name>` where that module defines `<name>` as a
    function at its top level: the app's own function, judged in its own module (the press
    `ade.model.driving.touch`). A name reached through an attribute (`WEB_DIR.write_text`,
    `settings_store.os.unlink`, `module.touch`) is never one."""
    func = use.node.func if isinstance(use.node, ast.Call) else None         # the callee as written
    if not isinstance(func, ast.Name) or not use.name.startswith("ade."):    # an attribute, or not the app's
        return False                                                         # judged here
    module, _, name = use.name.rpartition(".")                               # `ade.model.driving`, `touch`
    source = f.path.parents[len(f.rel.split("/")) - 1] / (module.replace(".", "/") + ".py")  # its file
    if not source.is_file():                                                 # a package, or nothing
        return False                                                         # judged here
    body = ast.parse(source.read_text(encoding="utf-8")).body                # its top level
    return any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name for n in body)


def _file_writes(f: PyFile) -> "list[str]":
    """Opening a file for writing, creating, renaming or removing one. A site listed under `file-write` in the
    exceptions (`<path>#<scope>:<callee>`) is a call the matcher cannot tell from a write, with its reason."""
    out = [f"{f.rel}:{line}: imports {module}" for module, line in f.imports() if module.split(".")[0] in WRITE_MODULES]
    for use in f.calls():                                                    # each call
        if excepted("file-write", f.rel, f"{use.scope}:{use.name}"):         # a pinned site, with its reason
            continue                                                         # the next call
        method_open = use.attr == "open" and "." in use.name and use.name not in OPENERS and use.name != "os.open"
        named = use.name in WRITE_NAMES or any(use.name.endswith("." + w) for w in WRITE_NAMES)  # `x.os.unlink` too
        if named or (use.attr in WRITE_ATTRS and "." in use.name and not _own_function(f, use)):  # changes the disk
            out.append(f"{f.rel}:{use.line}: calls {use.name}")              # named
        elif use.name in OPENERS and _mode_writes(use, OPENERS[use.name]):   # open(path, "w")
            out.append(f"{f.rel}:{use.line}: opens a file for writing")      # named
        elif method_open and (_mode_writes(use, 0) or _foreign_keywords(use)):  # path.open("w"), or not path.open
            out.append(f"{f.rel}:{use.line}: opens a file for writing")      # named
    return out                                                               # what this file writes


def _processes(f: PyFile) -> "list[str]":
    """Starting a process, by any of the standard library's ways."""
    out = [f"{f.rel}:{line}: imports subprocess" for module, line in f.imports() if module.split(".")[0] == "subprocess"]
    out += [f"{f.rel}:{use.line}: calls {use.name}" for use in f.calls()     # the calls
            if use.name in PROCESS_CALLS or use.name.startswith(PROCESS_PREFIXES) or use.attr in PROCESS_ATTRS]
    return out                                                               # what this file starts


def _asked(f: PyFile, names: "frozenset[str]") -> "list[str]":
    """`getattr` and `hasattr` on a module with a literal that makes one of `names` (`getattr(sys, "frozen", False)`:
    the idiom holds no such name, so a rule on names alone never sees it)."""
    out = []                                                                 # what this file asks
    for use in f.calls():                                                    # `getattr(sys, "frozen", …)`
        args = use.node.args if use.name in FROZEN_ASKS else []              # its arguments, for the two asks
        if len(args) >= 2 and isinstance(args[1], ast.Constant) and f"{f.dotted(args[0])}.{args[1].value}" in names:
            out.append(f"{f.rel}:{use.line}: reads {use.name}({f.dotted(args[0])}, {args[1].value!r})")  # named
    return out                                                               # empty for most files


def _packaged_reads(f: PyFile) -> "list[str]":
    """Reading whether the app is packaged: `sys.frozen`, `sys._MEIPASS` (a name, or imported), or `getattr` and
    `hasattr` on `sys` with one of the two as a literal (the idiom; it holds no such name)."""
    out = [f"{f.rel}:{line}: imports {module}" for module, line in f.imports() if module in FROZEN_NAMES]
    out += [f"{f.rel}:{use.line}: reads {use.name}" for use in f.names() if use.name in FROZEN_NAMES]
    return out + _asked(f, FROZEN_NAMES)                                     # and the idiom


def outside_calls(root: Path) -> "list[str]":
    """Processes only under `adapters/`; the environment only in `adapters/env`; clocks only in `adapters/clock`;
    file writes only in `settings_store`, `control_file` and `log`; whether the app is packaged only in
    `adapters/self_exec`."""
    out = []                                                                 # violations
    for f in py_files(root, "ade"):                                          # every module of the app
        if not f.rel.startswith("ade/adapters/"):                            # outside the adapters
            out += [f"{v}: processes start only under ade/adapters/" for v in _processes(f)]
        if f.rel != ENV_HOME:                                                # not the environment's reader
            out += [f"{f.rel}:{use.line}: reads {use.name}: only {ENV_HOME} reads the environment"
                    for use in f.names() if use.name in ENV_NAMES]
        if f.rel != CLOCK_HOME:                                              # not the clock
            out += [f"{f.rel}:{line}: imports {module}: only {CLOCK_HOME} reads a clock"
                    for module, line in f.imports() if module.split(".")[0] == "time"]
            out += [f"{f.rel}:{use.line}: reads {use.name}: only {CLOCK_HOME} reads a clock"
                    for use in f.names() if use.name in CLOCK_NAMES]
        if f.rel not in WRITERS:                                             # not one of the writers
            out += [f"{v}: files are written only in {list(WRITERS)}" for v in _file_writes(f)]
        if f.rel != FROZEN_HOME:                                             # not the one that knows
            out += [f"{v}: only {FROZEN_HOME} knows whether the app is packaged" for v in _packaged_reads(f)]
    return out                                                               # empty when each call has its home


def host_names(root: Path) -> "list[str]":
    """Only `adapters/host` names the system the app runs on: elsewhere under `ade/`, no import of the module
    `platform` in any form, and no `sys.platform`, `os.uname`, `os.name` or `sysconfig.get_platform` (a name, imported,
    or asked by `getattr`/`hasattr` with a literal); and only `adapters/hosted` imports `adapters/host`, so that every
    other module is given its host's half instead of asking."""
    out = []                                                                 # violations
    for f in py_files(root, "ade"):                                          # every module of the app
        if f.rel != HOST_HOME:                                               # not the one that names it
            asks = [f"{f.rel}:{line}: imports {module}" for module, line in f.imports()  # the module, or a name
                    if module.split(".")[0] == SYSTEM_MODULE or module in HOST_NAMES]  # of one: `from sys import …`
            asks += [f"{f.rel}:{use.line}: reads {use.name}" for use in f.names() if use.name in HOST_NAMES]  # read
            out += [f"{v}: only {HOST_HOME} names the system" for v in asks + _asked(f, HOST_NAMES)]  # or asked
        if f.rel != HOSTED_HOME:                                             # not the one that chooses the halves
            out += [f"{f.rel}:{line}: imports {module}: only {HOSTED_HOME} asks {HOST_HOME}"
                    for module, line in f.imports() if module == HOST_SEAM or module.startswith(HOST_SEAM + ".")]
    return out                                                               # empty when the host is asked in one place


def dependencies(root: Path) -> "list[str]":
    """`aiohttp` only under `api/`, in the launcher and in `serving`, `watchfiles` only in `fs_watch`, `pygments` only in
    `highlighter`, `winpty` nowhere (`windows/pseudoconsole` says why); no other network import anywhere."""
    out = []                                                                 # violations
    for f in py_files(root, "ade"):                                          # every module of the app
        for module, line in f.imports():                                     # each import
            homes = DEPENDENCY_HOMES.get(module.split(".")[0])               # a dependency with a home
            if homes is not None and not _under(f.rel, homes):               # imported elsewhere
                out.append(f"{f.rel}:{line}: imports {module}: allowed only in {list(homes)}")
            network = next((n for n in NETWORK if module == n or module.startswith(n + ".")), None)  # a network module
            if network and not excepted("network-import", f.rel, network):   # and not listed with a reason
                out.append(f"{f.rel}:{line}: imports {module}: no network import outside aiohttp's homes")
    return out                                                               # empty when dependencies stay home


def retired_word(root: Path) -> "list[str]":
    """The word that left with the optional layer appears, in any case, in no file git tracks under `root` outside
    `docs/`, but on the one line `WORD_EXEMPT` names for a file (any line of the lock)."""
    out = []                                                                 # violations
    for rel in tracked(root):                                                # every tracked path
        file = root / rel                                                    # on disk
        if rel.startswith("docs/diary/") or not file.is_file():              # the build's diary; deleted, not staged
            continue                                                         # not read
        text, allowed = file.read_text(encoding="utf-8", errors="replace"), WORD_EXEMPT.get(rel)  # its text; its line
        if RETIRED_WORD not in text.lower():                                 # most files
            continue                                                         # clean
        out += [f"{rel}:{number}: the word {RETIRED_WORD!r} left the public tree with the optional layer"
                for number, line in enumerate(text.splitlines(), 1) if RETIRED_WORD in line.lower()
                and not (allowed is not None and line.lstrip().startswith(allowed))]  # its exempt line aside
    return out                                                               # empty when the word is gone


def no_skips(root: Path) -> "list[str]":
    """No `skip` and no `xfail` in the tests: a test runs, or it is not collected."""
    out = []                                                                 # violations
    for f in py_files(root, "tests"):                                        # every test file and helper
        out += [f"{f.rel}:{use.line}: {use.name}: a test is never skipped or expected to fail"
                for use in f.names() if use.attr in SKIPS and use.name.startswith(TEST_ROOTS)]
    return out                                                               # empty when every test runs

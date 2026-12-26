"""The fake composition: the real backend and the real page over fakes. What a person runs to see the
window, and what the browser tests open. It starts no session and runs no `claude`.

    .venv/bin/python -m tests.fakes.app [--look] [--scene <name>]… [--layer <dotted package>]

It prints `ADDRESS http://127.0.0.1:<port>/<one-time code>` first, then the launcher's own line, and serves until
Ctrl+C or SIGTERM. The address works once, within the code's 10 s, as the real app's (the clock is the
real one: the poll, the rest before an attach and the quiet period need time to pass). It lists the fixture's three
sessions; selecting one attaches a real pty that runs `cat -v` with its terminal in raw mode, so what is typed comes
back as the pty received it (an Enter shows `^M`, a line feed starts a new line); a person's start runs a line that
prints and ends. Its home is the fixtures' made-up `/home/user`, so their folders are shown `~/…`.

A scene (`tests/fakes/scenes/`) changes the fakes before the backend is built: `--scene <name>`, given any number of
times, runs `tests.fakes.scenes.<name>.prepare(adapters, root)` in the order given (a dotted name is a module imported
as named, from outside that folder: `--scene <package>.<module>`); `--look` is the scene `look`. `--layer <dotted
package>` gives that package to the launcher's seam as the optional layer; without it the seam is given none, so an
importable real layer is never picked up here. An unknown scene, a layer that cannot be imported or has no
`install`: exit code 2 before anything is served, said on standard error. Any other argument is ignored.
"""
from __future__ import annotations

import importlib                                                             # a scene, by its name
import re                                                                    # a scene's name
import sys                                                                   # the exit code, the refusal's words
import tempfile                                                              # the fake environment's folder
from pathlib import Path                                                     # folders
from typing import Callable                                                  # the address's listener; a scene

from ade import launcher                                                     # the real composition root
from ade.adapters.clock import Clock                                         # the real clock: timers must run
from ade.adapters.pty_bridge import Pty                                      # the real pty adapter
from ade.adapters.control_file import ControlFile                            # no fake: the real class
from ade.adapters import hosted                                              # no fake: this host's reader of the owner
from tests.fakes.browser import FakeBrowser                                  # opens nothing
from tests.fakes.claude_cli import FakeClaudeCli                             # replays the fixture's list
from tests.fakes.clock import FakeClock                                      # stands still
from tests.fakes.default_app import FakeDefaultApp                          # opens nothing, keeps the paths
from tests.fakes.env import FakeEnv                                          # a temporary folder
from tests.fakes.file_manager import FakeFileManager                         # shows nothing, keeps the paths
from tests.fakes.font_lister import FakeFontLister                           # two made-up families
from tests.fakes.fs_reader import FakeFsReader                               # an empty checkout in memory
from tests.fakes.fs_watch import FakeFsWatch                                 # no change ever happens
from tests.fakes.git_reader import FakeGitReader                             # «not a git repository»
from tests.fakes.highlighter import FakeHighlighter                          # plain lines
from tests.fakes.log import FakeLog                                          # in memory
from tests.fakes.pty_bridge import FakePty                                   # runs nothing
from tests.fakes.settings_store import FakeSettingsStore                     # in memory
from tests.fakes.terminal_profiles import FakeTerminalProfiles               # the fixture's dump
from tests.fakes.transcript_reader import FakeTranscriptReader               # no transcript

SCENES = "tests.fakes.scenes"                                                # the package a scene is imported from
SCENE_NAME = re.compile(r"[A-Za-z0-9_]+")                                    # a scene's name: letters, digits, `_`
DOTTED = re.compile(r"[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)+")      # a module named whole: `a.b`, `a.b.c`
FIXTURE_HOME = Path("/home/user")                                            # the fixtures' made-up home
Prepare = Callable[[launcher.Adapters, Path], None]                          # a scene's one function


def fake_adapters(root: Path, on_open: Callable[[str], None] | None = None,
                  home: Path | None = None, on_reveal: Callable[[str], None] | None = None,
                  on_opened: Callable[[str], None] | None = None) -> launcher.Adapters:
    """The adapters of a backend that touches nothing: a fake for every adapter, and for the control
    file the real class, which writes under `root` only; for the account check the real reader of the TCP
    tables, which only reads, so that every rig and the browser runs over it check it for real. `on_open` hears
    each window's address; `home` is the environment's home (with None, `root/home`); `on_reveal` hears each path
    the file manager would show; `on_opened` each file the default program would open."""
    env = FakeEnv(root, home=home)                                           # every folder under `root`
    return launcher.Adapters(
        clock=FakeClock(), env=env, log=FakeLog(), browser=FakeBrowser(on_open), cli=FakeClaudeCli(),
        file_manager=FakeFileManager(on_reveal),                             # shows nothing, keeps the paths
        new_pty=FakePty, store=FakeSettingsStore(), transcripts=FakeTranscriptReader(), git=FakeGitReader(),
        fs=FakeFsReader(str(root / "checkout")), watch=FakeFsWatch(), highlighter=FakeHighlighter(),
        fonts=FakeFontLister(), profiles=FakeTerminalProfiles(), control=ControlFile(env),
        parents=importlib.import_module("tests.fakes.parents").FakeParents(),
        clients=importlib.import_module("tests.fakes.attach_clients").FakeAttachClients(),
        seen=importlib.import_module("tests.fakes.seen_store").FakeSeenStore(),  # `seen.json` in memory
        diff_seen=importlib.import_module("tests.fakes.diff_seen_store").FakeDiffSeenStore(),  # `diff_seen.json` too
        ready=importlib.import_module("tests.fakes.ready_store").FakeReadyStore(),  # `ready.json` too
        first=importlib.import_module("tests.fakes.first_offer_file").FakeFirstOfferFile(),  # `first_offer.json` too
        lead=importlib.import_module("tests.fakes.lead_file").FakeLeadFile(),  # `lead.json`
        carry=importlib.import_module("tests.fakes.carry_file").FakeCarryFile(),  # `carry.json` too
        lines=importlib.import_module("tests.fakes.lines_file").FakeLinesFile(),  # `lines.json` too
        groups=importlib.import_module("tests.fakes.groups_file").FakeGroupsFile(),  # `groups.json` too
        record=importlib.import_module("tests.fakes.record_store").FakeRecordStore(),  # `record.json` in memory (302721)
        added=importlib.import_module("tests.fakes.sources_store").FakeSourcesStore(),  # `sources.json` in memory
        places=importlib.import_module("tests.fakes.sources_store").FakeSourcesStore(),  # `places.json`, the same
        starts=importlib.import_module("tests.fakes.starts_store").FakeStartsStore(),  # `starts.json` in memory
        accounts=importlib.import_module("tests.fakes.accounts").FakeAccounts(),  # one more account, nothing behind it
        dialog=importlib.import_module("tests.fakes.folder_dialog").FakeFolderDialog(),  # none here
        process_end=importlib.import_module("tests.fakes.process_end").FakeProcessEnd(),  # signals nothing
        claim=importlib.import_module("tests.fakes.own").all_but(),          # every row own but a scene's strangers
        peer=hosted.peer(),                                                  # the real account check, this host's
        default_app=FakeDefaultApp(on_opened),                               # opens nothing, keeps the paths
        forks=importlib.import_module("tests.fakes.fork_source").FakeForkSource())  # no job file unless a scene's


class CatPty(Pty):
    """The real pty adapter, opened on `cat -v` in raw mode instead of `claude attach <id>`, and on a line that
    prints and ends instead of `claude --bg …`; in the fake app's own folder, whatever folder the line names."""
    CAT = ("sh", "-c", "stty raw -echo && printf '\\033[0m' && exec cat -v")  # one mode first, then as received
    LAUNCH = ("sh", "-c", "printf 'the fake app runs no claude: a launch ends here\\r\\n'")  # and ends, code 0

    def __init__(self, root: Path):
        """Nothing runs until `open`."""
        super().__init__()                                                   # the real pty
        self._root = root                                                    # the fake app's folder

    async def open(self, argv, cwd, env, cols, rows) -> None:
        """Open the stand-in for `argv` (a launch line or an attach line) with the given size and environment."""
        line = self.LAUNCH if "--bg" in argv else self.CAT                   # what a test can see
        await super().open(line, str(self._root), env, cols, rows)           # the real adapter does the rest


def scene_names(args: "list[str]") -> "list[str]":
    """The scenes asked for, in the order given: `--look` is `look`, `--scene <name>` is `<name>` (an empty name
    when none follows); every other argument is ignored."""
    names, rest = [], iter(args)                                             # the scenes; the arguments, consumed
    for arg in rest:                                                         # in order
        if arg == "--look":                                                  # as it always was
            names.append("look")                                             # the scene that does it
        elif arg == "--scene":                                               # the plug point
            names.append(next(rest, ""))                                     # its name, or nothing
    return names                                                             # each to be imported


def _module(dotted: str, kind: str):
    """The module `dotted`, imported; a `LookupError` naming `kind` when it, or a package above it, does not exist
    (a module that exists and is broken raises its own error)."""
    try:
        return importlib.import_module(dotted)                               # its code runs here
    except ModuleNotFoundError as error:                                     # missing, or a module's own import
        if error.name is None or not (dotted == error.name or dotted.startswith(error.name + ".")):  # its own
            raise                                                            # its own traceback
        raise LookupError(f"no {kind} {dotted!r}: the module cannot be imported") from None


def load_scene(name: str) -> Prepare:
    """`tests.fakes.scenes.<name>.prepare`, or the dotted module's own `prepare`; a `LookupError` saying what is
    wrong when a plain name is not letters, digits and `_`, the module does not exist, or it has no `prepare`."""
    if not SCENE_NAME.fullmatch(name) and not DOTTED.fullmatch(name):        # nothing else is a module's name
        raise LookupError(f"a scene's name is letters, digits and _, or a dotted module's: {name!r}")
    module = _module(name if "." in name else f"{SCENES}.{name}", "scene")   # tests/fakes/scenes/<name>.py, or as named
    prepare = getattr(module, "prepare", None)                               # the plug point's one function
    if not callable(prepare):                                                # a module of another kind
        raise LookupError(f"the scene {name!r} has no prepare(adapters, root)")
    return prepare                                                           # called before the build


def layer_name(args: "list[str]") -> "str | None":
    """The package after the last `--layer`, checked: importable by its dotted name, with an `install`; None when
    none is asked. A `LookupError` saying what is wrong otherwise (`--layer` with nothing after it included)."""
    if "--layer" not in args:                                                # the default: no layer
        return None                                                          # the seam is given none
    at = len(args) - 1 - args[::-1].index("--layer")                         # the last one asked
    name = args[at + 1] if at + 1 < len(args) else ""                        # its package, or nothing
    if not SCENE_NAME.fullmatch(name) and not DOTTED.fullmatch(name):        # not a module's name
        raise LookupError(f"a layer is a dotted package's name: {name!r}")
    if not callable(getattr(_module(name, "layer"), "install", None)):       # imported; no seam's call
        raise LookupError(f"the layer {name!r} has no install(backend)")
    return name                                                              # the seam imports it again: cached


def main(argv: "list[str] | None" = None) -> int:
    """Build the real backend over the fakes, print the window's address, serve until a signal. Each scene asked
    for prepares the fakes first, in order (`--look`: the eight made-up rows of `tests/fixtures/look-sessions.json`,
    which `tests/e2e/test_look.py` reads); without one, the three of the default
    fixture, which the other browser tests read. `--layer`: that package on the launcher's seam for this run, none
    otherwise. An unknown scene or layer: exit code 2, nothing served."""
    args = sys.argv[1:] if argv is None else argv                            # what was asked for
    try:
        prepares = [load_scene(name) for name in scene_names(args)]          # every scene, before anything starts
        layer = layer_name(args)                                             # the layer asked for, or none
    except LookupError as error:                                             # unknown or malformed
        print(f"fake app: {error}", file=sys.stderr)                         # said
        return 2                                                             # nothing served
    root = Path(tempfile.mkdtemp(prefix="ade-fake-app-"))                    # outside the repository
    announce = lambda url: print(f"ADDRESS {url}", flush=True)               # read by a person or by tests/e2e
    reveal_seen = lambda path: print(f"REVEALED {path}", flush=True)         # never read as an address line
    opened_seen = lambda path: print(f"OPENED {path}", flush=True)           # a file the default program would open
    adapters = fake_adapters(root, announce, FIXTURE_HOME, on_reveal=reveal_seen, on_opened=opened_seen)  # all fakes
    adapters.clock, adapters.new_pty = Clock(), lambda: CatPty(root)         # but time passes, and the pty is real
    adapters.cli.outcomes["stop"] = (1, "", "the fake app stops no session\n")  # a refusal a page must say
    kept, launcher.LAYER_PACKAGE = launcher.LAYER_PACKAGE, layer             # the seam's name for this run only
    try:
        for prepare in prepares:                                             # in the order given
            prepare(adapters, root)                                          # the scene's fakes
        adapters.store.settings.setdefault("quick_commands", "always")       # the key menu always there, for the checks
                                                                             # that read it (a person's: when asked)
        return launcher.run(launcher.build(adapters))                        # the real server, the real page
    finally:
        launcher.LAYER_PACKAGE = kept                                        # given back (a caller in this process)
        runtime = adapters.env.app_dirs().runtime                            # the control file's folder, made by its write
        for folder in (runtime, runtime.parent, root):                       # what this run made, innermost first
            try:
                folder.rmdir()                                               # gone when nothing was left in it
            except OSError:                                                  # not made, or a scene left files there
                pass                                                         # kept, for whoever wants to look


if __name__ == "__main__":                                                   # `python -m tests.fakes.app`
    sys.exit(main())                                                         # its exit code is the result

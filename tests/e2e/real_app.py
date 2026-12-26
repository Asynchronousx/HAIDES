"""The app under a real run: the real backend, in this process, over the real adapters,
with folders of its own (settings, layout, log, control file in a temporary place: nothing is restored «as left»
and no row is selected at start). Claude Code itself runs as the person runs it: the same config directory and
environment, minus the failing `claude` that `tests/conftest.py` puts first on the PATH and minus the session
variables a pty never gets.

Also the run's own folder and the run's own `claude` calls: the list, the version, and the stop and delete of the
sessions the run started (always behind `interlock.RunGuard.check_row`).
"""
import json                                                                  # the list's output; the settings file
import os                                                                    # the environment
import subprocess                                                            # the run's own `claude` and `git` calls
from pathlib import Path                                                     # folders

from aiohttp import web                                                      # the server, in this process

from ade import launcher                                                     # the real composition
from ade.adapters import hosted                                              # this host's reader of a connection's owner
from ade.adapters.claude.cli import ClaudeCli                                # every real adapter
from ade.adapters.claude.transcript_reader import TranscriptReader           # what a conversation says
from ade.adapters.clock import Clock
from ade.adapters.control_file import ControlFile
from ade.adapters.env import AppDirs, Env
from ade.adapters.font_lister import FontLister
from ade.adapters.fs_reader import FsReader
from ade.adapters.fs_watch import FsWatch
from ade.adapters.git_reader import GitReader
from ade.adapters.highlighter import Highlighter
from ade.adapters.log import Log
from ade.adapters.pty_bridge import Pty
from ade.adapters.settings_store import SettingsStore
from ade.adapters.terminal_profiles import TerminalProfiles
from ade.api.access import new_code                                          # the one-time code
from tests import conftest                                                   # the failing `claude`'s folder
from tests.fakes.browser import FakeBrowser                                  # the test opens the page itself
from tests.fakes.file_manager import FakeFileManager                         # no folder is ever shown

ASK_RULES = {"permissions": {"ask": ["Bash(touch:*)", "Edit(/probe.txt)"]}}  # gate 8a's prompt: `touch probe.txt`
                                                                             # by Bash, or the file by any edit tool
                                                                             # (2.1.323 warns a Write rule never matches)


def real_environ() -> "dict[str, str]":
    """This process's environment with the failing `claude` taken off the PATH: the real one is found."""
    env = dict(os.environ)                                                   # a copy
    parts = [p for p in env.get("PATH", "").split(os.pathsep) if p and Path(p) != conftest.FAKE_DIR]  # the rest
    env["PATH"] = os.pathsep.join(parts)                                     # the person's PATH
    return env                                                               # read by `Env` and the run's calls


class OwnDirsEnv(Env):
    """The real environment, except that the app's own folders are under `root` (settings, layout, log, control)."""

    def __init__(self, environ: "dict[str, str]", root: Path):
        """`root` is a temporary folder of the test."""
        super().__init__(environ)                                            # Claude Code's folders as the person's
        self._root = root                                                    # the app's own

    def app_dirs(self) -> AppDirs:
        """Empty folders of the app; the home stays the person's (the list is read from it)."""
        home = super().app_dirs().home                                       # the person's home
        return AppDirs(config=self._root / "config", data=self._root / "data", runtime=self._root / "runtime",
                       home=home)                                            # nothing restored «as left»


async def serve(backend, clock: Clock) -> "tuple[web.AppRunner, str]":
    """The backend served on a free loopback port and started (`launcher.start`): its server, to be cleaned up by whoever
    asked, and the window's address with a fresh one-time code."""
    runner = web.AppRunner(backend.app, access_log=None)                     # no access log: it would hold the secret
    await runner.setup()                                                     # the application's start
    await web.TCPSite(runner, launcher.HOST, 0).start()                      # a free port
    backend.access.port = runner.addresses[0][1]                             # the Host check can pass
    await launcher.start(backend)                                            # settings, one poll, the clock
    code = new_code(backend.access, clock.monotonic())                       # works once, for 10 s
    return runner, f"http://{launcher.HOST}:{backend.access.port}/{code}"    # opened by the test's Chrome


class RealApp:
    """The backend over the real adapters, served on a free loopback port."""

    def __init__(self, root: Path, environ: "dict[str, str]"):
        """Built, not started."""
        env = OwnDirsEnv(environ, root)                                      # own folders, the person's Claude Code
        self.adapters = launcher.Adapters(
            clock=Clock(), env=env, log=Log(env), browser=FakeBrowser(), cli=ClaudeCli(env), new_pty=Pty,
            file_manager=FakeFileManager(),                                  # shows nothing
            store=SettingsStore(env), transcripts=TranscriptReader(env), git=GitReader(), fs=FsReader(),
            watch=FsWatch(), highlighter=Highlighter(), fonts=FontLister(), profiles=TerminalProfiles(),
            control=ControlFile(env), clients=launcher.AttachClients(Log(env)),
            seen=launcher.SeenStore(env),                                    # real; `seen.json` in the run's own data folder
            diff_seen=launcher.DiffSeenStore(env),                           # real; `diff_seen.json` there too
            ready=launcher.ReadyStore(env),                                  # real; `ready.json` there too
            record=launcher.RecordStore(env),                                # real; `record.json` there too
            process_end=launcher.ProcessEnd(Log(env)),                       # the hang-up a bring sends
            peer=hosted.peer())                                              # the account check, real
        self.backend = launcher.build(self.adapters)                         # the real wiring
        self.runner: "web.AppRunner | None" = None                           # set by `start`

    async def start(self) -> str:
        """Served and started; the window's address."""
        self.runner, address = await serve(self.backend, self.adapters.clock)
        return address

    async def stop(self) -> None:
        """Stop the backend: its pty closes, no session is stopped."""
        await launcher.stop(self.backend)                                    # the poll and the pty
        if self.runner is not None:                                          # served
            await self.runner.cleanup()                                      # the port is released

    def state(self) -> dict:
        """The pushed state now."""
        return self.backend.hub.state()                                      # the tree every page draws


def claude(environ: "dict[str, str]", cwd: str, *args: str, timeout: float = 60.0) -> subprocess.CompletedProcess:
    """The run's own `claude` call (the list, the version, stop, rm), with the pty's environment, stdin closed."""
    env = Env(environ).pty_environment()                                     # no session variable of this session
    return subprocess.run(["claude", *args], cwd=cwd, env=env, stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, timeout=timeout)                        # bounded


def listing(environ: "dict[str, str]") -> "list[dict]":
    """`claude agents --json --all`, read from the home, as written."""
    done = claude(environ, str(Path.home()), "agents", "--json", "--all")    # every session
    if done.returncode != 0:                                                 # a failed read is an error, not a list
        raise RuntimeError(f"claude agents failed ({done.returncode}): {done.stderr.strip()[:500]}")
    return json.loads(done.stdout)                                           # the entries


def make_folder(folder: Path, environ: "dict[str, str]") -> None:
    """The run's throwaway folder: a git repository with one commit holding its `.claude/settings.json` (the ask
    rules that make gate 8a's permission prompt certain). An existing one is kept, its settings brought to
    `ASK_RULES` and committed when they differ (the tree stays clean for `claude rm`)."""
    git = ["git", "-c", "user.name=ade e2e", "-c", "user.email=ade-e2e@invalid"]  # no person's name
    settings, text = folder / ".claude" / "settings.json", json.dumps(ASK_RULES, indent=1) + "\n"  # the rules
    fresh = not (folder / ".git").is_dir()                                   # never made before
    if not fresh and settings.is_file() and settings.read_text(encoding="utf-8") == text:  # as wanted
        return                                                               # used as it is
    settings.parent.mkdir(parents=True, exist_ok=True)                       # its settings' folder
    settings.write_text(text, encoding="utf-8")                              # the ask rules
    (folder / "README.md").write_text("A throwaway folder of ade's end-to-end checks.\n", encoding="utf-8")
    steps = ([["init", "-q"]] if fresh else []) + [["add", "-A"], ["commit", "-q", "-m", "ade e2e: the ask rules"]]
    for args in steps:                                                       # one commit
        subprocess.run([*git, *args], cwd=folder, env=environ, check=True, capture_output=True, timeout=30)

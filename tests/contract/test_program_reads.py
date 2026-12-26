"""Contract of the two readings behind the key menu's `restart to update`: `FsReader.program_of` (the link
`<root>/<pid>/exe`, as written) over a scratch root that stands for `/proc`, and `ClaudeCli.installed_program` (the
`claude` a run would start, found on the PATH every run gets, its links followed) over scratch PATH folders. The real
`/proc` and the real `claude` are never read; no process is started (the runner is replaced by a recorder)."""
import asyncio                                                               # the readers' coroutines
import os                                                                    # links and modes, made in `tmp_path`

import pytest                                                                # the fixtures

from ade.adapters.claude import cli as cli_module                            # its runner, replaced by a recorder
from ade.adapters.claude.cli import ClaudeCli                                # under test
from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.fs_reader import FsReader                                  # under test
from tests.fakes.claude_cli import FakeClaudeCli                             # the same names, in memory
from tests.fakes.fs_reader import FakeFsReader                               # the same names, in memory

VERSIONS = ".local/share/claude/versions"                                    # where each version is a file (made up)


@pytest.fixture
def runs(monkeypatch):
    """Every program the adapter would start, recorded instead of run."""
    seen = []                                                                # (argv, cwd)
    async def recorder(argv, cwd, env, timeout_s, max_bytes):                # `_process.run`'s signature
        seen.append((tuple(argv), cwd))                                      # recorded
        raise AssertionError("a reading started a process")                  # never reached when nothing runs
    monkeypatch.setattr(cli_module._process, "run", recorder)                # the only way a run starts
    return seen                                                              # read by the test


def program(tmp_path, version: str) -> str:
    """A made-up program file `<tmp>/home/<VERSIONS>/<version>`, executable; its path."""
    path = tmp_path / "home" / VERSIONS / version                            # as Claude Code installs one
    path.parent.mkdir(parents=True, exist_ok=True)                           # its folder
    path.write_text("made-up program\n", encoding="utf-8")                   # never run
    path.chmod(0o755)                                                        # executable
    return str(path)                                                         # where it is


def test_program_of_reads_the_exe_link_as_written_and_none_otherwise(tmp_path):
    # Catches: a link resolved further (a removed file's path lost), a missing pid or a plain file raising, or a read
    # of the real `/proc` when a root is given.
    root = tmp_path / "proc"                                                 # stands for `/proc`
    live, removed = program(tmp_path, "2.1.347"), str(tmp_path / "home" / VERSIONS / "2.1.346")  # one there, one gone
    for pid, target in ((101, live), (102, removed)):                        # two processes
        (root / str(pid)).mkdir(parents=True)                                # its folder
        os.symlink(target, root / str(pid) / "exe")                          # its program, as the system links it
    (root / "103").mkdir()                                                   # a process whose `exe` is no link
    (root / "103" / "exe").write_text("not a link\n", encoding="utf-8")      # readlink refuses it
    read = lambda pid: asyncio.run(FsReader().program_of(pid, str(root)))    # the real reader over the scratch root
    assert read(101) == live                                                 # the target, as written
    assert read(102) == removed                                              # a removed file's path, kept as written
    assert read(103) is None                                                 # not a link: None, never raised
    assert read(104) is None                                                 # no such process: None


def test_installed_program_is_the_first_executable_claude_of_the_runs_path_links_followed(tmp_path, runs):
    # Catches: a PATH read from the backend's own environment instead of the runs', a later folder winning, a file
    # that cannot be executed taken, the link itself answered instead of the version it leads to, or a run started.
    installed = program(tmp_path, "2.1.347")                                 # the version the link leads to
    first, second, third = tmp_path / "a", tmp_path / "b", tmp_path / "c"    # three PATH folders
    for folder in (first, second, third):                                    # each made
        folder.mkdir()                                                       # exists
    (first / "claude").write_text("made-up, not executable\n", encoding="utf-8")  # a file that may not be executed
    os.symlink(installed, second / "claude")                                 # as `~/.local/bin/claude` links it
    os.symlink(program(tmp_path, "2.1.346"), third / "claude")               # a later one: never reached
    path = os.pathsep.join(["relative/bin", str(tmp_path / "none"), str(first), str(second), str(third)])
    cli = ClaudeCli(Env({"PATH": path, "HOME": str(tmp_path / "home")}))     # the runs' environment
    assert asyncio.run(cli.installed_program()) == installed                 # the second folder's, its link followed
    assert runs == []                                                        # nothing was started


def test_installed_program_is_none_when_no_folder_holds_one(tmp_path, runs):
    # Catches: a «found» program where a run would answer 127, or a run started to find out.
    (tmp_path / "empty").mkdir()                                             # a folder with no `claude`
    (tmp_path / "dir" / "claude").mkdir(parents=True)                        # a folder named `claude`: not a file
    cli = ClaudeCli(Env({"PATH": os.pathsep.join([str(tmp_path / "empty"), str(tmp_path / "dir")])}))
    assert asyncio.run(cli.installed_program()) is None                      # none
    assert runs == []                                                        # nothing was started


def test_the_fakes_answer_from_their_tables_empty_and_none_by_default(tmp_path):
    # Catches: a fake app that reads the real `/proc` or finds a program nobody set.
    fs, cli = FakeFsReader(str(tmp_path / "checkout")), FakeClaudeCli([])    # as every fake app builds them
    assert asyncio.run(fs.program_of(os.getpid())) is None                   # even this process's own pid: no table
    assert asyncio.run(cli.installed_program()) is None                      # nobody set it
    fs.programs[7041], cli.installed = "/made/up/2.1.346", "/made/up/2.1.347"  # set by a test or a scene
    assert asyncio.run(fs.program_of(7041)) == "/made/up/2.1.346"            # from the table
    assert asyncio.run(cli.installed_program()) == "/made/up/2.1.347"        # as set

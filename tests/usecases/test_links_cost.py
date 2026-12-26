"""What one hover's `link` answer costs over the REAL git and disk (the person's remark: «it often lag on hovering/
clicking a link with some delay»): the fakes of the other links checks answer from memory, so they cannot show the two
real costs, the git processes of the confinement and the browser's installed check.

- In the default run: how many git processes one answer for a file of the checkout runs, written out (a git process
  per locating of the checkout), and that the answer is right; the same for a missing path that no folder one level
  down holds (the look one folder down starts no git) and for a path found one level down (its own two).
- Marked `timing` (no time is a gate; the times are printed for the record), run alone:
  `.venv/bin/python -m pytest -q -m timing tests/usecases/test_links_cost.py -s` — twenty answers, their median and
  largest, and the browser's installed check (`flatpak info`, read-only) timed apart.
"""
import asyncio                                                               # the use case is async
import statistics                                                            # the median
import subprocess                                                            # the made-up repository's own git
import time                                                                  # the measures
from pathlib import Path                                                     # the made-up files

import pytest                                                                # the fixture, the `timing` marker

from ade.adapters import browser                                             # the installed check, timed apart
from ade.adapters.fs_reader import FsReader                                  # the real disk
from ade.adapters.git_reader import GitReader                                # the real git
from ade.model.view import select                                            # the selection
from ade.usecases.changes import Changes                                     # the confinement
from ade.usecases.links import Links                                         # under measure
from ade.usecases.transcripts import Transcripts                             # what `Changes` is built with
from ade.usecases.view import ViewHub                                        # the shared view
from tests.fakes.browser import FakeBrowser                                  # opens nothing
from tests.fakes.clock import FakeClock                                      # stands still
from tests.fakes.file_manager import FakeFileManager                         # shows nothing
from tests.fakes.fs_watch import FakeFsWatch                                 # no watcher needed
from tests.fakes.log import FakeLog                                          # in memory
from tests.fakes.settings_store import FakeSettingsStore                     # in memory
from tests.fakes.transcript_reader import FakeTranscriptReader               # no conversation
from tests.usecases.history_rig import over                                  # Claude Code's history over a reader
from tests.usecases.test_links import Listed                                 # the rows of the last poll
from tests.usecases.tree_rig import make_row                                 # a row in the recorded shape

ANSWERS = 20                                                                 # answers measured
SCREEN = "docs/guide.md:12"                                                  # a path as the screen shows it


class CountedGit(GitReader):
    """The real git, counting the processes it starts (one per `run`)."""

    def __init__(self):
        """None started yet."""
        super().__init__()                                                   # the real reader
        self.started = 0                                                     # processes started

    async def run(self, cwd, subcommand, *args):
        """One git process, counted."""
        self.started += 1                                                    # one more
        return await super().run(cwd, subcommand, *args)                     # as the real one runs it


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    """A made-up repository with one committed file, `docs/guide.md`; the person's git configuration not read."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")                     # no ~/.gitconfig
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")                           # no /etc/gitconfig
    root = tmp_path / "checkout"                                             # the session's folder
    (root / "docs").mkdir(parents=True)                                      # made
    (root / "docs" / "guide.md").write_text("made up\n", encoding="utf-8")   # one file
    git = lambda *args: subprocess.run(["git", "-c", "user.name=made-up", "-c", "user.email=made-up@example.org",
                                        *args], cwd=root, check=True, capture_output=True)  # the test's own git
    git("init", "-q", "-b", "main")                                          # a new repository
    git("add", "docs"), git("commit", "-q", "-m", "made-up")                 # one commit
    return str(root)                                                         # its path


def built(root: str) -> "tuple[ViewHub, Changes, CountedGit, object]":
    """`Changes` over the real git and disk, the hub, the counted git, and the row of `root`, selected."""
    clock, log = FakeClock(), FakeLog()                                      # still; in memory
    hub = ViewHub(clock, FakeSettingsStore(), log)                           # the shared view
    git = CountedGit()                                                       # the real git, counted
    changes = Changes(git, FsReader(), FakeFsWatch(), Transcripts(over(FakeTranscriptReader()), hub, log), clock, hub, log)
    row = make_row(cwd=root)                                                 # a session in the checkout
    hub.apply(lambda view: select(view, row.key))                            # selected
    return hub, changes, git, row


async def answers(hub, changes, git, row, count: int, text: str = SCREEN) -> "tuple[list, list, list]":
    """`count` answers for `text` as `link` makes them (a new `Links` each, as the command builds it): the answers,
    their times in ms, the git processes each started."""
    said, times, started = [], [], []                                        # per answer
    for _ in range(count):                                                   # one hover each
        links = Links(hub, Listed(row), changes, FakeBrowser(), FakeFileManager())  # as `see._link` builds it
        before, at = git.started, time.perf_counter()                        # counted from here
        said.append(await links.would_open(text))                            # the answer
        times.append((time.perf_counter() - at) * 1000)                      # its time
        started.append(git.started - before)                                 # its git processes
    return said, times, started


def test_one_hover_answer_runs_two_git_processes_and_names_the_file(checkout):
    """The measure, written out: the confinement locates the checkout once (`confine`) and the check that the file is
    there locates it again (`on_disk`): two `git rev-parse` per answer."""
    # Catches: a hover answer that starts more git than its two locatings (each answer is asked at every rest).
    said, _times, started = asyncio.run(answers(*built(checkout), 3))        # three hovers
    assert said == [{"kind": "file", "target": "docs/guide.md"}] * 3, said
    assert started == [2, 2, 2], started


def test_a_missing_path_runs_two_git_processes_and_one_found_one_level_down_four(checkout):
    """The measure, written out (C10): a missing path that no folder directly under the session's folder holds runs
    the first reading's two locatings and no more (the look one folder down is one scan of the folder, no git); a
    path found one level down runs the first reading's two and the found file's own two (`confine`, `on_disk`)."""
    # Catches: a git process per folder looked in, or a look that locates the checkout again (every hover of a
    # missing candidate on the screen pays it).
    (Path(checkout) / "code" / "Task").mkdir(parents=True)                   # one folder down
    (Path(checkout) / "code" / "Task" / "x.md").write_text("made up\n", encoding="utf-8")  # the file
    built_here = built(checkout)                                             # the real git and disk
    said, _times, started = asyncio.run(answers(*built_here, 2, "Task/none.md"))  # nobody holds it
    assert said == [None, None] and started == [2, 2], (said, started)
    said, _times, started = asyncio.run(answers(*built_here, 2, "Task/x.md:3"))  # one folder holds it
    assert said == [{"kind": "file", "target": "code/Task/x.md"}] * 2 and started == [4, 4], (said, started)


@pytest.mark.timing
def test_the_times_of_a_hover_answer_and_of_the_browser_check(checkout):
    """Printed for the record, never a gate: twenty answers (median, largest), the installed check five times."""
    said, times, started = asyncio.run(answers(*built(checkout), ANSWERS))   # twenty hovers
    checks = []                                                              # the browser's check, timed apart
    for _ in range(5):                                                       # five times
        at = time.perf_counter()                                             # from here
        found = browser._chrome_installed()                                  # `flatpak info`: read-only
        checks.append((time.perf_counter() - at) * 1000)                     # its time
    print(f"\nlink answer: median {statistics.median(times):.1f} ms, largest {max(times):.1f} ms over {ANSWERS};"
          f" git processes per answer {sorted(set(started))}")
    print(f"browser installed check: {found}, median {statistics.median(checks):.1f} ms,"
          f" largest {max(checks):.1f} ms over 5")
    assert all(a == {"kind": "file", "target": "docs/guide.md"} for a in said)  # right, every time

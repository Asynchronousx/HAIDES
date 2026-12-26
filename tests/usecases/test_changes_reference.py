"""A file's lines equal the reference: against a repository made in `tmp_path` with the real
`GitReader` and `FsReader` (tests may run `git init` and `git commit`), `Changes.file_diff` gives a tracked
file's added, removed and context lines with their numbers, an untracked file as every line added, and a deleted file
as every line removed. The expected lines are written out here, never produced by the code under test.
"""
import asyncio                                                               # the use case is async
import subprocess                                                            # the test's own git

from ade.adapters.fs_reader import FsReader                                  # the real disk, read only
from ade.adapters.git_reader import GitReader                                # the real git, read only
from ade.model.claude.entry import row_from_entry                            # an entry → a row
from ade.usecases.changes import Changes                                     # under test
from ade.usecases.transcripts import Transcripts                             # the touched paths (none here)
from ade.usecases.view import ViewHub                                        # where the panel goes
from tests.fakes.clock import FakeClock                                      # stands still
from tests.fakes.fs_watch import FakeFsWatch                                 # no watcher needed
from tests.fakes.log import FakeLog                                          # in memory
from tests.fakes.settings_store import FakeSettingsStore                     # in memory
from tests.fakes.transcript_reader import FakeTranscriptReader               # no transcript
from tests.usecases.history_rig import over                                  # Claude Code's history over a reader
from tests.usecases.rig import entry                                         # a made-up entry

A_TXT = [{"kind": " ", "old": 1, "new": 1, "text": "one"}, {"kind": "-", "old": 2, "new": None, "text": "two"},
         {"kind": "+", "old": None, "new": 2, "text": "TWO"}, {"kind": " ", "old": 3, "new": 3, "text": "three"},
         {"kind": "+", "old": None, "new": 4, "text": "four"}]               # changed: one line replaced, one added
GONE_TXT = [{"kind": "-", "old": 1, "new": None, "text": "x"}, {"kind": "-", "old": 2, "new": None, "text": "y"}]
NEW_TXT = [{"kind": "+", "old": None, "new": 1, "text": "alpha"}, {"kind": "+", "old": None, "new": 2, "text": "beta"}]
for _line in A_TXT + GONE_TXT + NEW_TXT:                                     # no highlighter here: one plain piece each
    _line["pieces"] = [["", _line["text"]]]                                  # the syntax pieces, written out


def repository(root, monkeypatch) -> None:
    """One commit (`a.txt`, `gone.txt`), then `a.txt` changed, `gone.txt` deleted, `new.txt` untracked; the
    person's and the system's git configuration kept out of every git, the test's and the reader's."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")                     # no ~/.gitconfig
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")                           # no /etc/gitconfig
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):              # nothing pointing elsewhere
        monkeypatch.delenv(name, raising=False)                              # removed for the test
    git = lambda *args: subprocess.run(["git", "-c", "user.name=made-up", "-c", "user.email=made-up@example.org",
                                        *args], cwd=root, check=True, capture_output=True)  # the test's own git
    git("init", "-q", "-b", "main")                                          # a new repository
    (root / "a.txt").write_text("one\ntwo\nthree\n", encoding="utf-8")       # tracked
    (root / "gone.txt").write_text("x\ny\n", encoding="utf-8")               # tracked, then deleted
    git("add", "a.txt", "gone.txt"), git("commit", "-q", "-m", "made-up")    # one commit
    (root / "a.txt").write_text("one\nTWO\nthree\nfour\n", encoding="utf-8")  # changed
    (root / "gone.txt").unlink()                                             # deleted in the work tree
    (root / "new.txt").write_text("alpha\nbeta\n", encoding="utf-8")         # untracked


def changes() -> Changes:
    """The use case over the real git and disk; everything else a fake."""
    clock, log = FakeClock(), FakeLog()                                      # stand still; in memory
    hub = ViewHub(clock, FakeSettingsStore(), log)                           # the one view state
    return Changes(GitReader(), FsReader(), FakeFsWatch(), Transcripts(over(FakeTranscriptReader()), hub, log), clock,
                   hub, log)                                                 # as the launcher builds it


def test_tracked_untracked_deleted_equal_reference(tmp_path, monkeypatch):
    # Catches: lines numbered wrongly or out of order, a removed line dropped, an untracked file shown empty
    # (git prints nothing for it), a deleted file not shown as every line removed, or the groups' counts not
    # agreeing with the lines.
    root = tmp_path / "checkout"                                             # the session's folder
    root.mkdir()                                                             # made
    repository(root, monkeypatch)                                            # the three cases
    use, row = changes(), row_from_entry(entry("0000000a", cwd=str(root)))   # a session in the checkout

    async def body():
        diffs = [await use.file_diff(row, name) for name in ("a.txt", "gone.txt", "new.txt")]  # the three files
        return diffs, await use.groups(row)                                  # and the tab
    (changed, deleted, added), panel = asyncio.run(body())                   # one loop
    assert changed == {"path": "a.txt", "lines": A_TXT, "cut": False, "more": None, "note": None}  # tracked
    assert deleted == {"path": "gone.txt", "lines": GONE_TXT, "cut": False, "more": None, "note": None}  # all removed
    assert added == {"path": "new.txt", "lines": NEW_TXT, "cut": False, "more": None, "note": None}  # every line added
    assert [(f["path"], f["status"], f["counts"]) for f in panel["second"]] == [
        ("a.txt", "modified", {"added": 2, "removed": 1}), ("gone.txt", "deleted", {"added": 0, "removed": 2}),
        ("new.txt", "untracked", {"added": 2, "removed": 0})]               # the same numbers as the lines
    assert panel["label"] == "3 files · uncommitted, against HEAD on main"   # the summary line

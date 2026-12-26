"""`adapters/scratch`: the empty folder a CLI is tried in, on the real disk under `tmp_path`."""
import stat                                                                  # who may look into it
import tempfile                                                              # where the system's own go
from pathlib import Path                                                     # folders

from ade.adapters import scratch                                             # under test


def test_each_one_is_new_empty_and_nobody_elses(tmp_path, monkeypatch):
    """Among the system's temporary files, with a name a person knows again."""
    # Catches: a program tried in a folder of the person's, or in one that everybody on the computer can read.
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))                  # the test's own
    one, two = Path(scratch.made()), Path(scratch.made())
    assert one != two and {one.parent, two.parent} == {tmp_path} and one.name.startswith(scratch.PREFIX)
    assert not list(one.iterdir()) and stat.S_IMODE(one.stat().st_mode) == 0o700


def test_only_an_empty_one_is_taken_away(tmp_path):
    """What a program has written stays, whatever it is, and so does its folder."""
    # Catches: somebody's file, deleted after a check because it lay in a temporary folder.
    empty, used = tmp_path / "empty", tmp_path / "used"
    empty.mkdir(), used.mkdir(), (used / "notes.txt").write_text("mine", encoding="utf-8")
    assert scratch.removed(str(empty)) and not empty.exists()
    assert not scratch.removed(str(used)) and (used / "notes.txt").read_text(encoding="utf-8") == "mine"
    assert not scratch.removed(str(empty))                                   # gone already: nothing to do, no error

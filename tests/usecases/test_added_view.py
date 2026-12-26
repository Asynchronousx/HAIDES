"""A view of a file is added by the lines of `docs/architecture.md` alone (`tests/unit/model/added_view.py`): the backend
half, in a process of its own over a copy of the app. The page's half is `tests/e2e/test_added_view.py`."""
import json                                                                  # what the copy answers
import subprocess                                                            # a process of its own
import sys                                                                   # this interpreter

from tests.unit.model.added_view import added, steps                         # the lines, the copy

ASK = """
import json
from pathlib import Path
import ade
from ade.model.file_views import TABLE, two_views
from ade.model.settings import DEFAULTS, validate
from ade.usecases.commands.filepane import SPECS
from tests.usecases.tree_rig import TreeRig, make_row, run
rig = TreeRig(); rig.fs.add_file("run.log", "one\\ntwo\\n")
said = run(rig.tree.formatted.read(make_row(), "run.log"))
kinds = next(arg.choices for spec in SPECS if spec.name == "file-view" for arg in spec.args if arg.name == "kind")
print(json.dumps([str(Path(ade.__file__).parent), two_views("a/run.log"), DEFAULTS.log, validate({"log": "formatted"}).log, "log" in kinds, said]))
"""


def test_a_view_is_added_by_the_ten_lines_of_the_page(tmp_path):
    """Would catch: a list of the kinds kept in a second place (a setting, a command, a reader of files), a page of the
    documentation that no longer works."""
    assert len(steps()) == 10                                                # exactly these
    root = added(tmp_path)                                                   # the copy, with them
    done = subprocess.run([sys.executable, "-c", ASK], cwd=root, capture_output=True, text=True, timeout=60)  # its own
    assert done.returncode == 0, done.stderr                                 # it starts
    where, kind, first, chosen, offered, said = json.loads(done.stdout)      # what it answers
    assert where == str(root / "ade")                                        # the copy, not this tree
    assert (kind, first, chosen, offered) == ("log", "text", "formatted", True)  # its name, its setting, the command
    assert said["draw"] == "loud" and said["data"] == {"words": "ONE\nTWO\n"} and "why" not in said  # its pieces

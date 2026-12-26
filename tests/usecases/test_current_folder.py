"""The backend's own current folder is no folder of a person's. A window that is a package starts the backend in the app's
own data folder (`shell/main.js`; its check is `shell/test/unit/main.test.js`), so nothing that a person names may ever
be read against where the backend stands: a folder is given whole, or it is refused in words, and no module of the app
asks where the process stands."""
import ast                                                                   # the app's modules, read
from pathlib import Path                                                     # their files

import pytest                                                                # one case a host, one a form

from ade.model.acted import folder_path                                      # the one reader of a start's folder
from ade.model.path_form import LINUX, MACOS, WINDOWS                        # the three systems

ADE = Path(__file__).resolve().parents[2] / "ade"                            # the app
ASKS = {"os.getcwd", "os.getcwdb", "os.curdir", "os.chdir", "os.fchdir", "Path.cwd", "Path.home",
        "os.path.expanduser", "os.path.curdir"}                              # by which code asks, or moves


@pytest.mark.parametrize("host", (LINUX, MACOS, WINDOWS))
@pytest.mark.parametrize("named", (".", "made", "./made", "../made", "~/made", ""))
def test_a_folder_that_is_not_whole_is_refused_wherever_the_backend_stands(named, host, tmp_path, monkeypatch):
    # Catches: `haides start .` read against the app's data folder: a session opened there, in the folder of the app's
    # own token, while the person stood in their checkout.
    (tmp_path / "made").mkdir()                                              # a folder of that name is there
    monkeypatch.chdir(tmp_path)                                              # where the backend stands
    with pytest.raises(ValueError, match="must be an absolute path"):        # in words, before the disk is asked
        folder_path(named, host)                                             # as the client sends it: typed


def test_no_module_of_the_app_asks_where_it_stands():
    # Catches: a path made whole with the current folder, which is the app's own in a package and another one from source.
    found = [f"{path.relative_to(ADE.parent)}:{node.lineno}: {ast.unparse(node)}" for path in sorted(ADE.rglob("*.py"))
             for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
             if isinstance(node, ast.Attribute) and ast.unparse(node) in ASKS]  # a row's own `cwd` is not one
    assert found == []                                                       # nobody

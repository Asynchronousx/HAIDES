"""`haides --help`, `-h`, `help` and `--version`, from source and packaged: they answer with nothing started and nobody
asked, and every line they give is one that works there."""
import re                                                                    # the lines a person can type
import tomllib                                                               # the app's one version number

import pytest                                                                # both ways the app runs

from ade import __main__ as entry                                            # `ade`, as typed
from ade import launcher                                                     # must not be started here
from ade.adapters import product_files, self_exec                            # its two files; packaged or not
from ade.cli import ade as client                                            # must not be asked
from ade.cli import help as told                                             # under test
from ade.usecases.settings import _command_names                             # the table's names
from tests.desktop_rig import REPO, own_folders                              # the test's own folders


def never(*_args, **_kwargs):
    """A part the case must not reach."""
    raise AssertionError("reached a part this case must not reach")


@pytest.fixture(autouse=True, params=[False, True], ids=["source", "packaged"])
def packaged(request, tmp_path, monkeypatch):
    """The app run in one way or the other, where no backend is looked for, asked or started."""
    own_folders(monkeypatch, tmp_path)
    monkeypatch.setattr(self_exec, "is_packaged", lambda: request.param)
    for part, name in ((launcher, "build"), (launcher, "run"), (client, "find_backend"), (client, "send")):
        monkeypatch.setattr(part, name, never)
    return request.param


@pytest.mark.parametrize("word", ["--help", "-h", "help"])
def test_help_gives_the_lines_that_work_here(word, packaged, capsys):
    # Catches: «unknown command» for who asks what there is; a line that the packaged app refuses; a command misspelt.
    assert entry.main([word]) == 0
    said = capsys.readouterr()
    lines = re.findall(r"^  haides ?(\S*)", said.out, re.M)                  # the first word of each
    assert said.err == "" and len(lines) >= 8
    assert packaged == (not set(lines) & {"", *entry.SOURCE_ONLY})           # those of the run from source
    table = _command_names()
    assert all(line in table for line in lines if line and not line.startswith("--")), lines
    known = {*entry.FLAGS, *told.HELP, *told.VERSION, entry.check_cli.FLAG}
    assert all(line in known for line in lines if line.startswith("--")), lines
    assert max(map(len, said.out.splitlines())) <= 120                       # one line each in a terminal


def test_the_version_is_the_projects_one(capsys):
    # Catches: a number written twice, one of them old.
    number = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    assert entry.main(["--version"]) == 0
    assert capsys.readouterr().out == f"haides {number}\n"


def test_a_version_that_cannot_be_read_is_said(monkeypatch, capsys):
    # Catches: a traceback from a copy of the app with a file missing.
    def broken(_self):
        raise product_files.ProductFileError("product.json: no such file beside the package")
    monkeypatch.setattr(told.ProductFiles, "read", broken)
    assert entry.main(["--version"]) == 1
    said = capsys.readouterr()
    assert (said.out, said.err) == ("", "haides: the version cannot be read: product.json: no such file beside the package\n")

"""`windows.folder` on any host: the folder for a person's own PC has all that it needs, and nothing strange in it."""
import ast                                                                   # what a file imports
import hashlib                                                               # a made-up archive's sum
import sys                                                                   # what every Python has
import zipfile                                                               # a made-up archive

import pytest                                                                # a refusal

from tests.windows import folder                                             # under test

GIVEN = {"pytest", "msvcrt", "winreg"}                                       # in the folder; in that system's Python


def imported(name: str) -> "set[str]":
    """The modules a file of the repository asks for as soon as it is imported itself."""
    found = set()                                                            # by their full names
    for node in ast.parse((folder.ROOT / name).read_text("utf-8")).body:     # not those a call asks for later
        if isinstance(node, ast.Import):                                     # `import a.b`
            found |= {one.name for one in node.names}                        # each
        elif isinstance(node, ast.ImportFrom):                               # `from a import b`: a name, or a module
            found |= {node.module, *(f"{node.module}.{one.name}" for one in node.names)}  # both are looked for
    return found                                                             # none is imported here


def test_the_folder_lacks_nothing_that_its_checks_import():
    # Catches: a folder that breaks off at its first line on the person's PC, because a module stayed at home.
    there, looked, strange = set(folder.files()), set(), set()               # what it has; done; from neither place
    todo = [name for name in there if name.startswith("tests/")]             # from the checks on
    while todo:                                                              # until nothing new is asked for
        name = todo.pop()                                                    # one file
        assert name in there, f"{name} is not in the folder"                 # it was asked for
        looked.add(name)                                                     # once
        for module in imported(name):                                        # each module of it
            place = module.replace(".", "/")                                 # where the repository has it
            own = [one for one in (f"{place}.py", f"{place}/__init__.py") if (folder.ROOT / one).is_file()]  # its file
            todo += [one for one in own if one not in looked]                # to be looked at too
            strange |= {module} if not own and "." not in module else set()  # a name in a module has a dot
    assert "ade/adapters/windows/pty_bridge.py" in looked                    # it did follow them
    assert strange - sys.stdlib_module_names <= GIVEN                        # nothing else has to be there


def test_an_archive_that_is_not_the_known_one_makes_no_folder(tmp_path, monkeypatch):
    # Catches: a program from somewhere else handed to a person, or a folder without the texts it is started by.
    sums = {}                                                                # of two made-up archives
    for name, holds in ((folder.PYTHON, "python.exe"), ("made-1.0-py3-none-any.whl", "made.py")):  # as downloaded
        with zipfile.ZipFile(tmp_path / name, "w") as archive:               # each
            archive.writestr(holds, "made up")                               # one file in it
        sums[name] = hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()  # known
    monkeypatch.setattr(folder, "SUMS", sums)                                # instead of the real ones
    one, two = folder.made(tmp_path, tmp_path / "one"), folder.made(tmp_path, tmp_path / "two")  # twice
    assert one == two and (tmp_path / "one" / "site" / "made.py").is_file()  # the same folder
    start, page = ((tmp_path / "one" / name).read_bytes() for name in ("START.cmd", "READ ME FIRST.txt"))  # its texts
    assert start.isascii() and page.isascii()                                # drawn alike in every window
    assert start.count(b"\n") == start.count(b"\r\n") and b"\r\n& (gci " in page  # that system's lines; one to paste
    (tmp_path / "made-1.0-py3-none-any.whl").write_bytes(b"another")         # not the one that was looked at
    with pytest.raises(ValueError, match="made-1.0"):                        # which one it was
        folder.made(tmp_path, tmp_path / "three")                            # refused
    assert not (tmp_path / "three").exists()                                 # and nothing is there

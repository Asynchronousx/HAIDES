"""`python -m tests.windows.folder <downloads> <folder>`: makes the folder that a person copies to their own PC and
starts there with a double click (`start/`): the embeddable Python, pytest, the terminal's library, the app's modules
and the checks that change nothing (`pc.py`). Nothing of it is installed, there or here.

It is the same on every host, byte for byte: the sum said at the end tells whether two folders are one. `lab_start.py`
makes it on a machine that is thrown away and starts it there as the person does.
"""
from __future__ import annotations

import hashlib                                                               # is each file the right one
import shutil                                                                # the app's own files, copied
import subprocess                                                            # which modules the app has
import sys                                                                   # the two folders
import zipfile                                                               # a download is an archive
from pathlib import Path                                                     # files

HERE, ROOT = Path(__file__).resolve().parent, Path(__file__).resolve().parents[2]  # the checks; the repository
PYTHON = "python-3.14.11-embed-amd64.zip"                                    # it runs from where it is unpacked
PYTHON_AT = f"https://www.python.org/ftp/python/3.14.11/{PYTHON}"            # its publisher's own place
SUMS = {                                                                     # each download → its SHA-256
    PYTHON: "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964",
    "pytest-9.2.0-py3-none-any.whl": "07acdcf88ec174f907dc01af70bf52d49b014bbab03faeeade31c96b18c2e588",
    "pluggy-1.7.0-py3-none-any.whl": "7dd7b0d8832ba3cb632c306926ded123429211b83641b35dc5c41ad2d34f9bec",
    "iniconfig-2.3.1-py3-none-any.whl": "9121e2c1fdb355232495be3194c8dfe87ccc2d5dee45947b78e68f499790d7a7",
    "packaging-26.3-py3-none-any.whl": "d7193f7c8e4e93f444fde0262bf90af30e16fa0ad0ad44cb553c87339b23cd1c",
    "colorama-0.4.6-py2.py3-none-any.whl": "4f1d9991f5acc0ca119f9d443620b77f9d6b33703e51011c16baf57afb285fc6",
    "pygments-2.21.0-py3-none-any.whl": "2363c69b61c4a97c838da3b130dcd6468f4848992b21a82f2a63ec34377137d9",
    "pywinpty-3.1.2-cp314-cp314-win_amd64.whl": "980af688956fe78c87882682732e6eea45aa0b8d10a9628812e95878264d5204"}
LOOKS_IN = "python314.zip\n.\n..\\site\n..\\app\n"                           # its modules: from this folder alone
LEFT_OUT = ("real_bound", "real_npm", "real_powershell", "real_run", "real_sizes")  # the lab's own: they install or make
                                                                             # programs, or need Node
BESIDE = ("tests/__init__.py", "tests/fakes/__init__.py", "tests/fakes/control_file.py", "tests/fakes/log.py",
          "tests/windows/__init__.py", "tests/windows/__main__.py", "tests/windows/bound.py", "tests/windows/pc.py",
          "tests/windows/processes.py")
TEXTS = {"START.cmd": "START.cmd", "READ-ME.txt": "READ ME FIRST.txt"}       # as kept here → as the person sees it


def files() -> "list[str]":
    """What the folder has of this repository: the app's modules, as git knows them, the checks and what they need."""
    said = subprocess.run(["git", "ls-files", "-z", "--", "ade/*.py"], cwd=ROOT, check=True, capture_output=True,
                          text=True).stdout                                  # none that is not part of the app
    checks = [f"tests/windows/{path.name}" for path in sorted(HERE.glob("real_*.py")) if path.stem not in LEFT_OUT]
    return [*said.strip("\0").split("\0"), *BESIDE, *checks]                 # each by its place in the repository


def made(downloads: Path, to: Path) -> str:
    """Make `to`, which is not there yet, from the archives in `downloads`; its sum. `ValueError` for an archive that is
    not the known one: nothing is made then."""
    for name, known in SUMS.items():                                         # all of them first
        if hashlib.sha256((downloads / name).read_bytes()).hexdigest() != known:  # changed, or another one
            raise ValueError(f"{name} is not the file whose sum is known")   # said
    to.mkdir()                                                               # an error when it is there
    for name in SUMS:                                                        # each archive
        with zipfile.ZipFile(downloads / name) as archive:                   # a wheel is one too
            archive.extractall(to / ("python" if name == PYTHON else "site"))  # nothing in it is run
    (to / "python" / "python314._pth").write_bytes(LOOKS_IN.encode())        # instead of its own
    for name in files():                                                     # the app and the checks
        (to / "app" / name).parent.mkdir(parents=True, exist_ok=True)        # its folder
        shutil.copyfile(ROOT / name, to / "app" / name)                      # as it is
    for name, shown in TEXTS.items():                                        # with that system's line ends
        (to / shown).write_bytes((HERE / "start" / name).read_bytes().replace(b"\n", b"\r\n"))
    return summed(to)                                                        # which folder this is


def summed(folder: Path) -> str:
    """One sum over the names and the bytes of all the files in `folder`."""
    names = sorted(path.relative_to(folder).as_posix() for path in folder.rglob("*") if path.is_file())  # in one order
    each = [f"{name}\0{hashlib.sha256((folder / name).read_bytes()).hexdigest()}\n" for name in names]  # a line a file
    return hashlib.sha256("".join(each).encode()).hexdigest()                # of all the lines


if __name__ == "__main__":                                                   # `python -m tests.windows.folder`
    print(made(Path(sys.argv[1]), Path(sys.argv[2])))                        # its sum

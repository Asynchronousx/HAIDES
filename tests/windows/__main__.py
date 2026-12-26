"""`python -m tests.windows [name …]`: the checks that ask the real system (`real_<name>.py`), run on the third host.

Each file runs in a process of its own, bounded, so that one that hangs takes no other with it. The suite's own set-up
(`tests/conftest.py`) is left out, so that these run where nothing but this folder and the app is; `bound.py` stands in
for its bound on a test. `lab_<name>.py` changes the machine it runs on: it runs only when it is named, on a machine
that is thrown away afterwards. The exit code is 0 when every file passed.
"""
import subprocess                                                            # one process a file
import sys                                                                   # this interpreter, the names asked for
from pathlib import Path                                                     # the files beside this one

HERE, ROOT = Path(__file__).resolve().parent, Path(__file__).resolve().parents[2]  # the checks; the repository
FILE_S = 240                                                                 # seconds a file may take
LINE = ("-m", "pytest", "-q", "--noconftest", "-p", "tests.windows.bound", "-p", "no:cacheprovider", "--tb=short",
        "-o", "tmp_path_retention_policy=none", "-rfE", "-s")                # no file is left; what is printed is said


def one(path: Path) -> int:
    """Run one file; its exit code, or 124 when it did not end within `FILE_S`."""
    print(f"== {path.name}", flush=True)                                     # before its own lines
    try:
        return subprocess.run([sys.executable, *LINE, str(path)], cwd=ROOT, timeout=FILE_S).returncode  # its answer
    except subprocess.TimeoutExpired:                                        # it hangs
        print(f"{path.name}: no end within {FILE_S} s", flush=True)          # said, and the next one runs
        return 124                                                           # as a shell says it


def main(names: "list[str]") -> int:
    """Run the files named, or all of them, and say how each ended."""
    asked = [name if name.startswith("lab_") else f"real_{name}" for name in names]  # by their short names
    files = [HERE / f"{name}.py" for name in asked] or sorted(HERE.glob("real_*.py"))  # in a fixed order
    ends = {path.name: one(path) for path in files}                          # one after the other
    said = [f"{'pass' if code == 0 else f'FAIL ({code})'}  {name}" for name, code in ends.items()]  # a line a file
    print("\n".join(["== ends", *said]), flush=True)                         # last, where it is looked for
    return 1 if any(ends.values()) else 0                                    # for whoever started it


if __name__ == "__main__":                                                   # `python -m tests.windows`
    sys.exit(main(sys.argv[1:]))                                             # the names, or all

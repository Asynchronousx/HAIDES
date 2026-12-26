"""`tests.windows.pc`, its second part, against a made-up Claude Code (`fake_claude.py`): every step of it runs, and
its report names nobody. On a machine that is thrown away afterwards."""
import faulthandler                                                          # the bound of a check, taken away
import os                                                                    # the PATH, the name to look for
import shutil                                                                # the script, in a folder of its own
import subprocess                                                            # the check, in a process of its own
import sys                                                                   # this interpreter
from pathlib import Path                                                     # files

from tests.windows.programs import program                                   # a real `claude.exe` that runs a script

HERE, ROOT = Path(__file__).resolve().parent, Path(__file__).resolve().parents[2]  # beside this file; the repository


def test_every_step_of_the_second_part_is_answered(tmp_path):
    # Catches: a step that breaks off, so that the one run on a person's PC says nothing; or a report with a name in it.
    faulthandler.cancel_dump_traceback_later()                               # longer than a check may take here
    folder, report = tmp_path / "bin", tmp_path / "report.md"                # its program; the answers
    folder.mkdir(), shutil.copyfile(HERE / "fake_claude.py", folder / "made.py")  # its sessions stand beside it
    program(folder, "claude", folder / "made.py")                            # `claude.exe`
    line = [sys.executable, "-X", "utf8", "-m", "tests.windows.pc", str(report), "--yes", "--session"]  # by itself
    env = {**os.environ, "PATH": f"{folder};{os.environ['PATH']}"}           # its Claude Code is the first one
    try:
        ran = subprocess.run(line, cwd=ROOT, env=env, timeout=200, capture_output=True, text=True, encoding="utf-8",
                             errors="replace")                               # as a person starts it
    except subprocess.TimeoutExpired as error:                               # it stood still
        print(error.stdout, error.stderr, "left there:", sorted(path.name for path in folder.iterdir()))  # where
        raise                                                                # a failure
    print(ran.stdout, ran.stderr)                                            # what the person sees
    text = report.read_text("utf-8")                                         # what comes back
    assert ran.returncode == 0 and "NOT OK" not in text and "not run" not in text, text  # every step
    assert os.environ["USERNAME"].lower() not in text.lower() and str(Path.home()) not in text  # nobody

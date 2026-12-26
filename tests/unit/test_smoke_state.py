"""A package's first-run smoke (`packaging/smoke_state.py`) loads where it runs, and expects the app's own words.

In a container it runs under `python3 -I`, from another folder, with an interpreter that holds the libraries and not the
app. Would catch: a module of the app moved or given an import so that the script no longer loads there (seen otherwise
only when a package is tried), or words expected that the app does not draw.
"""
import json                                                                  # the words, over a pipe
import subprocess                                                            # that interpreter
import sys                                                                   # the interpreter of the tests
from pathlib import Path                                                     # the script

import aiohttp                                                               # the library the smokes need

from ade.model.claude import supported                                       # the words the app draws

SCRIPT = Path(__file__).resolve().parents[2] / "packaging" / "smoke_state.py"  # no package: loaded by its path
LIBRARIES = Path(aiohttp.__file__).resolve().parents[1]                      # their folder; its links are not followed
OLD = "1.0.0 (Claude Code)"                                                  # a made-up version line, below the floor
NEW = f"{supported.shown(supported.FLOOR)} (Claude Code)"                    # the oldest the app takes
LOAD = """
import importlib.util, json, runpy, sys
sys.path.append(sys.argv[1])
alone = importlib.util.find_spec("ade") is None
expected = runpy.run_path(sys.argv[2])["expected"]
words = [expected(kind, line) for kind, line in json.loads(sys.argv[3])]
print(json.dumps([alone, [[w.kind, w.line, w.title, w.lines] for w in words]]))
"""                                                                          # run in that interpreter


def test_it_loads_where_the_app_is_not_installed_and_expects_the_app_s_words(tmp_path):
    """Its own function gives the three verdicts of the app, in an interpreter that cannot import the app by itself."""
    asked = [(supported.ABSENT, ""), (supported.NOT_LOGGED_IN, NEW), (supported.TOO_OLD, OLD)]  # the smoke's three
    argv = [sys.executable, "-I", "-S", "-c", LOAD, str(LIBRARIES), str(SCRIPT), json.dumps(asked)]  # `-S`: no app
    ran = subprocess.run(argv, cwd=tmp_path, capture_output=True, text=True, timeout=60, check=False)  # from elsewhere
    assert ran.returncode == 0, ran.stderr                                   # it loaded
    alone, words = json.loads(ran.stdout)                                    # what it said
    assert alone, f"the app is installed in {LIBRARIES}: this check would prove nothing"  # as in a container
    drawn = [supported.verdict(False, None, None), supported.verdict(True, supported.parse_version(NEW), False),
             supported.verdict(True, supported.parse_version(OLD), False)]   # the app's
    assert words == [[v.kind, v.line, v.title, list(v.lines)] for v in drawn]  # word for word

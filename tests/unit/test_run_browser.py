"""`tools/run_browser.py`, the whole browser run with its failures run again alone: the failed ids read from pytest's
short summary (`FAILED` and `ERROR` lines), each run again alone up to twice, a test that passes alone named a start-up
failure and one that fails twice named a failure alone; the number passed read from pytest's own summary line. A run
that broke for any other cause (no id read, an exit code of 2 to 5, a signal, a run with no summary) is never a pass.
The parts of a run hold each test file once. Over a fake `run`: no browser starts here.
"""
import importlib.util                                                        # tools/ is not a package
import re                                                                    # the check's own read of the summary
import sys                                                                   # the module registered while it loads
from pathlib import Path                                                     # files

import pytest                                                                # a part that is none

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
SPEC = importlib.util.spec_from_file_location("tools_run_browser", REPO / "tools" / "run_browser.py")
runner = importlib.util.module_from_spec(SPEC)                               # loaded once
sys.modules[SPEC.name] = runner                                              # registered while it runs
SPEC.loader.exec_module(runner)                                              # its functions defined
RECORDED = """\
tests/e2e/cdp.py:105: RuntimeError
=========================== short test summary info ============================
FAILED tests/e2e/test_diff.py::test_diff_tab_against_the_scene - assert False
FAILED tests/e2e/test_icons.py::test_each_control_from_one_family - Assertion...
ERROR tests/e2e/test_mark.py::test_the_mark_stands_in_every_layout_and_opens_about - RuntimeError: no page
FAILED tests/e2e/test_scroll_bars.py::test_each_region_shows_a_thin_bar_only_while_scrolled_or_hovered[shell-shells-regions3]
3 failed, 259 passed, 1 deselected, 1 error in 3018.35s (0:50:18)
"""                                                                          # a whole run's tail, as pytest -q prints it
IDS = ["tests/e2e/test_diff.py::test_diff_tab_against_the_scene",
       "tests/e2e/test_icons.py::test_each_control_from_one_family",
       "tests/e2e/test_mark.py::test_the_mark_stands_in_every_layout_and_opens_about",
       "tests/e2e/test_scroll_bars.py::test_each_region_shows_a_thin_bar_only_while_scrolled_or_hovered[shell-shells-regions3]"]


def recorded_passed() -> int:
    """The number passed in `RECORDED`'s summary line, read by the check itself."""
    return int(re.search(r"(\d+) passed", RECORDED.strip().splitlines()[-1]).group(1))  # from the text


class FakeRun:
    """pytest's runs, answered from a script: the whole run's (code, text), then each test's codes, in order."""

    def __init__(self, whole: "tuple[int, str]", alone: "dict[str, list[int]]"):
        """The whole run's answer and, per id, the exit codes of its runs alone."""
        self.whole, self.alone, self.calls = whole, {k: list(v) for k, v in alone.items()}, []  # the script

    def __call__(self, args: "list[str]") -> "tuple[int, str]":
        """One pytest run: the whole one when `tests/e2e/` is asked, else the one id's next answer."""
        self.calls.append(list(args))                                        # recorded
        if "tests/e2e/" in args:                                             # the whole run
            return self.whole                                                # as scripted
        code = self.alone[args[-1]].pop(0)                                   # this id's next answer
        return code, f"{'1 passed' if code == 0 else '1 failed'} in 7.91s\n"  # its summary


def last_line(capsys) -> str:
    """The runner's last printed line."""
    return capsys.readouterr().out.strip().splitlines()[-1]                  # the verdict


def test_the_failed_ids_are_read_from_the_failed_and_the_error_lines():
    # Catches: an id read with its message, a parametrised id cut at its brackets, or an `ERROR` line passed over.
    assert runner.failed_ids(RECORDED) == IDS                                # in order, each once
    assert runner.failed_ids("ERROR tests/e2e/test_x.py::test_y - boom\n") == ["tests/e2e/test_x.py::test_y"]
    assert runner.failed_ids("5 passed in 1.00s\n") == []                    # none


def test_a_test_that_passes_at_its_second_try_alone_is_a_start_up_failure():
    # Catches: a start-up failure counted as red, or a test run alone only once where twice is the rule.
    run = FakeRun((1, ""), {"a": [1, 0]})                                    # fails once alone, then passes
    assert runner.rerun_alone("a", 2, run) is True and run.calls == [["a"], ["a"]]  # two runs, then a pass
    run = FakeRun((1, ""), {"b": [1, 1, 0]})                                 # would pass only at a third try
    assert runner.rerun_alone("b", 2, run) is False and len(run.calls) == 2  # failed alone: no third run


def test_a_run_whose_failures_all_pass_alone_is_a_pass(capsys):
    # Catches: a run made red by start-up failures, or a count of passed tests made up instead of pytest's own.
    run = FakeRun((1, RECORDED), {i: [0] if n % 2 else [1, 0] for n, i in enumerate(IDS)})  # each passes alone
    assert runner.main([], run=run) == 0                                     # a pass
    assert last_line(capsys) == f"BROWSER PASS: {recorded_passed()} passed, {len(IDS)} start-up failures"


def test_a_test_that_fails_twice_alone_fails_the_run(capsys):
    # Catches: a real failure hidden among start-up failures.
    run = FakeRun((1, RECORDED), {IDS[0]: [1, 1], **{i: [0] for i in IDS[1:]}})  # the first fails twice alone
    assert runner.main([], run=run) == 1                                     # a failure
    out = capsys.readouterr().out                                            # everything printed
    assert IDS[0] in out and out.strip().splitlines()[-1].startswith("BROWSER FAIL: 1 failed alone"), out


def test_a_broken_run_is_never_a_pass(capsys):
    # Catches: a run that stopped before its tests (no id read, a collection error, an interruption, a signal, a run
    # with no summary line) taken for a pass because nothing failed alone.
    summary = "1 passed in 1.00s\n"                                          # a summary with no failure
    for whole in ((1, summary), (2, RECORDED), (3, summary), (4, ""), (5, "no tests ran in 0.01s\n"), (-9, RECORDED),
                  (0, "")):                                                  # each other cause
        run = FakeRun(whole, {i: [0, 0] for i in IDS})                       # every id would pass alone
        assert runner.main([], run=run) == 1, whole                          # never a pass
        assert last_line(capsys).startswith("BROWSER FAIL: "), whole         # said
    run = FakeRun((0, RECORDED.replace("3 failed, ", "").replace(", 1 error", "")), {})  # a clean first run
    assert runner.main([], run=run) == 0 and run.calls == [["tests/e2e/"]]   # passed: nothing run again
    assert last_line(capsys) == f"BROWSER PASS: {recorded_passed()} passed, 0 start-up failures"


def test_the_whole_run_takes_the_runners_own_arguments():
    # Catches: arguments given to the runner dropped, or the whole run started on another folder.
    run = FakeRun((0, "2 passed in 1.00s\n"), {})                            # a clean run
    runner.main(["-x", "--deselect", "tests/e2e/test_x.py::test_y"], run=run)  # with arguments
    assert run.calls == [["tests/e2e/", "-x", "--deselect", "tests/e2e/test_x.py::test_y"]]


def test_the_parts_of_a_run_hold_each_test_file_once():
    # Catches: a file that no part runs, which no red check would ever tell, or one that two parts run.
    files = sorted(f"tests/e2e/{file.name}" for file in (REPO / "tests" / "e2e").glob("test_*.py"))  # as they are here
    asked = []                                                               # what each part gives pytest
    named = re.search(r"part: \[(.+)\]", (REPO / ".github" / "workflows" / "checks.yml").read_text(encoding="utf-8"))[1]
    for part in re.findall(r'"(.+?)"', named):                               # as the workflow names them
        runner.main(["--part", part, "-x"], run=lambda args: asked.append(list(args)) or (0, "5 passed in 9.91s\n"))
    assert all(args[-1] == "-x" for args in asked)                           # pytest's own arguments go on
    given = [args[:-1] for args in asked]                                    # the files alone
    assert sorted(sum(given, [])) == files                                   # each once
    assert max(map(len, given)) - min(map(len, given)) <= 1                  # none much longer than another


@pytest.mark.parametrize("part", ["", "0/3", "4/3", "1", "1/0", "a/b", "1/9999"])
def test_a_part_that_is_none_is_refused_before_anything_runs(part):
    # Catches: a run of no test at all, which would be a pass.
    with pytest.raises(SystemExit, match="no such part"):                    # said
        runner.main(["--part", part] if part else ["--part"], run=lambda args: pytest.fail("a test was run"))  # none

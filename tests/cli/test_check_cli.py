"""`haides --check-cli` (`ade/cli/check_cli`), dispatched in process by the entry point: what it takes, what it says
before and after the lines of the check, and its exit code. The lines: `tests/usecases/test_check_cli.py`.
"""
import asyncio                                                               # the end of what the program started
import os                                                                    # an environment for a process of its own
import re                                                                    # a path in what is printed
import shutil                                                                # the program, once more elsewhere
import subprocess                                                            # the check, read through a pipe
import sys                                                                   # this interpreter
from pathlib import Path                                                     # files, folders

import pytest                                                                # the cases

from ade import __main__ as entry                                            # `haides` and `python -m ade`
from ade import launcher                                                     # no backend is started by a check
from ade.adapters import self_exec                                           # packaged or not
from ade.cli import ade as client                                            # nothing is sent to one either
from ade.cli import check_cli                                                # under test
from ade.model.cli_check import rest                                         # its waits, shorter here
from ade.model.cli_description import parse                                  # a file that is proposed
from ade.usecases import check_listed                                        # the waits for a CLI with a list
from tests.desktop_rig import own_folders                                    # the test's own folders
from tests.usecases.held_rig import MadeUp                                   # the program

REPO = Path(__file__).resolve().parents[2]                                   # where `python -m ade` finds the app
EXAMPLE = Path(__file__).parents[1] / "programs" / "madeup.toml"             # the description that comes with it
LISTS = EXAMPLE.with_name("madeup-lists.toml")                               # and the one of a CLI with a list
SMALL = 'name = "small"\nlabel = "Small"\nprogram = "small"\nversions = []\n[lines]\nstart = []\n'  # another


def never(*_args, **_kwargs):
    """A part the case must not reach."""
    raise AssertionError("reached a part this case must not reach")          # a failure, said


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """HOME, the XDG folders and the temporary ones under the test's own folder; no backend, and none asked."""
    for part, name in ((launcher, "build"), (launcher, "run"), (client, "main"), (client, "send")):
        monkeypatch.setattr(part, name, never)
    for part in (rest, check_listed):
        monkeypatch.setattr(part, "STANDS_S", 0.2)                           # a word that stands is known sooner
    monkeypatch.setattr(check_listed, "BETWEEN_S", 0.1)                      # and a list asked again
    (tmp_path / "scratch").mkdir()
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path / "scratch"))       # where an empty folder is made
    folders = own_folders(monkeypatch, tmp_path)                             # never the person's
    Path(folders["HOME"]).mkdir(exist_ok=True)                               # where a CLI's short lines run
    return folders


@pytest.fixture
def made(monkeypatch):
    """The made-up CLI, on the PATH of this process; what it started ends with the test."""
    with monkeypatch.context() as patch:
        patch.setattr("tempfile.tempdir", None)                              # a short path: a socket's has a limit
        one = MadeUp()
    for name, value in one.variables().items():
        if name not in ("HOME", "TERM"):                                     # the test's own stays
            monkeypatch.setenv(name, value)
    yield one
    asyncio.run(one.end())                                                   # its server, and its folder


def program(folder: Path, name: str, text: str) -> Path:
    """A small program of the test's own, that can be run."""
    path = folder / name
    path.write_text(f"#!/bin/sh\n{text}\n", encoding="utf-8")
    path.chmod(0o755)
    return path


@pytest.mark.parametrize("packaged", [False, True])
def test_a_check_from_its_first_line_to_its_last(packaged, made, monkeypatch, capsys, tmp_path):
    """The model first, then what is run and where, the nine lines, what stays, what it comes to, where to read on. The
    packaged app does it too: its own shells have `haides` on their PATH."""
    # Catches: a person who learns afterwards that a prompt was sent; a package whose makers of CLIs have no check.
    monkeypatch.setattr(self_exec, "is_packaged", lambda: packaged)
    assert entry.main(["--check-cli", str(EXAMPLE), "--prompt", "permission 0.1"]) == 0
    head, lines, end = capsys.readouterr().out.split("\n\n")
    assert head.startswith("This check sends one prompt to a model: «permission 0.1».\nMade up, as ")
    assert str(EXAMPLE) in head and str(made.program) in head
    assert len(lines.splitlines()) == 9 and all(line.startswith("yes ") for line in lines.splitlines()), lines
    stays = re.search(r"The temporary folder stays: (.+)", end)[1]           # its session goes on in the server
    assert Path(stays).parent == tmp_path / "scratch" and Path(stays).is_dir() and f"run in {stays}." in head
    assert "Its server runs on" in end and "HAIDES can show it, and what it is doing." in end
    assert end.rstrip().endswith("/docs/your-cli.md")
    assert not (tmp_path / "config").exists() or not list((tmp_path / "config").rglob("*"))  # nothing of the app's


def test_a_cli_that_lists_its_sessions_is_checked_by_its_list(made, capsys, tmp_path):
    """Its own twelve lines, by the same command. The folder is given through a link, as the home of some is one: the
    session is found all the same. Nothing of the check is left."""
    # Catches: such a CLI tried as a terminal that is kept open; «no new session», for the other name of one folder.
    (tmp_path / "work").mkdir(), (tmp_path / "link").symlink_to(tmp_path / "work")
    line = ["--check-cli", str(LISTS), "--prompt", "permission 0.1", "--folder", str(tmp_path / "link")]
    assert entry.main(line) == 0
    head, lines, end = capsys.readouterr().out.split("\n\n")
    assert head.endswith(f"run in {tmp_path / 'work'}.") and "Made up, with a list, as " in head
    assert len(lines.splitlines()) == 12 and all(line.startswith("yes ") for line in lines.splitlines()), lines
    assert end.strip().startswith("HAIDES can show it, and what it is doing.\n") and made.listed() == []


def listing(folder: Path, old: str, new: str) -> str:
    """The path of that file with another text in it."""
    file, text = folder / LISTS.name, LISTS.read_text(encoding="utf-8")
    assert text.count(old) == 1, old
    file.write_text(text.replace(old, new), encoding="utf-8")
    return str(file)


def test_a_session_that_stays_in_a_list_is_said_with_its_folder(made, capsys, tmp_path):
    """No line deletes it: it is the person's to delete, and the folder it works in is not taken away."""
    # Catches: a session whose folder is gone, which nobody can open; a folder that stays, and nobody knows why.
    assert entry.main(["--check-cli", listing(tmp_path, 'delete = ["delete", "{id}"]\n', "")]) == 0
    said, ((id, *_),) = capsys.readouterr().out, made.listed()
    stays = re.search(rf"The session of this check is still in its list: {id}\nThe temporary folder stays: (.+)", said)
    assert Path(stays[1]).is_dir() and Path(stays[1]).parent == tmp_path / "scratch"


@pytest.mark.parametrize("old, new, prompt, end", [
    ('start = ["start"]', 'start = ["sessions"]', [], "HAIDES cannot start a session of it."),
    ('busy = "working"', 'busy = "idle"', ["--prompt", "work 30"],           # longer than anybody looks
     "HAIDES can start a session of it, and does not know what it is doing: its list does not say."),
], ids=["no start", "no state"])
def test_what_is_missing_for_a_list_to_be_of_use_is_said_at_the_end(old, new, prompt, end, made, monkeypatch, capsys,
                                                                    tmp_path):
    """A start, or the state of what was started: without one of them the check ends with 1."""
    # Catches: «HAIDES can show it», said of a CLI whose sessions nobody can start.
    monkeypatch.setattr(check_listed, "NEW_ENTRY_WAIT_S", 0.05)
    monkeypatch.setattr(rest, "BEGINS_S", 0.5)                               # at rest for so long: it says no more
    assert entry.main(["--check-cli", listing(tmp_path, old, new), *prompt]) == 1
    assert end in capsys.readouterr().out


@pytest.mark.parametrize("old, new, why, right", [
    ('prompt = ["start", "--", "{prompt}"]\n', "", "sessions.prompt: is missing", '[sessions]\nprompt = ["start", '),
    ('[lines]\n', '[lines]\nresume = ["{id}"]\n', "lines.resume: has no meaning beside [sessions]",
     "[sessions]\nlist = "),
], ids=["a prompt that nothing takes", "a line that is never run"])
def test_a_file_for_a_list_is_refused_with_what_its_table_needs(old, new, why, right, monkeypatch, capsys, tmp_path):
    """The key, the reason, and the same thing written right: in the place where it counts for such a CLI."""
    # Catches: a person sent to `[lines]` for a CLI that has none there; a prompt that is dropped without a word.
    monkeypatch.setattr(check_cli, "ListedCheck", never)
    assert entry.main(["--check-cli", listing(tmp_path, old, new), "--prompt", "hello"]) == 1
    said = capsys.readouterr()
    assert said.out == "" and why in said.err and f"for example:\n\n{right}" in said.err, said.err


def test_a_program_without_a_file_gets_the_file_to_begin_with(made, capsys, tmp_path):
    """Given by its path, it is found in its own folder; without a prompt nothing goes to a model."""
    # Catches: the first step left to be guessed; a program that has to be installed before it can be tried.
    path = shutil.copy2(made.program, tmp_path / "another")                  # in no folder of the PATH
    assert entry.main(["--check-cli", str(path)]) == 0
    said = capsys.readouterr().out
    assert said.startswith("This check sends nothing to a model; with --prompt") and str(path) in said
    where, file = re.search(r"To begin with, (\S+):\n\n(.+?)\n\nWhat", said, re.DOTALL).groups()
    assert where.endswith("/haides/clis/another.toml") and parse(file, "another").program == "another"
    assert not list((tmp_path / "scratch").iterdir()) and "stays" not in said  # the empty folder is gone again


def test_a_program_that_a_file_describes_is_checked_as_that_file_says(made, capsys, tmp_path):
    """Given by its path, a build of its maker's that no PATH has: the file that names the program is found."""
    # Catches: «with no file that describes it», and a second file to begin with, for a CLI that has one.
    folder = check_cli.hosted.env().app_dirs().config / "clis"               # the person's own files
    folder.mkdir(parents=True)
    text = EXAMPLE.read_text(encoding="utf-8")
    (folder / "ours.toml").write_text(text.replace('name = "madeup"', 'name = "ours"', 1), encoding="utf-8")
    (tmp_path / "build").mkdir()
    path = shutil.copy2(made.program, tmp_path / "build" / "madeup")         # the new one, beside the one on the PATH
    assert entry.main(["--check-cli", str(path)]) == 0
    said = capsys.readouterr().out
    assert f"as {folder / 'ours.toml'} describes it: {path}, run in" in said and "To begin with" not in said


@pytest.mark.parametrize("line", [["claude"], ["{there}/claude"], ["claude", "--prompt", "hello"]])
def test_claude_code_is_built_in_and_nothing_is_run(line, monkeypatch, capsys, tmp_path):
    """The one CLI that the app knows without a file: said, with where its program is."""
    # Catches: a check that reads as if Claude Code were not supported, and offers a file for it.
    monkeypatch.setattr(check_cli, "CliCheck", never)
    there = program(tmp_path, "claude", "exit 97").parent                    # it is never started
    monkeypatch.setenv("PATH", str(there))
    assert entry.main(["--check-cli", *(word.format(there=there) for word in line)]) == 0
    said = capsys.readouterr()
    assert said.err == "" and ".toml" not in said.out and "nothing was run" in said.out
    assert said.out.startswith(f"Claude Code is built into HAIDES and needs no file that describes it: {there}/claude.\n")
    (there / "claude").unlink()                                              # not on this computer
    assert entry.main(["--check-cli", "claude"]) == 1
    assert "needs no file that describes it: claude, which is not on the PATH here." in capsys.readouterr().out


def test_a_folder_that_was_given_is_used_and_left(made, capsys, tmp_path):
    """The person's own: where the program runs, and never taken away."""
    # Catches: an empty folder of the person's, gone after a check.
    (tmp_path / "work").mkdir()
    assert entry.main(["--check-cli", "madeup", "--folder", str(tmp_path / "work")]) == 0
    assert f"run in {tmp_path / 'work'}." in capsys.readouterr().out and (tmp_path / "work").is_dir()
    assert not list((tmp_path / "scratch").iterdir())                        # and no other is made


def test_a_program_that_says_nothing_ends_with_1(monkeypatch, capsys, tmp_path):
    """It can be shown, as open: that is not what a check is run for."""
    # Catches: a build that goes on although its CLI has stopped to say what it does.
    monkeypatch.setattr(rest, "READY_S", 1.5)
    quiet = program(tmp_path, "quiet", "echo ready; read line")
    assert entry.main(["--check-cli", str(quiet)]) == 1
    said = capsys.readouterr().out
    assert "HAIDES can show it, as open and no more" in said and "clis/quiet.toml" in said
    ends = program(tmp_path, "ends", "echo no room >&2; exit 4")
    assert entry.main(["--check-cli", str(ends)]) == 1
    said = capsys.readouterr().out
    assert "HAIDES cannot show it, since it does not run." in said and "«no room»" in said and "clis/" not in said


def test_a_file_that_cannot_be_used_gets_its_key_the_reason_and_a_right_one(monkeypatch, capsys, tmp_path):
    """By its name, the person's own file; by its path, that one. Nothing is run."""
    # Catches: «cannot be used», and an evening spent on one letter.
    monkeypatch.setattr(check_cli, "CliCheck", never)
    folder = check_cli.hosted.env().app_dirs().config / "clis"
    folder.mkdir(parents=True)
    for path, asked in ((folder / "small.toml", "small"), (tmp_path / "small.toml", str(tmp_path / "small.toml"))):
        path.write_text(SMALL + 'promt = ["-p", "{prompt}"]\n', encoding="utf-8")
        assert entry.main(["--check-cli", asked]) == 1
        said = capsys.readouterr()
        assert said.out == "" and said.err.startswith(f"haides: {path}: lines.promt: is not a key of this file\n")
        assert '[lines]\nprompt = ["--prompt={prompt}"]' in said.err
    (tmp_path / "small.toml").write_text("name = ", encoding="utf-8")        # no TOML at all: a whole small file
    assert entry.main(["--check-cli", str(tmp_path / "small.toml")]) == 1
    assert "not TOML" in (said := capsys.readouterr().err) and 'program = "madeup"' in said


@pytest.mark.parametrize("line, why", [
    (["madeup-9"], "no file describes a CLI named madeup-9, and there is no such program on the PATH here"),
    (["there/is/none"], "no file describes a CLI named there/is/none"),
    (["none.toml"], "there is no file none.toml"),
    ([str(EXAMPLE), "--folder", "/there/is/none"], "there is no folder /there/is/none"),
])
def test_what_is_not_there_is_said_and_nothing_is_run(line, why, monkeypatch, capsys):
    """One line, and no name of a CLI that comes with the app."""
    # Catches: a traceback for a slip in a name.
    monkeypatch.setattr(check_cli, "CliCheck", never)
    assert entry.main(["--check-cli", *line]) == 1
    said = capsys.readouterr()
    assert said.out == "" and said.err.startswith(f"haides: {why}") and said.err.count("\n") == 1


def test_a_prompt_is_never_typed_for_a_person(monkeypatch, capsys, tmp_path):
    """Without a line that takes one, a prompt is refused with the line that would."""
    # Catches: a check that types it into the program, as the app never does.
    monkeypatch.setattr(check_cli, "CliCheck", never)
    (tmp_path / "small.toml").write_text(SMALL, encoding="utf-8")
    assert entry.main(["--check-cli", str(tmp_path / "small.toml"), "--prompt", "hello"]) == 1
    said = capsys.readouterr()
    assert said.out == "" and "lines.prompt: is missing" in said.err and "{prompt}" in said.err


@pytest.mark.parametrize("line, code", [([], 2), (["madeup", "--promt", "x"], 2), (["madeup", "--pro", "x"], 2),
                                        (["a", "b"], 2), (["--help"], 0)])
def test_a_line_that_cannot_be_read_ends_with_2(line, code, capsys):
    """Said with how it is written; a flag cut short is none: it could be another one tomorrow."""
    # Catches: `--promt "…"` taken for no prompt, and a check of something else than was asked.
    with pytest.raises(SystemExit) as ended:
        entry.main(["--check-cli", *line])
    said = capsys.readouterr()
    assert ended.value.code == code and "haides --check-cli" in (said.err or said.out)


def test_a_check_is_printed_whole_whatever_code_the_system_gives_a_pipe(tmp_path):
    # Catches: a check that is kept in a file (`haides --check-cli … > check.txt`) and ends with an error in its first
    # line, on a system whose pipes have an older code.
    file = tmp_path / "\u21b5" / "small.toml"                                # a letter that code does not have
    file.parent.mkdir(), file.write_text(SMALL, encoding="utf-8")            # its program is not on the PATH
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "TMPDIR": str(tmp_path / "scratch")}  # as Python opens one there
    ran = subprocess.run([sys.executable, "-m", "ade", "--check-cli", str(file)], cwd=REPO, env=env, capture_output=True,
                         timeout=60)
    assert (ran.returncode, ran.stderr) == (1, b"")                          # it does not start: told, and no traceback
    head, lines, _end = ran.stdout.decode("utf-8").split("\n\n")
    assert str(file) in head and len(lines.splitlines()) == 9                # to its last line


def test_ctrl_c_is_no_traceback(monkeypatch, capsys):
    """One line, and 1: the check says nothing whole."""
    # Catches: forty lines of Python after a person has had enough.
    def interrupted(coroutine):
        """As the loop ends when the key is pressed."""
        coroutine.close()
        raise KeyboardInterrupt
    monkeypatch.setattr(check_cli.asyncio, "run", interrupted)
    assert entry.main(["--check-cli", "madeup"]) == 1
    assert capsys.readouterr().err == "haides: the check was ended before its last line\n"

"""What `tests/native/lab_packaged.py` brings back of a build, and which kinds of build it refuses together. Nothing is
built: the build's folder is written here, and the program stops before it takes anything of the machine.
"""
import os                                                                    # a program's surroundings
import subprocess                                                            # a run of its own
import sys                                                                   # this interpreter
from pathlib import Path                                                     # the repository

import pytest                                                                # what is refused

from tests.native import lab_packaged                                        # the program

SUMS = f"{'1' * 64}  made-up-1.0.dmg\n{'2' * 64}  made-up-1.0.zip\n"         # the build's own list
SAYS = """import sys
from pathlib import Path
from tests.native.said import Story
story = Story(Path(sys.argv[1]))
with story.step("a press of ↵"):
    story.fact("the pane", "❯ ┬ ●")
print((Path(sys.argv[1]) / "SUMMARY.txt").read_text(encoding="utf-8"), flush=True)
sys.exit(0 if story.whole else 1)
"""                                                                          # a run of one step, said as the real ones are


def test_what_a_person_is_given_comes_back_with_its_sums_and_the_feeds_file(tmp_path):
    # Catches: a release whose packages come without the list they are checked with, or without the file the installed
    # copies ask for; or one that carries the builder's own notes.
    built, back = tmp_path / "packages", tmp_path / "back"                   # the build's folder; what is brought back
    (built / "mac-arm64" / "HAIDES.app").mkdir(parents=True)                 # the unpacked app
    for name in ("made-up-1.0.dmg", "made-up-1.0.zip", "latest-mac.yml", "builder-debug.yml"):  # what the builder leaves
        (built / name).write_text(name, encoding="utf-8")                    # told apart
    (built / "SHA256SUMS").write_text(SUMS, encoding="utf-8")                # the build's list
    lab_packaged.kept(built, back, "latest-mac.yml")                         # as after a build
    assert {file.name: file.read_text(encoding="utf-8") for file in back.iterdir()} == {
        "SHA256SUMS": SUMS, "made-up-1.0.dmg": "made-up-1.0.dmg", "made-up-1.0.zip": "made-up-1.0.zip",
        "latest-mac.yml": "latest-mac.yml"}                                  # these four, whole
    (built / "latest-mac.yml").unlink()                                      # an app that asks no feed
    lab_packaged.kept(built, tmp_path / "other", "latest-mac.yml")           # brought back as well
    assert sorted(file.name for file in (tmp_path / "other").iterdir()) == [
        "SHA256SUMS", "made-up-1.0.dmg", "made-up-1.0.zip"]                  # without the file nobody asks for


@pytest.mark.parametrize("beside", ["--folder", "--closing", "--packages"])
def test_a_release_is_asked_for_alone(beside, monkeypatch, tmp_path, capsys):
    # Catches: an app of one part, or without its feed, handed on as the packages of a release.
    monkeypatch.setenv("GITHUB_ACTIONS", "true")                             # as on a machine of the lab
    monkeypatch.setattr(lab_packaged, "OUT", tmp_path)                       # nothing is written in the repository
    with pytest.raises(SystemExit) as stopped:                               # before anything is built
        lab_packaged.main(["--release", beside])                             # two kinds at once
    assert stopped.value.code == 2 and "--release goes alone" in capsys.readouterr().err  # said


def test_it_runs_on_no_persons_machine(monkeypatch, capsys):
    # Catches: a person's screen, keyboard and folders taken by a story told on their own computer.
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)                      # as on a person's
    assert lab_packaged.main(["--release"]) == 2                             # refused
    assert "only on a machine of the lab" in capsys.readouterr().err         # in words


def test_a_run_says_any_sign_in_a_log_that_knows_few(tmp_path):
    # Catches: the release's run on the third host ended by the first sign of a step's name that its log has no letter for.
    env = {**os.environ, "PYTHONIOENCODING": "cp1252"}                       # as that system gives a program whose words go into a file
    ran = subprocess.run([sys.executable, "-c", SAYS, str(tmp_path)], cwd=Path(__file__).parents[2], env=env, capture_output=True,
                         timeout=60)                                         # a second
    said = ran.stdout.decode("utf-8")                                        # every letter
    assert ran.returncode == 0 and "-- a press of ↵" in said and "the pane: ❯ ┬ ●" in said, ran.stderr  # its step and its fact
    assert said.count("a press of ↵") == 2 and "WHOLE: 1 steps" in said      # and all of it once more

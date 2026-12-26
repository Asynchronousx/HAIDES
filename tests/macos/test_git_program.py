"""Which program stands for git on the second host (`macos.git_program`), on any POSIX host: the system's stand-in for git
and its `xcode-select` are made up and note every start. There a start of that stand-in opens a window over whatever the
person does, so one start of it is the fault every check here looks for."""
import asyncio                                                               # the reader is async
import shutil                                                                # where this machine's git is
import subprocess                                                            # a made-up repository
from pathlib import Path                                                     # the made-up system

import pytest                                                                # an expected error; one case a row

from ade.adapters.git_reader import NO_PLACE, GitMissing, GitReader          # who asks before each call
from ade.adapters.macos import git_program                                   # under test
from tests.contract.standins import calls, standin                           # programs that note their starts

NONE = {"code": 2, "stderr": "xcode-select: error: Unable to get active developer directory.\n"}  # what that system says
WHERE = ("rev-parse", "--show-toplevel")                                     # one question of the app's


class Mac:
    """That system, made up: its stand-in for git and its `xcode-select` in one folder, which is the whole PATH; the place
    of the developer tools; a repository of this machine's own git."""

    def __init__(self, top: Path, monkeypatch):
        """No tools yet."""
        self.top, self.bin, self.repo = top, top / "usr-bin", top / "repo"   # what there is
        self.windows, self.asked = top / "windows.jsonl", top / "asked.jsonl"  # the starts of either
        standin(self.bin, "git", record=self.windows, code=1)                # a start of it opens the window
        self.says(**NONE)                                                    # no tools
        monkeypatch.setattr(git_program, "STAND_IN", str(self.bin / "git"))  # in the place of the system's
        monkeypatch.setattr(git_program, "SELECT", str(self.bin / "xcode-select"))
        self.env, self.real = {"PATH": str(self.bin)}, shutil.which("git")   # one folder; this machine's git
        subprocess.run([self.real, "init", "-q", str(self.repo)], check=True)  # with nothing in it
        monkeypatch.setenv("PATH", self.env["PATH"])                         # for the reader as well
        self.program = git_program.MacGitProgram()                           # one for the whole run, as the app has it
        self.reader = GitReader(None, self.program)                          # as the launcher joins them

    def says(self, **rule) -> None:
        """What `xcode-select` answers from now on."""
        standin(self.bin, "xcode-select", record=self.asked, **rule)         # and that it was asked

    def installed(self, name: str = "Developer") -> str:
        """The developer tools are there: their own git (this machine's, by a link), and `xcode-select` names them."""
        place = self.top / name / git_program.WITHIN                         # `Developer/usr/bin/git`
        place.parent.mkdir(parents=True, exist_ok=True), place.symlink_to(self.real)  # a program that works
        self.says(stdout=f"{self.top / name}\n")                             # as that system prints it
        return str(place)                                                    # what is to be started

    async def where(self) -> str:
        """The app's question in the repository, through the reader."""
        return (await self.reader.run(str(self.repo), *WHERE)).stdout.decode().strip()  # its top


@pytest.fixture
def mac(tmp_path, monkeypatch) -> Mac:
    """One, with no tools."""
    return Mac(tmp_path, monkeypatch)


def test_without_the_tools_no_window_opens_however_often_git_is_asked(mac):
    # Catches: the stand-in started at each look at a folder, or `xcode-select` started at each of them.
    async def body():
        for _ in range(6):                                                   # as the tree and the Diff tab do
            with pytest.raises(GitMissing):                                  # said, for the page's one sentence
                await mac.where()                                            # nothing is run
    asyncio.run(body())
    assert calls(mac.windows) == [] and [one["argv"] for one in calls(mac.asked)] == [["-p"]]  # asked once in ten seconds


def test_the_tools_own_git_answers_and_they_are_looked_for_once(mac):
    # Catches: the stand-in started because the tools are there, a program that does not answer as git, or a second process
    # before every call.
    git = mac.installed()                                                    # their own git

    async def body():
        return [await mac.where() for _ in range(3)], await mac.program.now(mac.env)  # asked, and which one it is
    assert asyncio.run(body()) == ([str(mac.repo)] * 3, git)                 # by its whole path
    assert calls(mac.windows) == [] and len(calls(mac.asked)) == 1           # and no more


def test_in_somebody_elses_folder_the_same_git_is_asked_with_nothing_of_the_persons(mac, monkeypatch):
    # Catches: the stand-in started for the folders that are not the session's, or that host's git given there what the
    # person set up for all their repositories.
    monkeypatch.setenv("HOME", str(mac.top))                                 # the person's
    ask, homes = lambda: mac.reader.run_apart(str(mac.repo), str(mac.top), *WHERE), mac.top / "homes.txt"  # one question
    with pytest.raises(GitMissing):                                          # no tools: said here too
        asyncio.run(ask())
    git = Path(mac.installed())                                              # the tools' own, which notes whose home it has
    git.unlink(), git.write_text(f'#!/bin/sh\necho "$HOME" >> "{homes}"\nexec "{mac.real}" "$@"\n'), git.chmod(0o755)
    monkeypatch.setattr(git_program, "AGAIN_S", 0.0), setattr(mac.program, "_again", 0.0)  # «none» is asked again at once
    assert asyncio.run(ask()).stdout.decode().strip() == str(mac.repo)       # it answers
    assert homes.read_text().split() == [str(mac.top), NO_PLACE]             # once with the person's settings, to read them
    assert calls(mac.windows) == []                                          # and nothing opened


def test_another_git_on_the_path_is_started_by_its_name(mac, tmp_path):
    # Catches: a package manager's git left aside for the system's, or `xcode-select` asked where it says nothing of use.
    other = tmp_path / "other"                                               # a package manager's folder, first on the PATH
    other.mkdir(), (other / "git").symlink_to(mac.real)                      # its git
    assert asyncio.run(mac.program.now({"PATH": f"{other}:{mac.bin}"})) == "git"  # found by the run, as on the first host
    assert calls(mac.asked) == [] == calls(mac.windows)                      # nobody else was started


def test_a_link_to_the_stand_in_is_the_stand_in(mac, tmp_path):
    # Catches: `/usr/local/bin/git`, a link to the system's own, started as if it were a git.
    linked = tmp_path / "linked"                                             # first on the PATH
    linked.mkdir(), (linked / "git").symlink_to(mac.bin / "git")             # leads to the stand-in
    with pytest.raises(GitMissing):                                          # no git
        asyncio.run(mac.program.now({"PATH": f"{linked}:{mac.bin}"}))
    assert calls(mac.windows) == []                                          # nothing opened


def test_tools_installed_or_removed_while_the_app_runs(mac, monkeypatch):
    # Catches: a Diff tab that goes on saying «not installed» until a restart, or the stand-in started once the tools were
    # taken away.
    monkeypatch.setattr(git_program, "AGAIN_S", 0.0)                         # «none» is asked again at once

    async def body():
        with pytest.raises(GitMissing):                                      # none yet
            await mac.where()
        place = mac.installed()                                              # the person installs them
        found = [await mac.where()]                                          # at the next look
        Path(place).unlink(), mac.says(**NONE)                               # and removes them
        with pytest.raises(GitMissing):                                      # none again
            await mac.where()
        mac.installed("Xcode")                                               # then others, in another place
        return [*found, await mac.where()]                                   # what it answered each time
    assert asyncio.run(body()) == [str(mac.repo)] * 2 and calls(mac.windows) == []  # and no window


SAID = {"tools with no git in them": {"stdout": "/made/up/Developer\n"}, "a folder with no place": {"stdout": "Developer\n"},
        "nothing": {"stdout": ""}, "a failure with a folder": {"stdout": "/made/up\n", "code": 1},
        "no answer in time": {"sleep": 60}}                                  # what else `xcode-select` may do


@pytest.mark.parametrize("said", SAID)
def test_whatever_else_it_says_nothing_is_started(mac, monkeypatch, said):
    # Catches: a path made of half an answer, or an empty tools folder (as an upgrade of that system may leave it) taken for
    # git.
    monkeypatch.setattr(git_program, "TIMEOUT_S", 0.5)                       # a short bound
    mac.says(**SAID[said])                                                   # this one
    with pytest.raises(GitMissing):                                          # no git
        asyncio.run(mac.where())
    assert calls(mac.windows) == []                                          # and no window


def test_a_system_without_xcode_select_has_no_git_there(mac):
    # Catches: an error of another kind, which the page would word as a folder that is gone.
    (mac.bin / "xcode-select").unlink()                                      # no such program
    with pytest.raises(GitMissing):                                          # said the same way
        asyncio.run(mac.where())
    assert calls(mac.windows) == []                                          # and no window

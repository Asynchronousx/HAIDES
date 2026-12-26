"""Contract of `adapters.git_reader`, against a repository created in `tmp_path` (tests may run `git init` and
`git commit`), with the person's git configuration kept out. Where a call must be observed (its exact line,
a hang, concurrency, a refusal) a stand-in `git` on a PATH of its own records it."""
import asyncio                                                               # the reader's coroutines
import subprocess                                                            # the test's own git calls

import pytest                                                                # parametrised cases

from ade.adapters import git_reader as git_module                            # its bounds, patched per test
from ade.adapters.git_reader import GitMissing, GitReader, GitRefused, GitResult  # under test
from tests.contract.standins import calls, gone, standin                     # stand-in programs
from tests.fakes.git_reader import NOT_A_REPOSITORY, FakeGitReader           # the fake, same refusals

STATUS = ("--porcelain=v2", "-z", "--untracked-files=all")                   # the app's status call
REFUSED_SUBCOMMANDS = ["commit", "push", "add", "checkout", "stash", "config", "worktree add", "worktree", "STATUS",
                       "status;rm", "", "diff --output=x"]                   # writing, unlisted or malformed
REFUSED_ARGS = [("--output=/tmp/made-up",), ("--output", "/tmp/made-up"), ("a\0b",)]  # a write, or not one argument


@pytest.fixture
def isolated(monkeypatch):
    """The person's and the system's git configuration are not read by any git of the test."""
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")                     # no ~/.gitconfig
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")                           # no /etc/gitconfig
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_CEILING_DIRECTORIES"):  # nothing pointing elsewhere
        monkeypatch.delenv(name, raising=False)                              # removed for the test


@pytest.fixture
def repo(tmp_path, isolated):
    """A repository with one commit (`a.txt`), then `a.txt` changed and `b.txt` untracked."""
    root = tmp_path / "checkout"                                             # the session's folder
    root.mkdir()                                                             # made
    git = lambda *args: subprocess.run(["git", "-c", "user.name=made-up", "-c", "user.email=made-up@example.org",
                                        *args], cwd=root, check=True, capture_output=True)  # the test's own git
    git("init", "-q", "-b", "main")                                          # a new repository
    (root / "a.txt").write_text("one\ntwo\n", encoding="utf-8")              # tracked
    git("add", "a.txt"), git("commit", "-q", "-m", "made-up")                # one commit
    (root / "a.txt").write_text("one\nTWO\n", encoding="utf-8")              # changed
    (root / "b.txt").write_text("new\n", encoding="utf-8")                   # untracked
    return str(root)                                                         # its path


@pytest.fixture
def recorded(tmp_path, monkeypatch, isolated):
    """A stand-in `git` alone on the PATH; its record."""
    record = tmp_path / "git-record.jsonl"                                   # every call
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))                        # nothing else can run
    return tmp_path / "bin", record                                          # for the test's stand-in


def test_status_and_diff_print_what_git_prints(repo):
    """The raw output of the app's status and diff calls: the change and the untracked file are there, and the
    diff ends with the changed line removed and added. Would catch: output decoded, reshaped or cut short."""
    run = lambda *args: asyncio.run(GitReader().run(repo, *args))            # the real reader
    status = run("status", *STATUS)                                          # NUL-separated
    assert (status.code, status.cut, status.stderr) == (0, False, "")        # a clean answer
    assert b" a.txt\x00" in status.stdout and b"? b.txt\x00" in status.stdout  # modified; untracked
    assert status.stdout.startswith(b"1 .M ")                                # an ordinary changed entry, unstaged
    diff = run("diff", "HEAD", "--", "a.txt")                                # the reference a file's lines meet
    assert diff.code == 0 and diff.stdout.endswith(b"@@ -1,2 +1,2 @@\n one\n-two\n+TWO\n")
    assert run("worktree list", "--porcelain").stdout.startswith(b"worktree " + repo.encode())  # two words


def test_a_non_zero_exit_is_a_result_as_written(repo, tmp_path):
    """Outside a repository, or with a ref that does not exist, git's code and message come back as a result.
    Would catch: «not a git repository» turned into an exception or an empty status."""
    plain = tmp_path / "plain"                                               # not a repository
    plain.mkdir()                                                            # made
    outside = asyncio.run(GitReader().run(str(plain), "status", *STATUS))    # git refuses
    assert outside.code == 128 and "not a git repository" in outside.stderr and outside.stdout == b""
    missing = asyncio.run(GitReader().run(repo, "rev-parse", "--verify", "made-up-ref"))  # no such ref
    assert missing.code != 0 and missing.code is not None                    # a result, not an error


def test_every_line_carries_the_base_options_and_its_folder(recorded, tmp_path):
    """`git <the base options> <subcommand> <args…>` in the folder given, with the two variables that keep it off the
    network; `run_at` gives the folder where git stops looking, `run` gives none.
    Would catch: a status that takes the index lock under a running session, one run in the wrong checkout, or a call
    that goes without what the others go with."""
    folder, record = recorded                                                # the stand-in's place
    names = ("GIT_NO_LAZY_FETCH", "GIT_ALLOW_PROTOCOL", "GIT_CEILING_DIRECTORIES")  # what a call is given
    standin(folder, "git", record=record, stdout="ok", env_names=names)      # answers anything
    asyncio.run(GitReader().run(str(tmp_path), "worktree list", "--porcelain"))  # two words
    asyncio.run(GitReader().run(str(tmp_path), "diff", "HEAD", "--", "a b.txt"))  # a path with a space
    asyncio.run(GitReader().run_at(str(tmp_path), "/made/up", "status"))     # one folder's own repository
    asyncio.run(GitReader().run_apart(str(tmp_path), "/made/up", "status"))  # and one that somebody else made
    options = ["--no-optional-locks", "-c", "core.fsmonitor=", "-c", "core.hooksPath=/dev/null",
               "-c", "safe.bareRepository=explicit"]                         # on every line, before the subcommand
    said = calls(record)                                                     # in order
    reads, apart = said.pop(3), said.pop(3)                                  # the last one: what goes along, and itself
    assert [(c["argv"], c["cwd"]) for c in said] == [
        ([*options, "worktree", "list", "--porcelain"], str(tmp_path)),
        ([*options, "diff", "HEAD", "--", "a b.txt"], str(tmp_path)), ([*options, "status"], str(tmp_path))]
    assert [tuple(c["env"][name] for name in names) for c in (*said, apart)] == [
        ("1", "", None), ("1", "", None), *[("1", "", "/made/up")] * 2]      # and with every call
    assert (reads["argv"], reads["cwd"]) == ([*git_module.THEIRS], "/")      # no folder's
    assert apart["argv"][:len(options) + 2] == [*options, *git_module.UNWRITTEN] and apart["argv"][-1] == "status"
    assert apart["cwd"] == str(tmp_path)                                     # there


@pytest.mark.parametrize("how", ["fails", "says too much"])
def test_nothing_of_the_persons_goes_along_when_git_does_not_say_all_of_it(how, recorded, tmp_path, monkeypatch):
    """Their settings cannot be read, or are longer than what is read of them: git is asked all the same, with none.
    Would catch: a list cut in the middle handed over, where the last word counts, or a folder that shows nothing."""
    folder, record = recorded                                                # the stand-in's place
    standin(folder, "git", record=record, stdout="core.eol\nlf\0", code=128 if how == "fails" else 0)  # answers anything
    monkeypatch.setattr(git_module, "MAX_BYTES", 5 if how == "says too much" else 99)  # a tiny bound for the test
    asyncio.run(GitReader().run_apart(str(tmp_path), "/made/up", "status"))  # asked
    reads, apart = calls(record)                                             # what goes along, and the line itself
    assert reads["argv"] == [*git_module.THEIRS]                             # read
    assert apart["argv"] == [*git_module.BASE_OPTIONS, *git_module.UNWRITTEN, "status"]  # and nothing more there


@pytest.mark.parametrize("which", ["real", "fake"])
def test_refused_lines_run_nothing(which, recorded, tmp_path):
    """Every subcommand outside the list, and a `--output` that would make a reading call write, is refused with
    `GitRefused` before a process starts, by both sides. Would catch: a commit or a write slipping through."""
    folder, record = recorded                                                # the stand-in's place
    standin(folder, "git", record=record)                                    # would record any call
    reader = GitReader() if which == "real" else FakeGitReader()             # either side
    for subcommand in REFUSED_SUBCOMMANDS:                                   # each refused subcommand
        with pytest.raises(GitRefused):                                      # refused
            asyncio.run(reader.run(str(tmp_path), subcommand))
        for other in (reader.run_at, reader.run_apart):                      # by the other two ways in too
            with pytest.raises(GitRefused):                                  # with no line that reads what goes along
                asyncio.run(other(str(tmp_path), "/", subcommand))
    for args in REFUSED_ARGS:                                                # each refused argument
        with pytest.raises(GitRefused):                                      # refused
            asyncio.run(reader.run(str(tmp_path), "diff", *args))
    assert calls(record) == [] and (which == "real" or reader.calls == [])   # nothing ran


def test_the_output_is_bounded_and_says_it_was_cut(repo, monkeypatch):
    """Past `MAX_BYTES` the rest is dropped and `cut` is True; git still ends on its own, with its own code.
    Would catch: an unbounded diff of a generated file filling the backend's memory."""
    monkeypatch.setattr(git_module, "MAX_BYTES", 10)                         # a tiny bound for the test
    diff = asyncio.run(GitReader().run(repo, "diff", "HEAD", "--", "a.txt"))  # longer than ten bytes
    assert (diff.code, diff.cut, diff.stdout) == (0, True, b"diff --git")    # the first ten bytes, cut


def test_a_hanging_git_is_killed_and_reaped(recorded, monkeypatch, tmp_path):
    """Past `TIMEOUT_S` the call ends with code None and the process is gone.
    Would catch: a status call on a huge checkout that blocks the refresh for ever."""
    folder, record = recorded                                                # the stand-in's place
    standin(folder, "git", record=record, sleep=60)                          # never answers in time
    monkeypatch.setattr(git_module, "TIMEOUT_S", 0.5)                        # a short deadline
    result = asyncio.run(GitReader().run(str(tmp_path), "status"))           # bounded
    assert result.code is None and gone(calls(record)[0]["pid"])             # timed out; reaped


def test_calls_at_once_never_pass_the_bound(recorded, monkeypatch, tmp_path):
    """Six calls started together run at most `CONCURRENCY` at a time.
    Would catch: one status per change event, all at once, on a busy checkout."""
    folder, record = recorded                                                # the stand-in's place
    marks = tmp_path / "marks.txt"                                           # start and end instants
    standin(folder, "git", record=record, sleep=0.3, start_mark=str(marks))  # each call lasts a while
    monkeypatch.setattr(git_module, "CONCURRENCY", 2)                        # a bound of two

    async def run():
        reader = GitReader()                                                 # one reader: one bound
        await asyncio.gather(*(reader.run(str(tmp_path), "status") for _ in range(6)))  # six at once

    asyncio.run(run())                                                       # all done
    events = sorted((float(t), kind) for kind, _, t in (line.split() for line in marks.read_text().splitlines()))
    running, most = 0, 0                                                     # calls running; the peak
    for _, kind in events:                                                   # in time order
        running += 1 if kind == "start" else -1                              # one more, or one less
        most = max(most, running)                                            # the peak
    assert len(events) == 12 and most <= 2                                   # six calls, never three at once


def test_no_git_or_no_folder_raises_the_system_error(recorded, tmp_path):
    """No `git` on the PATH, or a folder that is gone: the `OSError` that says so, never an empty result.
    Would catch: a missing git shown as «no changes»."""
    with pytest.raises(FileNotFoundError):                                   # no git
        asyncio.run(GitReader().run(str(tmp_path), "status"))
    folder, record = recorded                                                # now there is one
    standin(folder, "git", record=record)                                    # present
    with pytest.raises(FileNotFoundError):                                   # the folder is not
        asyncio.run(GitReader().run(str(tmp_path / "gone"), "status"))


def test_no_git_is_told_apart_from_a_folder_that_is_gone(recorded, tmp_path):
    """`GitMissing` for a machine without git and for nothing else: the page has one sentence for it.
    Would catch: «git is not installed» said of a folder that somebody removed, or the other way round."""
    with pytest.raises(GitMissing):                                          # no git
        asyncio.run(GitReader().run_at(str(tmp_path), "/", "status"))
    folder, record = recorded                                                # now there is one
    standin(folder, "git", record=record)                                    # present
    with pytest.raises(FileNotFoundError) as gone:                           # the folder is not
        asyncio.run(GitReader().run(str(tmp_path / "gone"), "status"))
    assert not isinstance(gone.value, GitMissing) and calls(record) == []    # another error; nothing was run


def test_fake_answers_from_its_table_and_records_the_folder():
    """Scripted calls answer as scripted; anything else is «not a git repository».
    Would catch: a test unable to play the no-repository note."""
    fake = FakeGitReader()                                                   # nothing scripted
    fake.answer("diff", "HEAD", "--", "a.txt", stdout=b"made-up diff")       # one call
    assert asyncio.run(fake.run("/p", "diff", "HEAD", "--", "a.txt")) == GitResult(0, b"made-up diff", "", False)
    assert asyncio.run(fake.run("/q", "status")) == NOT_A_REPOSITORY         # unscripted
    assert fake.calls == [("/p", "diff", ("HEAD", "--", "a.txt")), ("/q", "status", ())]


@pytest.mark.parametrize("said, home", [
    ({"HOME": "/home/made-up"}, "/home/made-up"), ({}, "share/home"),        # wherever it is set; the home share
    ({"HOMEPATH": "/away"}, "/made/up"), ({"HOMEPATH": ""}, "/made/up"),     # one out of reach; half of one: the profile
    ({"HOMEPATH": "", "USERPROFILE": ""}, "")])                              # nothing at all
def test_the_persons_home_is_looked_for_as_git_looks(said, home, tmp_path):
    # Catches: an ignore file of the person's that git finds, and that is not found for a folder of somebody else's.
    (tmp_path / "share/home").mkdir(parents=True)                            # a home share that is there
    third = {"HOMEDRIVE": str(tmp_path / "share"), "HOMEPATH": "/home", "USERPROFILE": "/made/up"}  # as that host sets them
    assert git_module._home({**third, **said}) == (f"{tmp_path.as_posix()}/{home}" if home.startswith("share") else home)

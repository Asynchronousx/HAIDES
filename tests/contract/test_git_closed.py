"""What `adapters.git_reader` takes out of a repository's hands on every call, whatever the folder: each option and each
variable on its own, seen to matter (without it the made-up program is started) and seen to close (with it, it is not).
Everything is made with the real git in the test's own folder; the program writes one word there (`made_repos.Trap`). It
holds on every host, with the way `adapters/hosted` starts a program there."""
import asyncio                                                               # the reader's coroutines
import os                                                                    # what the hooks' folder is

import pytest                                                                # parametrised cases

from ade.adapters import git_reader, hosted                                  # its options, changed per test; this host's run
from ade.adapters.git_reader import GitReader                                # under test
from tests.contract import made_repos as made                                # the made-up repositories

STATUS = ("status", "--porcelain=v2", "-z", "--untracked-files=all")         # the app's two lines
DIFF = ("diff", "--numstat", "-z", "--no-ext-diff", "--no-textconv", "HEAD", "--")
OPTIONS = [                                                                  # (the option, since when git knows it)
    ("core.fsmonitor=", (2, 16)), (f"core.hooksPath={git_reader.NOWHERE}", (2, 9)),
    ("safe.bareRepository=explicit", (2, 38))]                               # git's release notes 2.38.0
VARIABLES = [("GIT_NO_LAZY_FETCH", (2, 45)), ("GIT_ALLOW_PROTOCOL", (2, 5))]  # git's release notes 2.45.0
KNOWN = made.version()                                                       # the git of this machine


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """An ordinary repository, and a trap for it; the person's settings kept out."""
    made.alone(monkeypatch, tmp_path)                                        # two empty files instead
    return made.plain(tmp_path / "folder"), made.Trap(tmp_path)              # nothing set yet


def without(monkeypatch, option):
    """The reader's options with `option` taken out, the `-c` before it too."""
    options = list(git_reader.BASE_OPTIONS)                                  # as every call has them
    at = options.index(option)                                               # it is one of them
    monkeypatch.setattr(git_reader, "BASE_OPTIONS", tuple(options[:at - 1] + options[at + 1:]))  # the others stay


def asked(folder, *line):
    """The app's reader, asked `line` in `folder`."""
    return asyncio.run(GitReader(hosted.run()).run(made.form(folder), *line))  # one call


@pytest.mark.parametrize("option", [option for option, since in OPTIONS if KNOWN >= since])
def test_each_option_closes_what_it_is_there_for(option, repo, monkeypatch):
    """A repository that names a program in the one way this option closes: without it the program is started by one of
    the app's two lines, all the others in place; with it, by neither."""
    # Catches: an option misspelled, dropped, or given in a place where git does not read it.
    folder, trap = repo                                                      # nothing set yet
    if option.startswith("core.fsmonitor"):                                  # its file monitor
        made.monitored(folder / ".git", trap)                                # named in its settings
    elif option.startswith("core.hooksPath"):                                # its hooks
        made.hooked(folder / ".git", trap)                                   # files of its git directory
    else:                                                                    # a repository with no `.git`
        folder = made.hidden(folder, trap)                                   # an ordinary folder's content
    with monkeypatch.context() as opened:                                    # the option taken out
        without(opened, option)                                              # this one alone
        asked(folder, *STATUS), asked(folder, *DIFF)                         # as the app asks
        assert trap.sprung(), f"nothing to close: the program did not run without {option}"  # the test is live
    seen = folder / ("README.md" if option.startswith("safe.") else "c.txt")  # a file git noted the time of by now
    os.utime(seen, (2, 2))                                                   # looked at anew
    asked(folder, *STATUS), asked(folder, *DIFF)                             # with every option
    assert not trap.sprung()                                                 # nothing was started


def test_hooks_are_looked_for_where_nothing_can_be():
    """A whole path, there on this host, that is no folder."""
    # Catches: `/dev/null` given to git on a host where that is a folder which anybody may make.
    assert os.path.isabs(git_reader.NOWHERE) and os.path.exists(git_reader.NOWHERE)  # one place, whatever the folder
    assert not os.path.isdir(git_reader.NOWHERE)                             # and nothing under it
def test_no_option_is_itself_a_program(repo, tmp_path, monkeypatch):
    """What stands on every line is a value to each git. Before 2.36 any word given for the monitor was a command, `false`
    too: git looked for a program of that name."""
    # Catches: a value that a newer git reads as «no» and an older one starts.
    folder, trap = repo                                                      # an ordinary one
    for word in {option.split("=")[1] for option, _ in OPTIONS} - {"", git_reader.NOWHERE} | {"false"}:  # each value, and that
        trap.script(tmp_path / "first" / word)                               # a program of its name
    monkeypatch.setenv("PATH", f"{tmp_path / 'first'}{os.pathsep}{os.environ['PATH']}")  # found before any other
    asked(folder, *STATUS), asked(folder, *DIFF)                             # as the app asks
    assert not trap.sprung()                                                 # not started


@pytest.mark.parametrize("variable", [name for name, since in VARIABLES if KNOWN >= since])
@pytest.mark.parametrize("line, lost", [(STATUS, "HEAD^{tree}"), (DIFF, "HEAD:a.txt")], ids=["status", "diff"])
def test_each_variable_keeps_git_off_a_fetch(variable, line, lost, repo, monkeypatch):
    """A repository that lacks an object and says who has it: with neither variable git starts the program named for
    asking; with this one alone it does not."""
    # Catches: a variable that git does not know under this name, or that stands only because the other one does.
    folder, trap = repo                                                      # an ordinary one
    made.lacking(folder, trap, lost)                                         # one object short
    monkeypatch.setattr(git_reader, "ALONE", {})                             # neither
    asked(folder, *line)                                                     # as the app asks
    assert trap.sprung()                                                     # started: there is something to close
    monkeypatch.setattr(git_reader, "ALONE", {variable: "" if variable == "GIT_ALLOW_PROTOCOL" else "1"})  # this one
    asked(folder, *line)                                                     # the same line
    assert not trap.sprung()                                                 # nothing was started


def test_the_two_variables_are_the_readers_own(repo, monkeypatch):
    """Both are given with every call, over what the app was started with, and the rest of the environment is."""
    # Catches: a call with an environment of its own (no PATH, no HOME), or one where the person's variable wins.
    folder, trap = repo                                                      # an ordinary one
    made.lacking(folder, trap, "HEAD^{tree}")                                # one object short
    monkeypatch.setenv("GIT_NO_LAZY_FETCH", "0"), monkeypatch.setenv("GIT_ALLOW_PROTOCOL", "file:ssh")  # both open
    given = []                                                               # what the run was started with

    async def run(argv, cwd, env, timeout_s, max_bytes):
        """The host's own run, looked at."""
        given.append(env)                                                    # its environment
        return await hosted.run()(argv, cwd, env, timeout_s, max_bytes)      # as it is

    asyncio.run(GitReader(run).run(made.form(folder), *STATUS))              # as the app asks
    assert not trap.sprung()                                                 # nothing was started
    assert (given[0]["GIT_NO_LAZY_FETCH"], given[0]["GIT_ALLOW_PROTOCOL"]) == ("1", "")  # ours
    assert given[0]["GIT_CONFIG_GLOBAL"].endswith("empty.conf") and "PATH" in given[0]  # and what was inherited


WHERE = ("rev-parse", "--show-toplevel", "--absolute-git-dir", "--git-common-dir", "HEAD")  # what answers
POINTED = [                                                                  # (what is said of another one, since when)
    ("GIT_DIR", "{}/.git", (1, 5)), ("GIT_WORK_TREE", "{}", (1, 5)), ("GIT_INDEX_FILE", "{}/.git/index", (1, 5)),
    ("GIT_COMMON_DIR", "{}/.git", (2, 5)), ("GIT_OBJECT_DIRECTORY", "{}/.git/objects", (1, 5)),
    ("GIT_ALTERNATE_OBJECT_DIRECTORIES", "{}/.git/objects", (1, 5)),         # git's release notes 2.5.0, 2.54.0
    ("GIT_REFERENCE_BACKEND", "files://{}/.git", (2, 54))]


@pytest.fixture
def two(repo, tmp_path):
    """An ordinary repository that lacks a file's text, and another one that has it, beside one commit more."""
    folder, other = repo[0], made.plain(tmp_path / "other")                  # both ordinary
    name = made.git(folder, "rev-parse", "HEAD:a.txt")                       # the same in both
    made.dropped(folder / ".git" / "objects" / name[:2] / name[2:])          # not in the first any more
    made.git(other, "add", "b.txt"), made.git(other, "commit", "-q", "-m", "one more")  # what the first has not
    return folder, other                                                     # nothing leads from one to the other


@pytest.mark.parametrize("name, value", [(name, value) for name, value, since in POINTED if KNOWN >= since])
def test_the_folder_says_which_repository_answers_never_the_environment(name, value, two, monkeypatch):
    """The app started with a variable that points at another repository, as from one of its hooks. Handed on, it would
    change what git answers; the reader's answers are those of the folder, as without it."""
    # Catches: one of them inherited, so that every session's changes are those of one repository, or none.
    folder, other = two                                                      # asked in the first
    answers = lambda: [(ran.code, ran.stdout) for ran in (asked(folder, *line) for line in (WHERE, STATUS, DIFF))]
    truth = answers()                                                        # without it
    monkeypatch.setenv(name, value.format(made.form(other)))                 # the app has it
    with monkeypatch.context() as open_:                                     # as if nothing were held back
        open_.setattr(git_reader, "POINTING", frozenset())                   # nothing is
        assert answers() != truth                                            # it matters
    assert answers() == truth                                                # this folder's


def test_what_git_calls_local_to_a_repository_is_held_back(repo):
    """The git of this machine names them itself; the two that hold settings are the person's and stay."""
    # Catches: a variable that a later git brings, handed on.
    assert {*made.git(repo[0], "rev-parse", "--local-env-vars").split()} - git_reader.POINTING == {
        "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT"}                         # as git does it (`sanitize_repo_env`)


@pytest.mark.parametrize("how", ["the file", "the variables", "the line"])
def test_a_persons_settings_are_followed_and_never_say_where_a_repository_is(how, two, tmp_path, monkeypatch):
    """Settings of the person's file, and of the environment in its two forms: one that names what is not to be shown is
    followed; what they say of a place for the files decides nothing."""
    # Catches: settings given through the environment dropped with the rest, or a repository looked for where they say.
    folder, other = two                                                      # asked in the first
    where = asked(folder, *WHERE)                                            # without them
    said = {"core.worktree": made.form(other), "core.bare": "true", "safe.bareRepository": "all",  # of a place
            "core.excludesFile": made.form(tmp_path / "ignored")}            # and of what is not to be shown
    made.put(tmp_path / "ignored", "b.txt\n")                                # the file that is new
    if how == "the file":                                                    # the person's own
        for key, value in said.items():                                      # each
            made.git(folder, "config", "--file", str(tmp_path / "empty.conf"), key, value)  # in it
    elif how == "the variables":                                             # as a container's set-up gives them
        monkeypatch.setenv("GIT_CONFIG_COUNT", str(len(said)))               # so many
        for number, (key, value) in enumerate(said.items()):                 # each
            monkeypatch.setenv(f"GIT_CONFIG_KEY_{number}", key), monkeypatch.setenv(f"GIT_CONFIG_VALUE_{number}", value)
    else:                                                                    # as `git -c` hands them on
        monkeypatch.setenv("GIT_CONFIG_PARAMETERS", " ".join(f"'{key}'='{value}'" for key, value in said.items()))
    assert asked(folder, *WHERE) == where                                    # the same repository
    shown = asked(folder, *STATUS)                                           # its changes
    assert shown.code == 0 and b"a.txt" in shown.stdout and b"b.txt" not in shown.stdout  # without what they leave out


def test_a_folder_asked_as_a_top_never_answers_for_one_above_it(tmp_path, monkeypatch):
    """`run_at`: git answers for the repository of the folder itself. Where there is none to its mind (a `.git` that is
    no git directory) it says so, and what a repository above it names is not started, as it is by `run`."""
    # Catches: git going on upwards to a repository whose settings nobody looked at.
    made.alone(monkeypatch, tmp_path)                                        # the person's settings kept out
    outer, trap = made.plain(tmp_path / "outer"), made.Trap(tmp_path)        # the one above
    made.filtered(outer / ".git", trap)                                      # with a program of its own
    inner = outer / "inner"                                                  # a folder of it
    (inner / ".git" / "objects").mkdir(parents=True)                         # half a git directory
    os.utime(outer / "a.txt", (1, 1))                                        # looked at by whoever asks
    upwards = asked(inner, *STATUS)                                          # `run`: git looks above
    assert upwards.code == 0 and trap.sprung()                               # and answers for the outer one
    os.utime(outer / "a.txt", (2, 2))                                        # looked at anew
    reader = GitReader(hosted.run())                                         # as the app has it
    here = asyncio.run(reader.run_at(made.form(inner), made.form(outer), *STATUS))  # this folder alone
    assert here.code == 128 and "not a git repository" in here.stderr and not trap.sprung()  # none, said
    one = made.plain(tmp_path / "one")                                       # a real top
    top = asyncio.run(reader.run_at(made.form(one), made.form(tmp_path), *STATUS))  # and none above it
    assert top.code == 0 and b" a.txt\x00" in top.stdout                     # answers as ever

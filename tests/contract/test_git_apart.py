"""What a person set up for all their repositories, in a folder that somebody else made: nothing of it is started on the
folder's files, and nothing is written there. What says which files count as changed holds all the same. With the real
git, on made-up repositories (`tests/contract/made_repos.py`), through the one module that has git run. It holds on every
host, over the disk and the git that `adapters/hosted` gives there."""
import asyncio                                                               # the use cases are async
import os                                                                    # a file's time

import pytest                                                                # parametrised cases

from ade.adapters import git_reader, hosted                                  # what every call is given; each host's halves
from ade.adapters.git_place import GitPlaces                                 # which repository a folder is of
from ade.adapters.git_reader import GitReader                                # the real git
from ade.usecases._asked import Asked                                        # under test, with the reader
from ade.usecases._checkout import _LOCATE                                   # the app's own lines
from ade.usecases._file_lines import DIFF                                    # the same
from ade.usecases.changes import _NUMSTAT, _STATUS                           # the same
from tests.contract import made_repos as made                                # the made-up repositories
from tests.contract.made_repos import form                                   # a path as the app has it
from tests.contract.real_rig import A, RealRig                               # the whole backend over them
from tests.contract.set_up import MORE, PROGRAMS, TARGETS, Person, asking    # who set everything up; who asks for it

LINES = (_LOCATE, _STATUS, _NUMSTAT, (*DIFF, "a.txt"), (*DIFF, "c.txt"))     # everything asked in a folder picked in Files
FILTERS = {"filter.x.clean", "filter.y.process", MORE}                       # what a look starts, as in a terminal


@pytest.fixture
def base(tmp_path, monkeypatch):
    """The test's folder, its links followed, with the session's own repository in it; no person's settings yet."""
    made.alone(monkeypatch, tmp_path)                                        # two empty files instead
    made.plain(tmp_path.resolve() / "home")                                  # where the session runs
    return tmp_path.resolve()                                                # as git prints paths


def reader(calls=None) -> GitReader:
    """This host's git; each line that it runs, with its environment, is kept in `calls`."""
    async def run(argv, cwd, env, *bounds):
        """The host's own run, looked at."""
        if calls is not None:                                                # a test looks on
            calls.append((argv, env))                                        # in order
        return await hosted.run()(argv, cwd, env, *bounds)                   # as it is
    return GitReader(run, hosted.git_program())                              # as the launcher joins them


def looked(folder, home, *lines, git=None):
    """What git says to `lines` in `folder`, for a session that runs in `home`."""
    async def body():
        asked = Asked(git or reader(), GitPlaces(hosted.fs()))               # as the app puts them together
        asked.use_host(hosted.name)                                          # whose paths these are
        return [await asked.run(form(folder), form(home), *line) for line in lines]  # one after the other
    return asyncio.run(body())


def shown(folder, home):
    """The files that `git status` lists there."""
    said = looked(folder, home, _STATUS)[0]                                  # the app's own line
    assert said.code == 0, said.stderr                                       # it answered
    records = [one for one in said.stdout.decode().split("\0") if one and one[0] != "#"]  # one a file
    return {one.split(" ", 1 if one[0] == "?" else 8)[-1] for one in records}  # by its name


def state(folder):
    """Everything below a folder: each name with its size, its time and which file it is."""
    return {str(path.relative_to(folder)): (one := path.lstat()) and (one.st_size, one.st_mtime_ns, one.st_ino)
            for path in folder.rglob("*")}                                   # git's own files too


@pytest.mark.parametrize("own", [True, False], ids=["the session's own folder", "a folder beside it"])
def test_a_persons_programs_run_in_their_own_folder_and_in_nobody_elses(own, base, monkeypatch):
    """A person who set up a program for everything there is one for, and files that ask for them by name. In the folder of
    the session git runs them as it does in a terminal; in another one, picked in Files, the app starts none."""
    # Catches: a setting of the person's that reaches a folder somebody else made; the session's own folder losing them.
    async def body():
        folder = asking(base / "it")                                         # what the files ask for
        person = Person(base, base / "empty.conf")                           # who has it all
        rig = RealRig(monkeypatch, base, folder if own else base / "home")   # the backend
        rig.read(folder / "a.txt")                                           # the session read there
        await rig.start(), await rig.rows()                                  # selected; the switch, opened
        by_itself = person.started() - {*TARGETS}                            # a trace is of every run, whatever its folder
        diff = rig.hub.state()["panels"]["diff"] if own else await rig.looked_at(form(folder))  # and picked
        assert by_itself >= FILTERS if own else by_itself <= {"hook.x.command"}  # the last: told of the own folder's index
        assert own or person.started().isdisjoint({*PROGRAMS, MORE} - {"hook.x.command"})  # none of them, there
        assert {"a.txt", "b.txt"} <= {entry["path"] for entry in (*diff["first"], *diff["second"])}  # its changes
        assert rig.notes(diff) == []                                         # with nothing to say
    asyncio.run(body())


def test_every_line_in_somebody_elses_folder_starts_nothing_and_writes_nothing(base):
    """The app's own lines there, one by one: no program, no trace of git's own in the person's file, and the folder is as
    it was, though some of its files have another time than git noted. A look as the session's own folder is looked at
    does all three."""
    # Catches: a line that goes there with the person's settings; the index written anew by `diff`.
    folder, git = asking(base / "it"), reader()                              # what the files ask for; one reader
    looked(folder, base / "home", _LOCATE, git=git)                          # what goes along is read by now
    person = Person(base, base / "empty.conf")                               # who has it all
    before = state(folder)                                                   # as it is
    answers = looked(folder, base / "home", *LINES, git=git)                 # as the app asks
    assert person.started() == set() and state(folder) == before             # nothing at all
    assert [ran.code for ran in answers] == [0] * len(LINES)                 # and each was answered
    for line in LINES:                                                       # the same ones
        asyncio.run(git.run_at(form(folder), form(base), *line))             # as the person set git up
    assert person.started() >= FILTERS | {"trace2.eventTarget"} and state(folder) != before  # there was something to see


def test_what_goes_along_is_read_once_in_no_repository_and_again_after_a_while(base, monkeypatch):
    """One line of its own reads it, before the first call and not before each; not from the repository in which the app
    was started; and again when it is `CARRIED_FOR_S` old."""
    # Catches: a second git for every call; a setting changed that never counts; the settings of a repository taken for
    # the person's.
    folder, calls = made.plain(base / "it"), []                              # an ordinary repository; every line
    git = reader(calls)                                                      # one reader
    made.setting(base / "home" / ".git", "[core]\n\texcludesFile = /made/up\n")  # one of a repository's own
    monkeypatch.chdir(base / "home"), monkeypatch.setenv("GIT_DIR", str(base / "home" / ".git"))  # started there
    looked(folder, base / "home", *LINES, git=git)                           # everything asked there
    reads = [line for line, _ in calls if line[1:] == git_reader.THEIRS]     # the line of its own
    assert len(reads) == 1 and calls[0][0] is reads[0]                       # the first one, and no other
    assert not [line for line, _ in calls if "/made/up" in " ".join(line)]   # nothing of the repository's
    monkeypatch.setattr(git_reader, "CARRIED_FOR_S", 0.0)                    # a while later
    looked(folder, base / "home", _LOCATE, git=git)                          # one more
    assert calls[-2][0][1:] == git_reader.THEIRS                             # read again


@pytest.mark.parametrize("how", ["named from the home", "git's own", "git's own, in another folder", "by the environment"])
def test_what_a_person_never_wants_to_see_stays_out(how, base, monkeypatch):
    """A file left out of every repository: by an ignore file that the settings name, by the one git takes when they name
    none, or by settings that the app was started with."""
    # Catches: every editor's leavings shown as new files in a folder beside the session's.
    folder, person = made.plain(base / "it"), base / "person"                # an ordinary repository; the home
    assert "b.txt" in shown(folder, base / "home")                           # new, and listed
    own = {"git's own": person / ".config", "git's own, in another folder": base / "x"}  # it is in a folder named `git`
    ignored = own[how] / "git" / "ignore" if how in own else person / "never"  # where the ignore file is
    ignored.parent.mkdir(parents=True), made.put(ignored, "b.txt\n")         # what it says
    if how == "named from the home":                                         # as most write it
        made.setting(base, "[core]\n\texcludesFile = ~/never\n", "empty.conf")
    elif how == "git's own, in another folder":                              # as the desktop's rules allow
        monkeypatch.setenv("XDG_CONFIG_HOME", str(base / "x"))
    elif how == "by the environment":                                        # as a container's set-up does
        for name, value in (("COUNT", "1"), ("KEY_0", "core.excludesFile"), ("VALUE_0", str(ignored))):
            monkeypatch.setenv(f"GIT_CONFIG_{name}", value)
    assert shown(folder, base / "home") == {"a.txt"}                         # not any more


def test_line_ends_count_as_the_machine_says(base, monkeypatch):
    """A file that git wrote with the line ends of the system, as it was installed to: it is not shown as changed, though
    git keeps it with the other ones and has to read it again."""
    # Catches: every text file of a folder beside the session's shown as changed on the third host.
    folder = made.plain(base / "it")                                         # kept with one kind of line ends
    (folder / "c.txt").unlink(), made.git(folder, "-c", "core.autocrlf=true", "checkout", "c.txt")  # written: the other
    assert (folder / "c.txt").read_bytes() == b"same\r\n"                    # as it lies there
    os.utime(folder / "c.txt", (1, 1))                                       # read again by whoever looks
    assert shown(folder, base / "home") == {"a.txt", "b.txt", "c.txt"}       # for a git that was not installed so
    made.put(base / "machine.conf", "[core]\n\tautocrlf = true\n")           # what the installer writes
    monkeypatch.setenv("GIT_CONFIG_SYSTEM", str(base / "machine.conf"))      # for everybody who works there
    assert shown(folder, base / "home") == {"a.txt", "b.txt"}                # the two changes of `made.plain`


def test_a_file_that_a_filter_of_the_persons_keeps_is_compared_as_it_lies(base):
    """A file that a filter of the person's writes otherwise than git keeps it (large files, notebooks), in a clone made
    within one second: git reads it again, with no filter, and shows it as changed. Once somebody's git has looked there,
    the time tells that nothing changed."""
    # Catches: the documents saying another thing than the app does, one way or the other.
    made.setting(base, "[filter \"mine\"]\n\tclean = tr a-z A-Z\n\tsmudge = tr A-Z a-z\n", "empty.conf")  # the person's
    folder, index = made.plain(base / "it"), base / "it" / ".git" / "index"  # an ordinary repository
    made.put(folder / ".gitattributes", "c.txt filter=mine\n")               # one file passes through it
    made.git(folder, "add", "-A"), made.git(folder, "commit", "-q", "-m", "made-up")  # kept in capitals
    (folder / "c.txt").unlink(), made.git(folder, "checkout", "c.txt")       # written anew, as a clone writes it
    assert made.git(folder, "show", "HEAD:c.txt") == "SAME" and (folder / "c.txt").read_text() == "same\n"  # both ways
    os.utime(folder / "c.txt", (1000, 1000)), made.git(folder, "update-index", "--refresh")  # at some second
    os.utime(index, (1000, 1000))                                            # and the index in the same one
    assert shown(folder, base / "home") == {"c.txt"}                         # it might have changed since
    made.git(folder, "status")                                               # git, as in a terminal: it writes the index
    assert shown(folder, base / "home") == set()                             # later than the file


def test_a_folder_of_another_account_is_asked_where_the_person_said_so(base, monkeypatch):
    """A folder that is not this account's: git refuses it, unless the person listed it, here from their home. Some gits
    before 2.38 take that list from a file alone and nothing else: there it is refused still, in git's words."""
    # Catches: a shared folder that the person vouched for closed all the same; one that nobody did opened.
    folder, other = made.plain(base / "person" / "it"), "GIT_TEST_ASSUME_DIFFERENT_OWNER"  # git's own way to try it
    monkeypatch.setenv(other, "1"), monkeypatch.setattr(git_reader, "ALONE", {**git_reader.ALONE, other: "1"})
    said = looked(folder, base / "home", _STATUS)[0]                         # nobody listed it
    assert said.code == 128 and "dubious ownership" in said.stderr           # refused
    made.setting(base, "[safe]\n\tdirectory = ~/it\n", "empty.conf")         # listed
    here = made.tried(folder, "-c", f"safe.directory={form(folder)}", "status").returncode  # what this git makes of it
    assert looked(folder, base / "home", _STATUS)[0].code == here            # the same
    assert here == 0 or made.version() < (2, 38)                             # answered, by every git since


def test_no_variable_of_gits_goes_along_but_the_place_of_its_programs(base, monkeypatch):
    """What the app was started with: none of git's variables reaches a folder that somebody else made, whatever it is
    for; everything else does."""
    # Catches: a list of what is held back that a later git's variable is not on.
    folder, calls = made.plain(base / "it"), []                              # an ordinary repository; every call
    git = reader(calls)                                                      # one reader
    looked(folder, base / "home", _LOCATE, git=git)                          # what goes along is read by now
    programs = made.git(folder, "--exec-path")                               # where they are
    monkeypatch.setenv("GIT_EXEC_PATH", programs), monkeypatch.setenv("MADE_UP", "one")  # both stay
    for name in ("EXTERNAL_DIFF", "SSH_COMMAND", "ASKPASS", "PAGER", "EDITOR", "TRACE", "MADE_UP"):  # programs, a file,
        monkeypatch.setenv(f"GIT_{name}", str(base / "made-up"))             # one that nobody knows yet
    looked(folder, base / "home", *LINES, git=git)                           # everything asked there
    given = calls[-1][1]                                                     # what the last one was given
    there = {name: value for name, value in given.items() if name.startswith("GIT_")}  # git's own
    assert there == {"GIT_EXEC_PATH": programs, "GIT_CEILING_DIRECTORIES": form(base), "GIT_NO_LAZY_FETCH": "1",
                     "GIT_ALLOW_PROTOCOL": "", "GIT_CONFIG_NOSYSTEM": "1", "GIT_ATTR_NOSYSTEM": "1",
                     "GIT_CONFIG_GLOBAL": git_reader.NO_PLACE, "GIT_CONFIG_SYSTEM": git_reader.NO_PLACE}  # ours alone
    assert (given["HOME"], given["XDG_CONFIG_HOME"]) == (git_reader.NO_PLACE,) * 2 and given["MADE_UP"] == "one"
    assert not (base / "made-up").exists()                                   # no trace was written

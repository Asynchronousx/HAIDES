"""What the app has git do, pinned: the subcommands, what stands on every call of one, and what is held back from a
folder that somebody else made. The list of harmless settings (`ade.model.git_settings`) rests on the first two: a folder
may name a program for an occasion that never comes here, and git may be run in it all the same. A feature that brings
such an occasion fails here first, and is told why. Nothing is run: the lines are looked at."""
import asyncio                                                               # the reader is async
import os                                                                    # what is there

import pytest                                                                # parametrised cases

from ade.adapters import _process, git_reader                                # what runs a program; pinned here
from ade.adapters.git_reader import NO_PLACE                                 # a path that is never there
from ade.model.git_settings import CARRIED                                   # pinned as well
from ade.usecases._asked import UNOPENED                                     # pinned as well

SUBCOMMANDS = {"status", "diff", "show", "rev-parse", "merge-base", "worktree list"}  # each reads this disk, no more
OPTIONS = ("--no-optional-locks", "-c", "core.fsmonitor=", "-c", f"core.hooksPath={git_reader.NOWHERE}",
           "-c", "safe.bareRepository=explicit")                             # what every line begins with
GIVEN = {"GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": ""}                 # and what every environment says
UNWRITTEN = ("-c", "diff.autoRefreshIndex=false")                            # and what follows in somebody else's folder
HELD_BACK = {"GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_IMPLICIT_WORK_TREE",
             "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES", "GIT_SHALLOW_FILE", "GIT_GRAFT_FILE",
             "GIT_NO_REPLACE_OBJECTS", "GIT_REPLACE_REF_BASE", "GIT_CONFIG", "GIT_INTERNAL_SUPER_PREFIX",
             "GIT_REFERENCE_BACKEND"}                                        # and what none says
WHY = ("a folder counts as harmless although its settings name a program in `submodule.<name>.update`, "
       "`gc.recentObjectsHook`, `credential.helper` or `core.sshCommand`, since no subcommand of today reads these, or in "
       "`core.hooksPath` or `core.fsmonitor`, since every call gives both a value of its own. With what changed here one of "
       "them may be started. Show what the new line starts (tests/contract/test_git_idle.py), take each setting that it "
       "reads off the list (ade/model/git_settings.py), and only then change this test")  # said when one fails
APART = {"HOME": NO_PLACE, "XDG_CONFIG_HOME": NO_PLACE, "GIT_CONFIG_NOSYSTEM": "1", "GIT_ATTR_NOSYSTEM": "1",
         "GIT_CONFIG_GLOBAL": NO_PLACE, "GIT_CONFIG_SYSTEM": NO_PLACE}         # and what one says in somebody else's folder
ALONG = ("core.excludesfile", "core.autocrlf", "core.eol", "core.symlinks", "core.checkstat", "core.trustctime",
         "core.precomposeunicode", "core.longpaths", "safe.directory")       # what of the person's goes there
THEIRS = ("a program that a person set up for all their repositories is not for the files of a folder that somebody else "
          "made, which ask for it by name and lead it where they like. Whatever goes along there "
          "(`model/git_settings.CARRIED`) may say which files count as changed and nothing else: by git's manual it names "
          "no program. `tests/contract/test_git_apart.py` shows what each program would do")  # the same, of the person's
WHOSE = ("a variable that says where a repository is would have one repository answer for every folder: "
         "`git_reader.POINTING` holds it back")                              # the same, of what is held back
INSIDE = ("a submodule has settings of its own, at which nobody looked: whatever has git start another git in one needs the "
          "option that keeps it out (`usecases/_asked.UNOPENED`)")           # the same, of submodules


def test_git_is_run_with_these_subcommands_alone():
    # Catches: a feature that has git write, or talk to a server (`commit`, `fetch`, `gc`, `submodule update`).
    assert {*git_reader.ALLOWED} == SUBCOMMANDS, WHY


def lines_of(monkeypatch, *ways) -> "list[tuple]":
    """Each line that would be run, with its environment, when one reader is asked in each of these `ways`."""
    lines = []                                                               # in order

    async def run(argv, _cwd, env, *_bounds):
        """Looked at, not run."""
        lines.append((argv, env))                                            # one more
        return _process.Ran(0, b"", b"", False)                              # it printed nothing

    async def each(reader):
        """One after the other."""
        for way in ways:                                                     # each a call on the reader
            await way(reader)

    monkeypatch.setattr(_process, "run", run)                                # no program is started
    asyncio.run(each(git_reader.GitReader()))                                # asked
    return lines                                                             # all of them


@pytest.mark.parametrize("subcommand", git_reader.ALLOWED)
def test_the_same_stands_on_every_call(subcommand, monkeypatch):
    # Catches: a guard that is dropped, changed, or given to some calls and not to others.
    for name in HELD_BACK:                                                   # the app was started with each
        monkeypatch.setenv(name, "made-up")                                  # whatever it says
    at = ("/made/up", "/made", subcommand)                                   # a folder, and where git looks no further
    lines = lines_of(monkeypatch, lambda git: git.run("/made/up", subcommand), lambda git: git.run_at(*at),
                     lambda git: git.run_apart(*at))                         # the three ways to ask
    assert len(lines) == 4 and lines.pop(2)[0][1] == "config"                # one line more, before the last: below
    for argv, env in lines:                                                  # each that asks a folder
        assert argv[:1 + len(OPTIONS)] == ("git", *OPTIONS), WHY
        assert {name: env.get(name) for name in GIVEN} == GIVEN, WHY
        assert not HELD_BACK & env.keys(), WHOSE


def test_nothing_of_the_persons_goes_into_somebody_elses_folder_but_a_short_list(monkeypatch):
    # Catches: one of the ways to a person's settings left open (each is for another git); a setting more that goes along,
    # for a feature that needs it; a line that reads more than the person's, or does more than read.
    monkeypatch.setenv("GIT_MADE_UP", "one"), monkeypatch.setenv("GIT_EXEC_PATH", "/made/up")  # the app has both
    (read, there), (argv, env) = lines_of(monkeypatch, lambda git: git.run_apart("/made/up", "/made", "status"))
    assert read[:4] == ("git", "config", "--null", "--get-regexp") and len(read) == 5, THEIRS  # it reads, no more
    assert there["GIT_DIR"] == NO_PLACE, WHOSE                               # in no repository
    assert not os.path.lexists(NO_PLACE) and os.path.isabs(NO_PLACE)         # which is nowhere, on every host
    assert CARRIED == ALONG and all(key.replace(".", "\\.") in read[4] for key in ALONG), THEIRS  # these, by name
    assert {name: env.get(name) for name in APART} == APART, THEIRS          # nothing is found
    assert "GIT_MADE_UP" not in env and env["GIT_EXEC_PATH"] == "/made/up", THEIRS  # nor handed on
    assert argv[1 + len(OPTIONS):][:2] == UNWRITTEN, "`diff` writes the index of a folder it only looks at without this"


def test_git_is_kept_out_of_the_submodules_of_another_folder():
    # Catches: an option that is dropped, or a subcommand that looks into submodules and stands in no row.
    unseen, undrawn = "--ignore-submodules=dirty", "--submodule=short"       # whether one has changes; what they are
    assert UNOPENED == {"status": (unseen,), "diff": (unseen, undrawn), "show": (unseen, undrawn)}, INSIDE

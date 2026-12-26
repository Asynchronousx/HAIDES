"""`usecases/folders.folders_matching` and its delegation `Sessions.folders_matching`: the use case reads what the rule
(`model.complete`) asks for and hands back one answer the page writes from. Over the fake disk; expected values are
written out here, never produced by the code under test.
"""
import asyncio                                                               # the use case is async
import errno                                                                 # a refused read, as the system says it

import pytest                                                                # the table's lines

from ade.model.used import UsedFolder                                        # a folder sessions run in
from ade.usecases.folders import folders_matching                            # under test
from tests.fakes.fs_reader import FakeFsReader                               # a disk in memory
from tests.fakes.scenes.field import DISK as FIELD_DISK, FILE as FIELD_FILE  # the scene `field`'s home
from tests.unit.model.test_complete_shell import TABLE, USED                 # the task's table; its used folders
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

HOME = "/home/user"                                                          # the made-up home


class Reading(FakeFsReader):
    """The fake disk, every `list_folders` recorded; a path in `refused` is refused as the system refuses it."""

    def __init__(self, root: str):
        super().__init__(root)                                               # the disk
        self.asked: list[str] = []                                           # each directory listed
        self.refused: set[str] = set()                                       # refused reads

    async def list_folders(self, path: str) -> list[str]:
        """Recorded, then listed (or refused)."""
        self.asked.append(path)                                              # which directory
        if path.rstrip("/") in self.refused:                                 # not permitted
            raise PermissionError(errno.EACCES, "Permission denied", path)   # its number, words and absolute path
        return await super().list_folders(path)                              # the fake's answer


def disk() -> Reading:
    """The home with three folders, a hidden one, a file and a folder under `project-1`."""
    fs = Reading(HOME)                                                       # the home exists
    for rel in ("project-1/src", "project-2", "Papers", ".config"):          # made-up folders
        fs.add_dir(rel)
    fs.add_file("notes.txt", "made-up\n")                                    # a file: never named
    return fs                                                                # the disk


def field_disk() -> Reading:
    """The scene `field`'s home."""
    fs = Reading(HOME)                                                       # the home exists
    for rel in FIELD_DISK:                                                   # its folders
        fs.add_dir(rel)
    fs.add_file(FIELD_FILE, "made-up\n")                                     # a file: never named
    return fs                                                                # the disk


def ask(fs, typed: str, home: str = HOME, used=()) -> dict:
    """One answer; `used` the folders sessions run in (none by default)."""
    return asyncio.run(folders_matching(fs, home, typed, used))              # as the command gets it


@pytest.mark.parametrize("field, said, grey, tab, rows, enter, start", TABLE, ids=[line[0] or "empty" for line in TABLE])
def test_each_line_of_the_table_through_the_reader(field, said, grey, tab, rows, enter, start):
    # Catches: the use case reading another directory than the rule asks, or bending its answer (the page writes
    # from it as it comes).
    got = ask(field_disk(), field, used=USED)                                # through the fake reader
    assert (got["said"], got["suggestion"], got["completed"], got["opens"]) == (said, grey, tab, rows is not None)
    assert (got["names"] if rows is not None else None, got["suggested"]) == (rows, enter)
    if enter is None:                                                        # Enter starts …
        assert got["absolute"] == start                                      # … there


def test_no_directory_is_read_for_a_bare_name_a_used_folder_matches():
    # Catches: a read of the home (or of anything) for `bil`, which the used folders answer alone.
    fs = field_disk()                                                        # recorded
    ask(fs, "bil", used=USED)
    assert fs.asked == []                                                    # nothing listed
    ask(fs, "Dow", used=USED)                                                # no used folder: the home is read
    assert fs.asked == [HOME]


def test_the_home_its_folders_sorted_without_case_no_file_no_hidden_one():
    # Catches: a file named in the list, a hidden folder offered unasked, `~` not read as the home, or a start in it.
    assert ask(disk(), "~/") == {"said": "choose one of your folders, or ~ for all of your home", "suggestion": None, "suggested": None,
                                 "completed": None, "opens": True, "names": ["Papers", "project-1", "project-2"],
                                 "more": 0, "typed_directory": "~/", "absolute": None, "shown": None,
                                 "nothing": True}
    # (the field begins with it: no folder is named yet, so Enter shows what Tab shows)


def test_a_prefix_narrows_and_tab_completes_to_the_common_beginning():
    # Catches: a completion that leaves the form typed (`~/…` turned into the home's path), or a
    # prefix that does not narrow.
    answer = ask(disk(), "~/pro")
    assert answer["names"] == ["project-1", "project-2"] and answer["completed"] == "~/project-"
    assert ask(disk(), "~/Pa")["completed"] == "~/Papers/"                   # one folder: into it, with its `/`
    assert ask(disk(), "/home/user/pro")["completed"] == "/home/user/project-"  # absolute stays absolute
    assert (answer["typed_directory"], ask(disk(), "/home/user/pro")["typed_directory"]) == ("~/", "/home/user/")


def test_the_case_is_ignored_the_exact_case_first_and_a_middle_part_accepted():
    # Catches: a prefix matched only in the exact case, Tab writing the typed case instead of the
    # names', or a part of a name refused when no name begins with it.
    answer = ask(disk(), "~/P")                                              # `Papers` in the exact case, then the others
    assert answer["names"] == ["Papers", "project-1", "project-2"] and answer["completed"] is None
    assert ask(disk(), "~/PRO")["completed"] == "~/project-"                 # in the names' own spelling
    assert ask(disk(), "~/ject")["names"] == ["project-1", "project-2"]      # a middle part, when nothing begins so


def test_a_trailing_slash_lists_that_folder():
    # Catches: `…/` read as a prefix of its parent.
    answer = ask(disk(), "~/project-1/")
    assert (answer["said"], answer["names"]) == ("~/project-1", ["src"])     # the folder itself, its one folder


def test_hidden_folders_only_after_a_dot():
    # Catches: `.config` never reachable, or offered before the dot.
    assert ask(disk(), "~/.")["names"] == [".config"]


def test_the_cap_and_the_count_left():
    # Catches: a list of a thousand rows, or names cut without saying how many (the bound on the entries listed).
    fs = Reading(HOME)                                                       # a full home
    for n in range(55):                                                      # more than the cap
        fs.add_dir(f"made-up-{n:02d}")
    answer = ask(fs, "~/")
    assert len(answer["names"]) == 50 and answer["names"][-1] == "made-up-49" and answer["more"] == 5


def test_a_missing_folder_answers_no_names_and_says_why_as_typed():
    # Catches: a raw system error with its absolute path, or a missing folder drawn as an empty one in silence.
    missing = ask(disk(), "~/nowhere/x")
    assert (missing["names"], missing["said"], missing["opens"]) == ([], "~/nowhere/: no such folder", False)
    assert ask(disk(), "~/notes.txt/")["said"] == "~/notes.txt/: not a folder"  # a file asked as a folder


def test_a_directory_that_cannot_be_read_still_answers_the_used_folders_and_says_why():
    # Catches: a refused read that hides the used folders, or says the system's words (its number, its path).
    fs = disk()                                                              # the home …
    fs.add_dir("locked")                                                     # … with a folder it may not read
    fs.refused.add("/home/user/locked")
    used = (UsedFolder("/home/user/locked/made-up", "~/locked/made-up", 1, 1),)  # a session ran there
    assert ask(fs, "~/locked/m", used=used)["said"] == "~/locked/made-up"    # the used folder, still offered
    refused = ask(fs, "~/locked/x", used=used)                               # nothing goes on from it
    assert refused["said"] == "~/locked/: not readable here (permission refused)" and refused["names"] == []


def test_a_home_written_through_a_link_reads_as_the_home():
    # Catches: the home given through the `/home` link of this machine not listed, or `/var/home/user/…` (the home
    # resolved) turned into `~` where it was typed absolute.
    fs = Reading("/var/home/user")                                           # the home, resolved
    fs.add_dir("a")                                                          # one folder
    fs.add_link("/home", "/var/home")                                        # `/home` is a link
    given = ask(fs, "~/", home="/home/user")                                 # the home as the environment gives it
    assert (given["said"], given["names"]) == ("choose one of your folders, or ~ for all of your home", ["a"])  # read as the home
    typed = ask(fs, "/var/home/user/", home="/home/user")                    # typed through the resolved home
    assert (typed["said"], typed["names"]) == ("/var/home/user", ["a"])      # as typed: absolute


KNOWN = (UsedFolder("/home/user/work/billing", "~/work/billing", 3, 3),
         UsedFolder("/home/user/project-2", "~/project-2", 1, 1))            # most sessions first


def test_the_best_match_from_the_used_folders_then_the_entries():
    # Catches: the used folders not offered first,
    # either form not read, the entries not used next, grey that would rewrite a typed letter, or nothing where the
    # directory is unreadable.
    fs = disk()                                                              # the home and its folders
    fs.add_dir("work/billing")                                               # a session's folder
    assert [ask(fs, "~/", used=KNOWN)[k] for k in ("said", "suggestion")] == ["choose one of your folders, or ~ for all of your home", None]
    assert ask(fs, "/home/user/w", used=KNOWN)["suggested"] == "/home/user/work/billing"  # the absolute form
    assert ask(fs, "~/project-", used=KNOWN)["suggested"] == "~/project-2"   # the used one, before `project-1`
    assert [ask(fs, "~/pa", used=KNOWN)[k] for k in ("suggestion", "suggested")] == [None, "~/Papers"]  # case aside
    assert [ask(fs, "~/pro")[k] for k in ("suggestion", "suggested")] == ["ject-1", "~/project-1"]  # an entry, no `/`
    missing = ask(fs, "~/work/b/x", used=KNOWN)                              # no such folder: nothing goes on from it
    assert (missing["said"], missing["suggestion"]) == ("~/work/b/: no such folder", None)
    assert ask(fs, "~/work/b", used=KNOWN)["suggestion"] == "illing"         # the used one, no `/`


def test_sessions_gives_the_folders_its_rows_run_in_in_their_order(tmp_path):
    # Catches: the rows' folders not handed over, not most sessions first, or
    # equal counts not ordered by the latest start.
    async def body():
        rig = Rig(tmp_path)                                                  # nothing polled yet
        home = str(rig.adapters.env.home())                                  # the fake environment's home
        rig.cli.entries = [entry("000000a1", cwd=f"{home}/one"), entry("000000a2", cwd=f"{home}/two"),
                           entry("000000a3", cwd=f"{home}/two"), entry("000000a4", cwd=f"{home}/three")]
        await rig.sessions.poll_once()                                       # the rows read
        return await rig.sessions.folders_matching("")
    answer = asyncio.run(body())                                             # an empty field: Tab lists them
    assert (answer["names"], answer["opens"]) == (["~/two", "~/three", "~/one"], True)  # two; then the latest start


def test_sessions_delegates_with_the_home_read_at_the_call_before_any_list(tmp_path):
    # Catches: the cached homes of the poll used before the first poll (None: a `TypeError`, or no `~`).
    async def body():
        rig = Rig(tmp_path)                                                  # nothing polled
        home = str(rig.adapters.env.home())                                  # the fake environment's home
        rig.fs.add_dir(f"{home}/made-up-folder")                             # one folder there
        return await rig.sessions.folders_matching("~/")
    answer = asyncio.run(body())
    assert (answer["said"], answer["names"]) == ("choose one of your folders, or ~ for all of your home", ["made-up-folder"])  # the home's
    assert answer["typed_directory"] == "~/"                                 # which a press on the name writes after

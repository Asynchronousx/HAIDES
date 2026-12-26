"""Which folders a session's worked paths are looked for checkouts in (`model.worked_folders.candidates`), and which
checkouts are listed (`keep`). Pure. Every expected value is written out here."""
from ade.model.path_form import LINUX, MACOS, WINDOWS                        # the systems' names
from ade.model.worked_folders import (SCRATCH_FOLDERS, TEMP_FOLDERS, WORKED_FOLDERS_MAX, candidates,  # under test
                                      keep)

CONFIG = "/home/u/.claude-made-up"                                           # a made-up config folder
IGNORED = (f"{CONFIG}/projects",)                                            # its transcripts and memory


def test_candidates_in_order_without_temp_and_transcripts():
    # Catches: folders out of the order of first work, a scratch file under `/tmp` (or `/var/tmp`, `/dev/shm`) or a
    # memory file under `<config>/projects` making a folder a candidate, a repository under the config folder
    # dropped with it, a `..` left unfolded, or a prefix compared as text (`/u/p-10` read as under `/u/p-1`).
    paths = ["/home/u/clone-1/src/a.py", "/home/u/clone-1/src/b.py", "/tmp/claude-1000/x/plan.md",
             "/var/tmp/y.txt", "/dev/shm/z", f"{CONFIG}/projects/-home-u-p/memory/m.md", f"{CONFIG}/repo-1/src/c.py",
             "/home/u/p-1/sub/../d.py", "/tmp/../home/u/lifted/e.py", "/tmpx/f.py", "relative/g.py", ""]
    assert candidates(paths, IGNORED) == ("/home/u/clone-1/src", f"{CONFIG}/repo-1/src", "/home/u/p-1",
                                          "/home/u/lifted", "/tmpx")
    assert candidates(["/u/p-10/a.py", "/u/p-1/b.py", "/u/p-1/c/d.py"], ("/u/p-1",)) == ("/u/p-10",)
    assert TEMP_FOLDERS == ("/tmp", "/var/tmp", "/dev/shm")


def test_the_scratch_folders_are_the_systems_own():
    # Catches: a checkout in a scratch folder of the second system offered (each account's own lies in `/var/folders`,
    # and the disk gives all three under `/private`), a folder of its own that is none dropped with them, or the first
    # system's list moved by it: there `/var/folders` and `/private/tmp` are folders like any other.
    paths = ["/tmp/x/a.py", "/private/tmp/x/a.py", "/var/folders/ab/T/x/a.py", "/private/var/folders/ab/T/x/a.py",
             "/dev/shm/x/a.py", "/Users/u/code/a.py"]                        # as a transcript may write them
    resolved = ("/private/tmp", "/private/var/tmp", "/private/var/folders")  # as the disk gives them there
    assert candidates(paths, resolved, MACOS) == ("/dev/shm/x", "/Users/u/code")  # two folders
    assert candidates(paths, ()) == ("/private/tmp/x", "/var/folders/ab/T/x", "/private/var/folders/ab/T/x",
                                     "/Users/u/code")                        # today's system
    assert SCRATCH_FOLDERS == {LINUX: TEMP_FOLDERS, MACOS: ("/tmp", "/var/tmp", "/var/folders"), WINDOWS: ()}


def test_keep_lists_other_checkouts_only_the_first_five():
    # Catches: the session's own checkout or one of its worktrees listed as a folder worked in, a checkout listed
    # twice, or more than five listed (the list shows eight rows).
    tops = ["/r/own", "/r/side", "/c/1", "/c/1", "/c/2", "/c/3", "/c/4", "/c/5", "/c/6"]
    assert keep(tops, "/r/own", ("/r/own", "/r/side")) == ("/c/1", "/c/2", "/c/3", "/c/4", "/c/5")
    assert keep(["/r/own/vendor/lib"], "/r/own", ()) == ("/r/own/vendor/lib",)  # nested in the start folder: listed
    assert WORKED_FOLDERS_MAX == 5


def test_both_rules_where_a_drive_has_a_letter_and_case_is_no_difference():
    # Catches: no folder at all offered there (a drive's path read as relative), Claude Code's own files offered
    # because its folder is spelled another way, or one checkout listed twice, or beside itself, under two spellings.
    ignored = ("C:/Users/u/.claude/projects",)                               # as resolved
    paths = ["D:/one/src/a.py", "D:/one/src/../lib/b.py", "c:/users/U/.claude/projects/x/m.md", "C:a.py", "/usr/x.py"]
    assert candidates(paths, ignored, WINDOWS) == ("D:/one/src", "D:/one/lib")  # two folders
    assert candidates(paths, ignored) == ("/usr",)                           # today's system: one absolute path
    tops = ["C:/R/OWN", "c:/r/side", "D:/one", "d:/ONE", "D:/two"]           # as git and the disk spell them
    assert keep(tops, "C:/r/own", ("C:/r/own", "C:/r/side"), WINDOWS) == ("D:/one", "D:/two")  # each once

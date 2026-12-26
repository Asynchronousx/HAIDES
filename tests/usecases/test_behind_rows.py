"""A pushed row says when its process runs an older Claude Code than the installed one (`RowState.behind`): through
the real wiring over the fakes, the program each pid runs from the fake reader's table and the installed program
from the fake `claude`. Every path is made up; every expected word is written out here.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # the lock

from tests.guard import contracts                                            # the lock's reader
from tests.test_contracts import LOCK, REPO                                  # the lock and the tree
from tests.usecases.rig import Rig, entry, interactive                       # the real wiring over the fakes

VERSIONS = "/home/user/.local/share/claude/versions"                         # made up
OLD, NEW = f"{VERSIONS}/2.1.346", f"{VERSIONS}/2.1.347"                      # one older, one installed
WORDS = "runs Claude Code 2.1.346; 2.1.347 is installed"                     # the words for the two
OLDER, CURRENT, STOPPED, UNREAD = "0000000a", "0000000b", "0000000c", "0000000d"  # four background rows


def pushed(rig) -> dict:
    """Each pushed row's `behind`, by key."""
    return {row["key"]: row["behind"] for row in rig.hub.state()["rows"]}    # as the page receives it


def poll(tmp_path, installed, programs, *entries) -> dict:
    """One read of `entries` with the fake `claude`'s installed program and the reader's table set: each row's words,
    and every pid the reader was asked."""
    rig = Rig(tmp_path, list(entries))                                       # the real wiring
    rig.cli.installed = installed                                            # what a run would start
    rig.fs.programs.update(programs)                                         # pid → program
    asked, read = [], rig.fs.program_of                                      # every pid asked; the fake's own
    async def recorded(pid, root="/proc"):                                   # the same signature
        asked.append(pid)                                                    # recorded
        return await read(pid, root)                                         # as the fake answers
    rig.fs.program_of = recorded                                             # this rig's reader only
    asyncio.run(rig.sessions.poll_once())                                    # one read
    return {"behind": pushed(rig), "asked": sorted(asked)}                   # for the assertions


def test_a_row_on_an_older_program_gets_the_words_and_no_other_does(tmp_path):
    # Catches: words on a current row, a row with no process, an interactive row or an unreadable link; or none on
    # the row that runs the older program.
    seen = poll(tmp_path, NEW, {4001: OLD, 4002: NEW, 5151: OLD},           # the interactive row on an older one too
                entry(OLDER, pid=4001), entry(CURRENT, pid=4002), entry(STOPPED, pid=None, state="stopped"),
                entry(UNREAD, pid=4004), interactive(pid=5151))             # 4004 has no readable link
    assert seen["behind"][OLDER] == WORDS                                    # its process runs 2.1.346
    assert seen["behind"][CURRENT] == ""                                     # the installed one
    assert seen["behind"][STOPPED] == ""                                     # no process: nothing to read
    assert seen["behind"][UNREAD] == ""                                      # unreadable: said nothing of
    assert [v for k, v in seen["behind"].items() if k not in (OLDER, CURRENT, STOPPED, UNREAD)] == [""]  # interactive
    assert seen["asked"] == [4001, 4002, 4004]                               # one link a background row with a pid


def test_a_removed_older_file_still_reads_as_older_and_no_installed_program_says_nothing(tmp_path):
    # Catches: a ` (deleted)` link read as no version (the update that removed the old file hides the hint), or
    # words with no installed program to compare with (and a link read for nothing).
    removed = poll(tmp_path / "a", NEW, {4001: f"{OLD} (deleted)"}, entry(OLDER, pid=4001))  # the old file gone
    assert removed["behind"] == {OLDER: WORDS}                               # still older
    none = poll(tmp_path / "b", None, {4001: OLD}, entry(OLDER, pid=4001))   # no `claude` on the PATH
    assert none == {"behind": {OLDER: ""}, "asked": []}                      # nothing said, nothing read


def test_the_lock_takes_the_new_names_as_additions_only():
    # Catches: a frozen row field or method changed to carry the words (only additions pass the lock). The four
    # names are additions while the lock is the older one, and frozen names once it is written again: both hold.
    locked = json.loads(LOCK.read_text(encoding="utf-8"))                    # the frozen mapping
    removed, changed, added = contracts.compare(locked, contracts.current(REPO))  # against the tree
    assert (removed, changed) == ([], [])                                    # nothing frozen moved
    assert {"ade.model.state:RowState.behind", "ade.model.row:Row.behind",
            "ade.adapters.fs_reader:FsReader.program_of",
            "ade.adapters.claude.cli:ClaudeCli.installed_program"} <= set(added) | set(locked)  # new, or frozen

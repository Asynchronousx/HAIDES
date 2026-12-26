"""A conversation's second name (`adapters/claude/second_name`), over real folders: one text for both accounts; nothing
that was said is ever lost; two versions are left as they are; a volume without hard links, planted.
"""
import asyncio
import errno
import json
import os

import pytest

from ade.adapters.claude import second_name
from ade.adapters.claude.same import ClaudeSame
from ade.adapters.claude.second_name import (TwoVersions, drop_aside, ended, folder_name, held, helped, listed, looked,
                                             named, names_of, orphans, whole)
from ade.model.same_conversation import Goes

TALK = "0000000a-0000-4000-8000-000000000001"
CWD = "/home/user/a project.2"
FOLDER = "-home-user-a-project-2"


def line(word: str) -> bytes:
    """One line of a conversation."""
    return json.dumps({"type": "user", "message": word}).encode() + b"\n"


@pytest.fixture(params=(True, False), ids=("links", "no links"))
def two(tmp_path, request, monkeypatch):
    """Two accounts' folders, the conversation in the first; on a volume with hard links and on one without."""
    if not request.param:
        def refused(*args, **more):
            """As exFAT, or another volume, answers."""
            raise OSError(errno.EXDEV, "made-up")
        monkeypatch.setattr(second_name.os, "link", refused)
    home, work = tmp_path / "home", tmp_path / "work"
    text = home / "projects" / FOLDER / f"{TALK}.jsonl"
    text.parent.mkdir(parents=True), work.mkdir()
    text.write_bytes(line("one") + line("two"))
    return text, home, work


def tidy(*homes) -> bool:
    """Nothing half made is left."""
    return not [one for home in homes for one in home.rglob("*") if one.name.endswith(".tmp")]


def test_there_and_back_it_is_one_text(two):
    """What either account writes the other one has, twice there and back."""
    text, home, work = two
    for turn in range(2):
        there = named(text, work, CWD)
        assert there == work / "projects" / FOLDER / f"{TALK}.jsonl" and whole(text, there)
        with there.open("ab") as file:
            file.write(line(f"there {turn}"))
        assert whole(text, there)                                            # as a volume without links has it, too
        assert named(there, home, CWD) == text and text.read_bytes() == there.read_bytes()
        with text.open("ab") as file:
            file.write(line(f"here {turn}"))
    assert text.read_bytes() == b"".join(map(line, ("one", "two", "there 0", "here 0", "there 1", "here 1")))
    assert tidy(home, work) and len(names_of(home, TALK)) == len(names_of(work, TALK)) == 1


def test_the_longer_text_goes_on_whichever_is_newer(two):
    """By content: the one that was left is touched last, and is the older one."""
    text, home, work = two
    there = work / "projects" / FOLDER / text.name
    there.parent.mkdir(parents=True)
    there.write_bytes(text.read_bytes() + line("three"))
    os.utime(there, (1, 1))
    assert looked(text, work) is Goes.THERE
    assert named(text, work, CWD) == there and text.read_bytes() == there.read_bytes() != b""
    assert text.read_bytes().endswith(line("three"))


def test_a_text_that_lacks_a_line_is_told(two):
    """Whether the other account has every line: with links always, and in a copy until one more is said."""
    text, home, work = two
    assert not held(text, work)                                              # it has nothing of it yet
    there = named(text, work, CWD)
    assert held(text, work) and held(there, home)
    with there.open("ab") as more:
        more.write(line("three"))
    assert held(text, work) and held(there, home) is os.path.samefile(text, there)
    there.unlink()
    with pytest.raises(ValueError):                                          # it cannot be read: never a «no»
        held(there, home)


@pytest.mark.parametrize("theirs", (line("one") + line("else"), line("one") + line("two")[:-1] + b" \n",
                                    line("one") + line("else")[:-1], b"x" * 3_000_000))
def test_two_versions_are_left_as_they_are(two, theirs):
    """Also one whose own last line lacks nothing but its end."""
    text, home, work = two
    there = work / "projects" / FOLDER / text.name
    there.parent.mkdir(parents=True)
    there.write_bytes(theirs)
    before = text.read_bytes()
    for ask in (lambda: looked(text, work), lambda: named(text, work, CWD)):
        with pytest.raises(TwoVersions):
            ask()
    assert text.read_bytes() == before and there.read_bytes() == theirs and tidy(home, work)


def test_a_line_that_was_cut_is_no_version_of_its_own(two):
    """A process that was killed in the middle of a write."""
    text, _, work = two
    there = work / "projects" / FOLDER / text.name
    there.parent.mkdir(parents=True)
    there.write_bytes(line("one") + line("else")[:20])
    assert looked(text, work) is Goes.HERE
    named(text, work, CWD)
    assert there.read_bytes() == text.read_bytes()


def test_a_name_of_a_folder_it_left_goes_only_when_nothing_is_lost(two):
    """After a `/cd` it stands under another folder; an older text of it under the first one is in it whole."""
    text, _, work = two
    old = work / "projects" / "-old" / text.name
    old.parent.mkdir(parents=True)
    old.write_bytes(line("one"))
    there = named(text, work, CWD)
    assert names_of(work, TALK) == (there,) and there.read_bytes() == text.read_bytes()
    old.write_bytes(line("another"))
    with pytest.raises(TwoVersions):
        named(text, work, CWD)
    assert old.read_bytes() == line("another")


def test_two_accounts_that_share_one_folder(two):
    """A person linked the folder of one into the other: one name, and it stays."""
    text, home, work = two
    (work / "projects").symlink_to(home / "projects", target_is_directory=True)
    before = text.read_bytes()
    named(text, work, CWD)
    assert text.read_bytes() == before and names_of(home, TALK) == (text,)
    named(text, work, "/else")                                               # and the name it came from is never taken
    assert text.read_bytes() == before and len(names_of(home, TALK)) == 2


def test_never_a_symbolic_link_nor_another_name(two, tmp_path):
    """None is made, followed or replaced; nothing is written but a conversation."""
    text, home, work = two
    assert not named(text, work, CWD).is_symlink()
    link = tmp_path / "third" / "projects" / FOLDER / text.name
    link.parent.mkdir(parents=True)
    link.symlink_to(text)
    with pytest.raises(ValueError):
        named(text, tmp_path / "third", CWD)
    with pytest.raises(ValueError):
        named(link, work, CWD)
    assert link.is_symlink()
    other = text.with_name(".credentials.jsonl")
    other.write_bytes(b"{}\n")
    with pytest.raises(ValueError):
        named(other, work, CWD)


def test_what_claude_put_aside_is_seen(two):
    """Claude Code renames a name it does not take, beside it."""
    text, home, _ = two
    assert orphans(home, TALK) == frozenset()
    aside = text.with_name(f"{TALK}.orphaned-1-abcd.jsonl")
    aside.write_bytes(b"")
    assert orphans(home, TALK) == {str(aside)} and names_of(home, TALK) == (text,)


def test_a_long_folder_is_named_as_its_cli_named_it(two):
    """The end of a cut name is Claude Code's own: taken from the text, never made up."""
    text, home, work = two
    cwd = "/" + "a" * 250
    with pytest.raises(ValueError):
        named(text, work, cwd)
    long = home / "projects" / (folder_name(cwd)[:200] + "-1abcde") / text.name
    long.parent.mkdir()
    text.rename(long)
    assert named(long, work, cwd).parent.name == long.parent.name


def test_whole_says_when_the_two_parted(two):
    """One written anew by either side is another text."""
    text, _, work = two
    there = named(text, work, CWD)
    there.unlink()
    assert not whole(text, there)
    there.write_bytes(line("else"))
    assert not whole(text, there)


def test_the_helpers_files_go_along(two):
    """Theirs and the saved results, both ways; two that differ are both left."""
    text, home, work = two
    beside = text.with_suffix("")
    (beside / "subagents").mkdir(parents=True), (beside / "tool-results").mkdir()
    (beside / "subagents" / "agent-1.jsonl").write_bytes(line("one"))
    (beside / "tool-results" / "r.txt").write_bytes(b"here")
    there = named(text, work, CWD)
    assert helped(text, there) == 2
    its = there.with_suffix("")
    assert (its / "subagents" / "agent-1.jsonl").read_bytes() == line("one")
    (its / "subagents" / "agent-2.jsonl").write_bytes(line("two"))
    (its / "tool-results" / "r.txt").unlink(), (its / "tool-results" / "r.txt").write_bytes(b"else")
    assert helped(there, text) == 3
    assert (beside / "subagents" / "agent-2.jsonl").read_bytes() == line("two")
    assert (beside / "tool-results" / "r.txt").read_bytes() == b"here" and tidy(home, work)


def test_the_copies_of_changed_files_go_along(two):
    """What a rewind puts back: Claude Code looks for it under the account that the session runs in."""
    text, home, work = two
    kept = home / "file-history" / text.stem
    kept.mkdir(parents=True), (kept / "aa@v1").write_bytes(b"first")
    there = named(text, work, CWD)
    assert helped(text, there) == 1 and (work / "file-history" / text.stem / "aa@v1").read_bytes() == b"first"
    (work / "file-history" / text.stem / "aa@v2").write_bytes(b"second")
    assert helped(there, text) == 2 and (kept / "aa@v2").read_bytes() == b"second"


def test_the_tasks_go_along_as_they_stand_in_the_account_that_is_left(two):
    """Copies, never one file: a later word there is not written here. What is there alone stays."""
    text, home, work = two
    here, its = home / "tasks" / text.stem, work / "tasks" / text.stem
    here.mkdir(parents=True)
    for name in ("1.json", "2.json", ".lock", ".highwatermark", "note.txt"):
        (here / name).write_text("pending")
    there = named(text, work, CWD)
    assert listed(text, there) == 3 and sorted(one.name for one in its.iterdir()) == [".highwatermark", "1.json", "2.json"]
    (its / "1.json").write_text("completed"), (its / "2.json").unlink()
    assert (here / "1.json").read_text() == "pending"
    assert listed(there, text) == 2 and (here / "1.json").read_text() == "completed"
    assert (here / "2.json").read_text() == "pending" and not [one for one in here.iterdir() if one.suffix == ".tmp"]


def test_no_task_goes_through_a_link(two, tmp_path):
    """Neither from one nor over one."""
    text, home, work = two
    other, there = tmp_path / "other", named(text, work, CWD)
    other.mkdir(), (other / "1.json").write_text("else")
    (home / "tasks").mkdir(), (home / "tasks" / text.stem).symlink_to(other)
    assert listed(text, there) == 0 and not (work / "tasks").exists()
    (home / "tasks" / text.stem).unlink(), (home / "tasks" / text.stem).mkdir()
    (home / "tasks" / text.stem / "1.json").write_text("mine")
    (work / "tasks").mkdir(), (work / "tasks" / text.stem).symlink_to(other)
    assert listed(text, there) == 0 and (other / "1.json").read_text() == "else"


class Talk:
    """What `ClaudeSame.take` asks of an account's conversations: its folder."""

    def __init__(self, home):
        """That one."""
        self.home, self.jobs = home, None

    def folder(self) -> str:
        """As it is set."""
        return str(self.home)


def test_the_tasks_are_there_before_the_session_begins_and_an_older_list_never_goes_over_a_newer(two):
    """`take` brings them; not where the conversation went on in the other account meanwhile."""
    text, home, work = two
    (home / "tasks" / text.stem).mkdir(parents=True), (home / "tasks" / text.stem / "1.json").write_text("old")
    same = ClaudeSame(None, Talk(work), lambda: None, lambda: work.parent / "aside")
    asyncio.run(same.take(str(text), CWD))
    its = work / "tasks" / text.stem / "1.json"
    assert its.read_text() == "old" and asyncio.run(same.helped(text.stem)) == 0
    there, = names_of(work, text.stem)
    whole_text = text.read_bytes()
    there.unlink(), there.write_bytes(whole_text + line("more")), its.write_text("new")  # no link: it went on there
    asyncio.run(same.take(str(text), CWD))
    assert its.read_text() == "new" and text.read_bytes() == whole_text + line("more")


def test_a_move_sets_the_ended_list_aside(two):
    """Before the session begins, as the copy."""
    left, text, here, aside = lists(two, {".highwatermark": "1"}, {"1.json": "a"})
    asyncio.run(ClaudeSame(None, Talk(two[1]), lambda: None, lambda: aside).take(str(left), CWD))
    assert not (here / "1.json").exists() and (here / ".highwatermark").read_text() == "1"
    assert len(list(aside.iterdir())) == 1


def test_tasks_that_cannot_be_copied_stop_no_move_and_are_said(two):
    """The text has its name; why the list stayed behind is `helped`'s to say."""
    text, home, work = two
    (home / "tasks" / text.stem).mkdir(parents=True), (home / "tasks" / text.stem / "1.json").write_text("old")
    (work / "tasks").write_text("no folder")
    same = ClaudeSame(None, Talk(work), lambda: None, lambda: work.parent / "aside")
    asyncio.run(same.take(str(text), CWD))
    assert names_of(work, text.stem)
    with pytest.raises(OSError):
        asyncio.run(same.helped(text.stem))


def lists(two, left: dict, here: dict):
    """What the two accounts keep of the tasks: the one that is left, and the one it goes to; and where they go aside."""
    text, home, work = two
    there = named(text, work, CWD)
    for account, files in ((work, left), (home, here)):
        (account / "tasks" / text.stem).mkdir(parents=True)
        for name, words in files.items():
            (account / "tasks" / text.stem / name).write_text(words)
    return there, text, home / "tasks" / text.stem, work.parent / "aside"


def test_a_list_that_was_ended_whole_there_is_set_aside_here(two):
    """Claude Code took it away there: its tasks do not come back, and none of them is lost."""
    left, text, here, aside = lists(two, {".highwatermark": "2"}, {"1.json": "a", "2.json": "b", ".lock": ""})
    assert ended(left, text, aside) == 2 and [one.name for one in here.iterdir()] == [".lock"]
    place, = aside.iterdir()
    assert {one.name: one.read_text() for one in place.iterdir()} == {"1.json": "a", "2.json": "b"}
    (here / "1.json").write_text("later")
    assert ended(left, text, aside) == 1 and len(list(aside.iterdir())) == 2 and (place / "1.json").read_text() == "a"


@pytest.mark.parametrize("left, here", [
    ({".highwatermark": "2", "2.json": "b"}, {"1.json": "a", "2.json": "b"}),  # one is open there still
    ({".highwatermark": "1"}, {"1.json": "a", "2.json": "b"}),               # that list never had the second one
    ({}, {"1.json": "a"}),                                                   # nothing says that it was ended
    ({".highwatermark": "x"}, {"1.json": "a"}),                              # not a number
])
def test_in_every_other_case_the_tasks_here_stay(two, left, here):
    """All of them, as they are."""
    file, text, folder, aside = lists(two, left, here)
    assert ended(file, text, aside) == 0 and not aside.exists()
    assert {one.name: one.read_text() for one in folder.iterdir()} == here


def test_a_disk_that_refuses_keeps_the_task_here(two):
    """It goes only once it is whole in the other place."""
    left, text, here, aside = lists(two, {".highwatermark": "1"}, {"1.json": "a"})
    aside.write_text("no folder")
    with pytest.raises(OSError):
        ended(left, text, aside)
    assert (here / "1.json").read_text() == "a"


def test_what_is_set_aside_goes_task_by_task_and_never_through_a_link(two, tmp_path):
    """A folder that holds something else stays, with that in it; a link and what it leads to stay whole."""
    talk, aside, else_where = two[0].stem, tmp_path / "aside", tmp_path / "elsewhere"
    for place in (aside / f"{talk}-1", aside / f"{talk}-2", else_where):
        place.mkdir(parents=True), (place / "1.json").write_text("a")
    (aside / f"{talk}-2" / "note.txt").write_text("a person's")
    (aside / f"{talk}-3").symlink_to(else_where)
    assert drop_aside(aside, talk) == 2 and (else_where / "1.json").exists()
    assert sorted(one.name for one in aside.iterdir()) == [f"{talk}-2", f"{talk}-3"]
    assert [one.name for one in (aside / f"{talk}-2").iterdir()] == ["note.txt"]
    assert drop_aside(tmp_path / "none", talk) == 0


def test_a_sign_of_two_units_is_two_dashes():
    """Claude Code counts as JavaScript does."""
    assert second_name.folder_name("/a/é🦊b") == "-a----b"


def test_one_folder_under_two_spellings_keeps_its_name(tmp_path, monkeypatch):
    """A volume that does not tell capital letters apart: the name just made answers to the other spelling too."""
    talk = "aa56980d-3a23-4b60-9079-4a85a5041cf6"
    file = tmp_path / "one/projects/-a-shop" / f"{talk}.jsonl"
    file.parent.mkdir(parents=True)
    file.write_text('{"type":"user"}\n')
    there = tmp_path / "two/projects"
    (there / "-a-Shop").mkdir(parents=True)
    (there / "-A-SHOP").symlink_to("-a-Shop")                                # stands for the other spelling
    monkeypatch.setattr(second_name.os.path, "realpath", lambda path: str(path))  # which such a volume does not mend
    target = second_name.named(file, tmp_path / "two", "/a/Shop")
    assert target.exists() and target.samefile(file)

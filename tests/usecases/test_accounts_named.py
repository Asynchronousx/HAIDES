"""What an account is called (`usecases/accounts` `rename`, `usecases/account_room`), on the rig: the real wiring over
the fakes. Would catch: a name that moves a folder, an id or a session; one lost at the next start; one taken twice; an
account that cannot be added without a name, or whose number is somebody's already.
"""
import asyncio                                                               # the use cases are async
import json                                                                  # the file as an older version reads it
from dataclasses import replace                                              # a verdict's words

from ade.model.source import Check                                           # what a check says
from ade.model.source_list import AddedSource, stored                        # an account, and the file
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the person's page; anybody else
from tests.usecases.accounts_rig import (DEFAULTS, ID, KEPT, NAME, OUT, PLACE, accounts_of, add, denied, done, it,  # the
                                         left, mine, rig_of, started)  # commands
from tests.usecases.clis_rig import USUAL, Clis, app_of                      # another CLI
from tests.usecases.two_rig import A, B, there                                 # a session of each account

SCRIPT = Caller(Via.CONTROL, label="made-up caller")                         # another session


def told(rig) -> list:
    """Of each account a page is told of: its id, its CLI's name and its own in a sentence, its own, its number."""
    return [(one["id"], one["label"], one["account"], one.get("number")) for one in rig.hub.state()["sources"]]


def test_any_account_is_renamed_and_the_next_start_has_it(tmp_path):
    """The one the app runs on and an added one; then neither has a name."""
    async def case():
        rig = await started(rig_of(tmp_path, A, sources=(KEPT,), work=lambda one: setattr(one, "rows", (there(B),))))
        rows = [row.key for row in rig.sessions.rows()]
        first = await done(rig, "account-rename", name="  my   own ")        # left out: the first one
        await done(rig, "account-rename", source="Work", name="office")      # by its name, whatever the case
        now, file = told(rig), (rig.adapters.added.sources, rig.adapters.added.first_name)
        same = [row.key for row in rig.sessions.rows()] == rows, rig.adapters.added.made
        after = await started(rig_of(tmp_path / "next", A, sources=file[0]))
        await done(rig, "account-rename"), await done(rig, "account-rename", source="claude@work")
        return first, now, file, same, told(after), told(rig), await accounts_of(rig), rows
    first, now, file, same, after, bare, listed, rows = asyncio.run(case())
    assert (first["source"], first["name"], first["folder"]) == ("", "my own", DEFAULTS)
    assert now == [("", "Claude Code (my own)", "my own", None), (ID, "Claude Code (office)", "office", None)]
    # Catches: a name that is part of an id, of a folder, or that takes the sessions out of the list.
    assert file == ((AddedSource(ID, "claude", "office", PLACE, number=2),), "my own") and same == (True, []) and mine(B) in rows
    assert after[1][2] == "office"
    # Catches: two accounts that read the same with nothing that tells them apart.
    assert bare == [("", "Claude Code", "", None), (ID, "Claude Code 2", "", 2)]
    assert [(one["source"], one["name"], one.get("unnamed")) for one in listed] == [
        ("", "Claude Code", None), (ID, "Claude Code 2", "Claude Code 2")]


def test_the_first_name_is_read_at_a_start(tmp_path):
    async def case():
        rig = rig_of(tmp_path, A)
        rig.adapters.added.first_name = "home"
        return told(await started(rig))
    assert asyncio.run(case()) == [("", "Claude Code (home)", "home", None)]


def test_a_cli_that_joined_as_it_was_is_renamed_too(tmp_path):
    """Kept by an older version under its CLI's own name: that is none."""
    async def case():
        rig = await started(app_of(Clis(tmp_path), A, sources=(USUAL,)))
        before = told(rig)[1]
        await done(rig, "account-rename", source="one", name="firm")
        return before, told(rig)[1], rig.adapters.added.sources
    before, after, kept = asyncio.run(case())
    assert before == ("one", "One", "", None) and after == ("one", "One (firm)", "firm", None)
    assert kept == (AddedSource("one", "one", "firm", None, number=1),)


def test_two_accounts_of_a_cli_never_have_one_name_and_two_clis_may(tmp_path):
    async def case():
        rig = await started(app_of(Clis(tmp_path), A, sources=(KEPT, USUAL)))
        said = [await denied(rig, "account-rename", name=name) for name in ("WORK", "one", "a" * 41)]
        own = await done(rig, "account-rename", source=ID, name="Work")      # its own, written another way
        await done(rig, "account-rename", source="one", name="work")         # another CLI's
        both = [await denied(rig, "account", source="work"), await denied(rig, "account-forget", source="work")]
        return said, own, both
    said, own, both = asyncio.run(case())
    assert said == ["there is an account called WORK already", "there is an account called one already",
                    "an account's name is at most 40 characters that can be read"]
    assert own["name"] == "Work"
    # Catches: a command that guesses which of the two is meant.
    assert both == [f"there are several accounts called work: name one by its id ({ID}, one)"] * 2


def test_a_name_that_cannot_be_kept_changes_nothing(tmp_path):
    async def case():
        rig = await started(rig_of(tmp_path, A, sources=(KEPT,)))
        rig.adapters.added.unwritable = "No space left on device"
        said, script = await denied(rig, "account-rename", source=ID, name="x"), await rig.table.call(
            "account-rename", {"name": "x"}, SCRIPT)
        return said, script["ok"], await denied(rig, "account-rename", source="nobody", name="x"), told(rig)
    said, script, nobody, now = asyncio.run(case())
    assert "cannot be written: No space left on device" in said and "called nobody" in nobody
    assert script is False and now[1][2] == NAME                             # the person's only


def test_what_stands_in_the_bar_has_the_new_name(tmp_path):
    async def case():
        rig = await started(rig_of(tmp_path, A, sources=(KEPT,), work=left))
        named = lambda: Check(replace(OUT, line=f"{it(rig).source.label} is not signed in"))  # as the real one says it
        async def check(): return named()
        it(rig).check = check
        await done(rig, "account-rename", source=ID, name="office"); await rig.settle()
        return rig.backend.accounts.verdict(ID)
    assert asyncio.run(case()) == "Claude Code (office) is not signed in"


# ---- added with no name -------------------------------------------------------------------------------------------
def test_with_no_name_the_first_free_number_is_its_id_and_its_folder(tmp_path):
    """Free on the disk and in the list: `~/.claude-2` may hold somebody's login from before."""
    async def case():
        rig = await started(rig_of(tmp_path, A))
        rig.adapters.added.folders.add("/home/user/.claude-2")               # there, and nobody's here
        third, fourth = await done(rig, "account-add"), await done(rig, "account-add", name="")
        await done(rig, "account-forget", source="claude@3")
        again = await done(rig, "account-add")                               # its folder is still there
        return [(one["source"], one["folder"], one["name"], one["made"]) for one in (third, fourth, again)], told(rig), \
            rig.adapters.added.sources
    added, now, kept = asyncio.run(case())
    assert added == [(f"claude@{n}", f"/home/user/.claude-{n}", name, True)
                     for n, name in ((3, "Claude Code 2"), (4, "Claude Code 3"), (5, "Claude Code 2"))]
    # Catches: a number that moves to another account as one is forgotten, or one that is given while it is somebody's.
    assert now == [("", "Claude Code", "", None), ("claude@4", "Claude Code 3", "", 3), ("claude@5", "Claude Code 2", "", 2)]
    assert [one.label for one in kept] == ["", ""]


def test_the_first_account_without_a_name_is_told_with_no_number(tmp_path):
    """Its CLI's name is enough, whatever stands beside it."""
    async def case():
        rig = await started(rig_of(tmp_path, A))
        await add(rig)
        return told(rig)
    assert asyncio.run(case()) == [("", "Claude Code", "", None), (ID, "Claude Code (work)", "work", None)]


def test_one_more_account_is_told_its_number_before_it_is_added(tmp_path):
    """The form says what an account is called with no name; that very name, typed, is none."""
    async def case():
        rig = await started(app_of(Clis(tmp_path), A, sources=(KEPT, USUAL)))  # the second of Claude Code; the first One
        offered = (await done(rig, "accounts"))["addable"]
        third = await done(rig, "account-add", name="claude code 3")
        taken = await denied(rig, "account-rename", source=ID, name="Claude Code 3")
        back = await done(rig, "account-rename", source="Claude Code 3", name="claude code 3")  # by that name too
        return {one["cli"]: one.get("called") for one in offered}, third["name"], taken, back["name"], \
            [(one.label, one.number) for one in rig.adapters.added.sources]
    offered, third, taken, back, kept = asyncio.run(case())
    assert (offered["claude"], offered["one"], third, back) == ("Claude Code 3", "One 2", "Claude Code 3", "Claude Code 3")
    # Catches: a name that reads as another account's number; the number kept as if a person had typed a name.
    assert taken == "there is an account called Claude Code 3 already"
    assert kept == [(NAME, 2), ("", 1), ("", 3)]


def test_a_file_from_before_numbers_gets_them_in_its_order(tmp_path):
    bare = [AddedSource(f"claude@{n}", "claude", "", f"/home/user/.claude-{n}") for n in (2, 3, 4)]
    async def case():
        first = await started(rig_of(tmp_path, A, sources=(bare[0], replace(bare[1], number=2), bare[2])))
        return told(first)
    # Catches: a number the file has given to another one, two accounts of one number, the first of all numbered.
    assert [(id, number) for id, _, _, number in asyncio.run(case())] == [
        ("", None), ("claude@2", 3), ("claude@3", 2), ("claude@4", 4)]


def test_an_older_version_reads_the_file(tmp_path):
    """It takes an empty name for a damaged file, and passes over a field it does not know."""
    data = json.loads(json.dumps(stored([AddedSource("claude@2", "claude", "", "/x", number=2), KEPT], "home")))
    fields = ("id", "cli", "label", "home")                                  # those it needs, none of them empty
    assert data["version"] == 1 and all(one[name] for one in data["sources"] for name in fields)

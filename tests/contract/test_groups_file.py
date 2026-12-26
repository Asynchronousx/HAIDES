"""Contract of `adapters.groups_file`: `groups.json`, the groups of the session list, only inside `tmp_path` with the
app's folders pointed there; the fake answers the same reads and writes in memory. Every expected value is written out
here.
"""
import asyncio                                                               # the store's methods are coroutines
import json                                                                  # a file damaged in one place
import stat                                                                  # the mode's bits

import pytest                                                                # both sides; damaged files

from ade.adapters.env import Env                                             # a made-up environment
from ade.adapters.groups_file import GroupsFile, GroupsRead                  # under test
from ade.model.groups import Group                                           # what is kept
from tests.contract.test_record_store_pin import environ, path_of            # the folders
from tests.fakes.groups_file import FakeGroupsFile                           # the same contract, in memory

STAMP = "20270115T080000Z"                                                   # the caller's stamp
KEPT = (Group("group:1", "Release 1.2", ("s-1", "claude@work/s-2"), 1794508000500.5, None, False),
        Group("group:4", "caff\u00e8", ("codex/s-3",), 12.0, 1_800_000_000.25, True))  # two accounts, two CLIs
GOOD = {"id": "group:1", "name": "a", "folded": False, "place": 1.0, "pin": None, "members": ["s-1"]}  # one group


def file_of(root):
    """Where the file is."""
    return path_of(root).with_name("groups.json")                            # beside `record.json`


@pytest.fixture(params=["real", "fake"])
def store(request, tmp_path):
    """Both sides of the contract."""
    return GroupsFile(Env(environ(tmp_path))) if request.param == "real" else FakeGroupsFile()


def test_what_is_written_is_read_back_and_a_first_start_has_none(store):
    # Catches: a field lost on the way, or a first start that fails.
    async def body():
        first = await store.read(STAMP)                                      # no file yet
        await store.write(KEPT)
        return first, await store.read(STAMP)
    assert asyncio.run(body()) == (GroupsRead((), None), GroupsRead(KEPT, None))


def test_the_file_is_private_whole_and_alone(tmp_path):
    # Catches: a file others can read, another name, or a temporary one left behind.
    asyncio.run(GroupsFile(Env(environ(tmp_path))).write(KEPT[:1]))
    path = file_of(tmp_path)
    assert json.loads(path.read_text()) == {"version": 1, "groups": [
        {"id": "group:1", "name": "Release 1.2", "folded": False, "place": 1794508000500.5, "pin": None,
         "members": ["s-1", "claude@work/s-2"]}]}
    assert stat.S_IMODE(path.stat().st_mode) == 0o600 and [p.name for p in path.parent.iterdir()] == ["groups.json"]


@pytest.mark.parametrize("text", [
    "", "{", "[]", "[" * 100_000, json.dumps({"version": 2, "groups": []}), json.dumps({"version": True, "groups": []}),
    json.dumps({"version": 1}),
    *(json.dumps({"version": 1, "groups": [{**GOOD, **bad}]}) for bad in (
        {"id": "s-1"}, {"id": "group:a/b"}, {"name": " "}, {"name": 3}, {"folded": 1}, {"place": None}, {"place": 10**400},
        {"place": True}, {"pin": "now"}, {"members": []}, {"members": [""]}, {"members": "s-1"}, {"members": ["a", "a"]})),
    " " * (1024 * 1024 + 1)])
def test_a_damaged_file_or_a_later_ones_is_set_aside_and_read_as_no_group(tmp_path, text):
    # Catches: a damaged file that ends the start, or one that the next write would lose.
    path = file_of(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(text)
    read = asyncio.run(GroupsFile(Env(environ(tmp_path))).read(STAMP))
    assert read.groups == () and read.set_aside.startswith(f"groups.json.unreadable-{STAMP}: ")
    assert not path.exists() and path.with_name(f"groups.json.unreadable-{STAMP}").read_text() == text  # kept


@pytest.mark.parametrize("wrong", [{**GOOD, "name": 3}, {**GOOD, "members": ["s-9"]}, {**GOOD, "id": "group:3"},
                                   "no group", {**GOOD, "id": "group:3", "place": None}])
def test_one_wrong_group_does_not_take_the_others_with_it(tmp_path, wrong):
    # Catches: every group gone for one bad line; one of an id, or with a session, that another has, kept beside it.
    path = file_of(tmp_path)
    path.parent.mkdir(parents=True)
    text = json.dumps({"version": 1, "groups": [GOOD, wrong, {**GOOD, "id": "group:2", "members": ["s-2"]}]})
    path.write_text(text)
    read = asyncio.run(GroupsFile(Env(environ(tmp_path))).read(STAMP))
    assert [(g.id, g.members) for g in read.groups] == [("group:1", ("s-1",)), ("group:2", ("s-2",))] and read.lost == 1
    aside = f"groups.json.unreadable-{STAMP}"                                # its new name
    assert read.set_aside.startswith(f"{aside}: ") and not path.exists() and path.with_name(aside).read_text() == text


def test_a_key_of_a_later_build_is_let_be(tmp_path):
    # Catches: a file with one more key read as damaged.
    path = file_of(tmp_path)
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"version": 1, "more": 1, "groups": [{**GOOD, "colour": "red"}]}))
    read = asyncio.run(GroupsFile(Env(environ(tmp_path))).read(STAMP))
    assert read == GroupsRead((Group("group:1", "a", ("s-1",), 1.0),), None)

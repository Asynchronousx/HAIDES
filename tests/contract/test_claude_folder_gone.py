"""`claude stop`, `rm` and `logs` only name a session: with its folder deleted they run in the home folder, so that the
session can be hidden and removed; with the folder there they run in it, as `respawn` does in every case. The real
`claude` is never run: a stand-in writes down the folder it was started in. Expected values are written out here."""
import asyncio                                                               # the adapter's coroutines

import pytest                                                                # parametrised cases

from ade.adapters.claude.cli import ClaudeCli                                # under test
from ade.adapters.env import Env                                             # a made-up environment
from ade.model.command_line import CliError                                  # a program that cannot start
from ade.usecases.commands.table import PAGE_CALLER                          # the person's page
from tests.contract.standins import calls, standin                           # the stand-in program
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

GONE, HERE = "0000000b", "0000000a"                                          # two sessions; the first one's folder is gone


@pytest.fixture
def world(tmp_path):
    """The home, a session's folder that is there, one that was deleted, the record, and the real adapter."""
    home, here = tmp_path / "home", tmp_path / "project-1"                   # both exist
    home.mkdir(), here.mkdir()
    standin(tmp_path / "bin", "claude", record=tmp_path / "record.jsonl")    # each call ends well
    return {"home": str(home.resolve()), "here": str(here.resolve()), "gone": str(tmp_path / "deleted"),
            "ran": lambda: [(c["argv"], c["cwd"]) for c in calls(tmp_path / "record.jsonl")],
            "cli": ClaudeCli(Env({"PATH": str(tmp_path / "bin"), "HOME": str(home)}))}


def rig_of(world, tmp_path) -> Rig:
    """The app over two running sessions, their stop and their delete run by the real adapter."""
    rig = Rig(tmp_path / "app", [entry(GONE, cwd=world["gone"]), entry(HERE, cwd=world["here"])])

    async def remove(session: str, cwd: str):
        """The stand-in's `rm`, after which the list has the session no more, as with Claude Code."""
        done = await world["cli"].remove(session, cwd)                       # run where the adapter says
        rig.cli.entries = [e for e in rig.cli.entries if e["id"] != session]
        return done
    rig.cli.stop, rig.cli.remove = world["cli"].stop, remove                 # through the stand-in
    return rig


@pytest.mark.parametrize("method, word", [("stop", "stop"), ("remove", "rm"), ("logs", "logs")])
def test_a_line_that_only_names_a_session_runs_at_home_when_its_folder_is_gone(world, method, word):
    # Catches: «could not start in …» for a session whose folder was deleted, or a line taken out of a folder that is there.
    for folder in ("gone", "here"):                                          # one deleted, one there
        assert asyncio.run(getattr(world["cli"], method)(GONE, world[folder])).code == 0
    assert world["ran"]() == [([word, GONE], world["home"]), ([word, GONE], world["here"])]


def test_a_restart_keeps_its_own_folder(world):
    # Catches: a session started again in the home folder, where it never was.
    with pytest.raises(CliError, match="could not start in"):                # said, as before
        asyncio.run(world["cli"].respawn(GONE, world["gone"]))
    assert world["ran"]() == []                                              # nothing ran anywhere


@pytest.mark.parametrize("command", ["hide", "delete"])
def test_a_session_whose_folder_is_gone_leaves_the_list(world, tmp_path, command):
    # Catches: a row put back at each hide because its stop could not start.
    async def body():
        rig = rig_of(world, tmp_path)
        await rig.sessions.load_record(); await rig.sessions.poll_once()     # both recorded
        return rig, await rig.table.call(command, {"session": GONE}, PAGE_CALLER)
    rig, answer = asyncio.run(body())
    assert answer["ok"], answer
    word = {"hide": "stop", "delete": "rm"}[command]                         # the line each one runs
    assert ([word, GONE], world["home"]) in world["ran"]() and all(cwd == world["home"] for _argv, cwd in world["ran"]())
    assert [r["key"] for r in rig.hub.state()["rows"]] == [HERE]             # out of the list


def test_hide_all_takes_it_with_the_others(world, tmp_path):
    # Catches: one deleted folder that leaves a row behind, or the other session stopped outside its own folder.
    async def body():
        rig = rig_of(world, tmp_path)
        await rig.sessions.load_record(); await rig.sessions.poll_once()     # both recorded
        return rig, await rig.table.call("hide-all", {}, PAGE_CALLER)
    rig, answer = asyncio.run(body())
    assert answer["ok"] and answer["result"]["failed"] == [] and sorted(answer["result"]["hidden"]) == [HERE, GONE]
    assert rig.hub.state()["rows"] == []                                     # none is left
    assert sorted(world["ran"]()) == sorted([(["stop", GONE], world["home"]), (["stop", HERE], world["here"])])

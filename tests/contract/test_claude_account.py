"""Contract of `ClaudeCli.auth_status` and `ClaudeCli.login_argv` (the account's menu): the real adapter run
against a stand-in `claude` in a folder that is the whole PATH (the world of `test_claude_cli_checks.py`). The real
`claude` is never run and no login file is read. Every value the stand-in prints is made up.
"""
import asyncio                                                               # the adapter's coroutines
import json                                                                  # what `auth status` prints

import pytest                                                                # parametrised cases

from ade.adapters.claude import cli as cli_module                            # its bound, patched per test
from ade.adapters.claude.cli import ClaudeCli                                # under test
from ade.adapters.env import Env                                             # a made-up environment
from ade.model.command_line import CommandLine                               # a line and its folder
from tests.contract.standins import calls, gone, standin                     # stand-in programs

MADE_UP = "made-up@example.org"                                              # an address of no one
SIGNED_IN = {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty", "email": MADE_UP}
SIGNED_OUT = {"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty"}  # the probe's shape


@pytest.fixture
def world(tmp_path):
    """A stand-in folder (the whole PATH of the runs), a home the checks run from, a config folder, a record, and the
    real adapter over a made-up environment."""
    home = tmp_path / "home"                                                 # the checks' folder
    home.mkdir()                                                             # exists
    config = str(tmp_path / "config")                                        # Claude Code's config folder, made up
    env = Env({"PATH": str(tmp_path / "bin"), "HOME": str(home), "CLAUDE_CONFIG_DIR": config})
    return {"bin": tmp_path / "bin", "home": str(home.resolve()), "record": tmp_path / "record.jsonl",
            "config": config, "cli": ClaudeCli(env)}                         # the real adapter


def claude(world, **rule) -> None:
    """Write the stand-in `claude` with one behaviour for every call; it records `CLAUDE_CONFIG_DIR` as it sees it."""
    standin(world["bin"], "claude", record=world["record"], env_names=("CLAUDE_CONFIG_DIR",), **rule)


def status(world):
    """`auth_status` of the real adapter, from the home folder."""
    return asyncio.run(world["cli"].auth_status(world["home"]))              # the object, or None


@pytest.mark.parametrize("code, said", [(0, SIGNED_IN), (1, SIGNED_OUT)])
def test_the_two_documented_codes_give_the_object_run_in_the_folder_with_the_config_folder(world, code, said):
    # Catches: a signed-out answer (exit 1) read as a failure, an answer reduced or reworded, a check run from the
    # backend's folder, or a run that drops `CLAUDE_CONFIG_DIR` (it would read another account's login).
    claude(world, code=code, stdout=json.dumps(said) + "\n")                 # as Claude Code prints it
    assert status(world) == said                                             # the object, whole
    call = calls(world["record"])[0]                                         # the one run
    assert (call["argv"], call["cwd"], call["env"]) == (["auth", "status", "--json"], world["home"],
                                                        {"CLAUDE_CONFIG_DIR": world["config"]})


@pytest.mark.parametrize("rule", [{"code": 2, "stdout": json.dumps(SIGNED_IN)}, {"stdout": "made-up words\n"},
                                  {"stdout": json.dumps([MADE_UP])}, {"stdout_hex": "ff00"}])
def test_another_code_output_that_is_not_an_object_or_not_text_gives_none(world, rule):
    # Catches: an answer read from a run that failed, or a list, a sentence or broken bytes taken for the object.
    claude(world, **rule)                                                    # one way of being wrong
    assert status(world) is None                                             # unknown


def test_no_claude_gives_none(world):
    # Catches: an absent Claude Code raising into the Settings panel instead of the row saying «unknown».
    assert status(world) is None                                             # nothing on the PATH


def test_a_status_that_hangs_is_killed_and_gives_none(world, monkeypatch):
    # Catches: a Settings opening that waits forever on a `claude` that does not answer.
    monkeypatch.setattr(cli_module, "CHECK_TIMEOUT_S", 0.5)                  # a short bound for the test
    claude(world, sleep=60)                                                  # never answers in time
    assert status(world) is None and gone(calls(world["record"])[0]["pid"])  # bounded, reaped


def test_the_login_line_is_auth_login_in_its_folder_and_refuses_no_folder(world):
    # Catches: a login typed into a pty by the app (it builds the line only), the undocumented `claude "/login"`, or a
    # line with no folder (never apart).
    assert world["cli"].login_argv(world["home"]) == CommandLine(("claude", "auth", "login"), world["home"])
    with pytest.raises(ValueError):                                          # «the current folder» is no folder
        world["cli"].login_argv("")
    assert calls(world["record"]) == []                                      # nothing was run


@pytest.mark.parametrize("code, said", [(0, ""), (1, "made-up: nobody was signed in\n")])
def test_the_sign_out_is_auth_logout_run_for_this_folder_and_its_end_is_told(world, code, said):
    # Catches: a sign-out of another account than the one whose folder it is, one that waits for a key nobody can press,
    # an invented flag, or a refusal taken for done.
    claude(world, code=code, stderr=said)                                    # it ends by itself, either way
    ran = asyncio.run(world["cli"].logout(world["home"]))                    # as the second press runs it
    assert ran.code == code
    call, = calls(world["record"])                                           # one run, and no other
    assert (call["argv"], call["cwd"], call["env"]) == (["auth", "logout"], world["home"],
                                                        {"CLAUDE_CONFIG_DIR": world["config"]})

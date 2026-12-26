"""Contract of `ClaudeCli.version` and `ClaudeCli.login` (the first-run words): the real adapter run against a
stand-in `claude` in a folder that is the whole PATH (the pattern of `test_claude_cli.py`). The real `claude` is never
run. Every value the stand-ins print is made up."""
import asyncio                                                               # the adapter's coroutines
import json                                                                  # what `auth status` prints

import pytest                                                                # parametrised cases

from ade.adapters.claude import cli as cli_module                            # its bound, patched per test
from ade.adapters.claude.cli import ClaudeCli                                # under test
from ade.adapters.env import Env                                             # a made-up environment
from ade.model.command_line import CliError                                  # the typed failure
from tests.contract.standins import calls, gone, standin                     # stand-in programs

MADE_UP = "made-up-address@example.invalid"                                  # a value no check may return or keep
SIGNED_OUT = {"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty", "analyticsDisabled": False,
              "loginExpiresAt": None, "consoleProfileSignInOffered": True}   # the probe's shape, values made up
SIGNED_IN = {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty", "email": MADE_UP}


@pytest.fixture
def world(tmp_path):
    """A stand-in folder (the whole PATH of the runs), a home the checks run from, a record, and the real adapter over
    a made-up environment."""
    home = tmp_path / "home"                                                 # the list's folder: the checks' too
    home.mkdir()                                                             # exists
    env = Env({"PATH": str(tmp_path / "bin"), "HOME": str(home), "CLAUDE_CONFIG_DIR": str(tmp_path / "config")})
    return {"bin": tmp_path / "bin", "home": str(home.resolve()), "record": tmp_path / "record.jsonl",
            "cli": ClaudeCli(env)}                                           # the real adapter


def claude(world, **rule) -> None:
    """Write the stand-in `claude` with one behaviour for every call."""
    standin(world["bin"], "claude", record=world["record"], **rule)          # records each call


def login(world):
    """`login` of the real adapter, from the list's folder."""
    return asyncio.run(world["cli"].login(world["home"]))                    # True, False or None


def test_version_is_the_first_line_as_written_run_in_the_folder_given(world):
    # Catches: a version read from another line, a trimmed or reworded line, or a check run from the backend's folder.
    claude(world, stdout=" 2.1.332 (Claude Code)\nmade-up second line\n")    # two lines, a leading space
    assert asyncio.run(world["cli"].version(world["home"])) == " 2.1.332 (Claude Code)"  # the first, as written
    assert [(c["argv"], c["cwd"]) for c in calls(world["record"])] == [(["--version"], world["home"])]


def test_no_claude_on_the_path_is_cli_error_127(world):
    # Catches: an absent Claude Code read as «unknown» (no words) instead of the code the caller reads as absent.
    with pytest.raises(CliError) as raised:                                  # nothing to run
        asyncio.run(world["cli"].version(world["home"]))
    assert raised.value.result.code == 127                                   # as a shell says it


def test_a_claude_that_cannot_be_executed_is_cli_error_126(world):
    # Catches: a `claude` that is there but not executable read as «unknown» instead of absent.
    world["bin"].mkdir(parents=True, exist_ok=True)                          # the PATH's one folder
    (world["bin"] / "claude").write_text("made-up content\n", encoding="utf-8")  # no execute bit
    with pytest.raises(CliError) as raised:                                  # it cannot start
        asyncio.run(world["cli"].version(world["home"]))
    assert raised.value.result.code == 126                                   # as a shell says it


def test_a_version_that_fails_is_cli_error_with_its_own_code(world):
    # Catches: a failing `--version` returned as a line, or read as absent (127) when it ran and failed.
    claude(world, code=3, stdout="2.1.332 (Claude Code)\n", stderr="made-up failure\n")  # prints, then fails
    with pytest.raises(CliError) as raised:                                  # never a line
        asyncio.run(world["cli"].version(world["home"]))
    assert raised.value.result.code == 3                                     # its own code, not 127


def test_a_version_that_hangs_is_killed_and_cli_error_with_no_code(world, monkeypatch):
    # Catches: a start whose check waits forever on a `claude` that does not answer.
    monkeypatch.setattr(cli_module, "CHECK_TIMEOUT_S", 0.5)                  # a short bound for the test
    claude(world, sleep=60)                                                  # never answers in time
    with pytest.raises(CliError) as raised:                                  # bounded
        asyncio.run(world["cli"].version(world["home"]))
    assert raised.value.result.code is None and gone(calls(world["record"])[0]["pid"])  # timed out, reaped


def test_the_bound_is_ten_seconds():
    # Catches: a check that may hold a read for as long as a launch (120 s).
    assert cli_module.CHECK_TIMEOUT_S == 10.0                                # written out


def test_login_runs_auth_status_json_in_the_folder_given(world):
    # Catches: a sign-in read on another command (`auth status` prints text without `--json` on some versions).
    claude(world, code=0, stdout=json.dumps(SIGNED_IN, indent=2))            # signed in
    assert login(world) is True                                              # reduced
    assert [(c["argv"], c["cwd"]) for c in calls(world["record"])] == [(["auth", "status", "--json"], world["home"])]


@pytest.mark.parametrize("code, printed, expected", [
    (0, SIGNED_IN, True),                                                    # exit 0, loggedIn true
    (1, SIGNED_OUT, False),                                                  # the one signed-out answer
    (1, {**SIGNED_OUT, "authMethod": "api_key"}, None),                      # another way named
    (1, {**SIGNED_OUT, "apiProvider": "bedrock"}, None),                     # a cloud provider named
    (1, {**SIGNED_OUT, "apiKeySource": "ANTHROPIC_API_KEY"}, None),          # a key's source named
    (1, {"loggedIn": False}, None),                                          # nothing says which way: unknown
    (0, SIGNED_OUT, None),                                                   # exit and field disagree
    (1, SIGNED_IN, None),                                                    # (the other way round)
    (0, {**SIGNED_IN, "loggedIn": "true"}, None),                            # not a boolean
    (2, SIGNED_OUT, None),                                                   # another code
    (0, [SIGNED_IN], None),                                                  # not an object
])
def test_login_is_true_false_or_unknown(world, code, printed, expected):
    # Catches: «not signed in» said to a person signed in another way (an API key, a cloud provider), or exit 1 read
    # as an error that hides the signed-out answer.
    claude(world, code=code, stdout=json.dumps(printed, indent=2))           # pretty, as Claude Code prints it
    assert login(world) is expected                                          # the reduction


@pytest.mark.parametrize("rule", [{"code": 0, "stdout": f"logged in as {MADE_UP}\n"},  # text, not JSON
                                  {"code": 1, "stdout": ""},                 # nothing printed
                                  {"code": 0, "stdout_hex": "7bff7d"}],      # not UTF-8
                         ids=["text", "empty", "not-utf8"])
def test_login_output_that_is_not_that_json_is_unknown(world, rule):
    # Catches: a verdict guessed from output of another shape.
    claude(world, **rule)                                                    # another shape
    assert login(world) is None                                              # unknown


def test_login_with_no_claude_or_a_hang_is_unknown_and_raises_nothing(world, monkeypatch):
    # Catches: a check that raises at the start (and stops it), or waits forever.
    assert login(world) is None                                              # no `claude` on the PATH
    monkeypatch.setattr(cli_module, "CHECK_TIMEOUT_S", 0.5)                  # a short bound for the test
    claude(world, sleep=60, code=0, stdout=json.dumps(SIGNED_IN))            # never answers in time
    assert login(world) is None and gone(calls(world["record"])[0]["pid"])   # unknown, killed and reaped


def test_login_s_output_leaves_nothing_behind(world):
    # Catches: what `auth status` printed (an address, an organisation) kept in the result or in the adapter.
    claude(world, code=0, stdout=json.dumps({**SIGNED_IN, "orgName": "made-up organisation"}))  # values that must stay
    cli = world["cli"]                                                       # the real adapter
    result = asyncio.run(cli.login(world["home"]))                           # one read
    assert result is True and type(result) is bool                           # a boolean, nothing else
    assert MADE_UP not in repr(vars(cli)) and "made-up organisation" not in repr(vars(cli))  # nothing kept

"""The scenes `no_claude`, `old_claude` and `no_login`: what each scene's fake `claude` answers, read in
process. Nothing is served; no `claude` is run. The default fake answers a recent version, signed in."""
import asyncio                                                               # the fakes' coroutines

import pytest                                                                # an expected failure

from ade.model.command_line import CliError                                  # the absent case
from tests.fakes import app                                                  # the fake composition
from tests.fakes.scenes import no_claude, no_login, old_claude               # under test


def answers(tmp_path, scene):
    """The fake app's `claude`, after `scene` (None: the defaults): its version line or error, and its sign-in."""
    adapters = app.fake_adapters(tmp_path, home=app.FIXTURE_HOME)            # the app's fakes
    if scene is not None:                                                    # one of the three scenes
        scene.prepare(adapters, tmp_path)                                    # its changes
    return adapters.cli                                                      # its `claude`


def test_the_default_is_a_recent_claude_code_signed_in(tmp_path):
    # Catches: a default fake that would make every other check of the suite show a verdict.
    cli = answers(tmp_path, None)                                            # the defaults
    assert asyncio.run(cli.version("/home/user")) == "2.1.332 (Claude Code)"  # tested up to
    assert asyncio.run(cli.login("/home/user")) is True                      # signed in
    assert cli.checks == [("version", "/home/user"), ("login", "/home/user")] and cli.calls == []  # apart


def test_no_claude_cannot_start_the_check_nor_the_list(tmp_path):
    # Catches: a scene whose list still lists (the bar would then not show the verdict over a failure).
    cli = answers(tmp_path, no_claude)                                       # absent
    for call in (cli.version("/home/user"), cli.list_raw("/home/user")):     # both
        with pytest.raises(CliError) as raised:                              # cannot start
            asyncio.run(call)
        assert raised.value.result.code == 127                               # as a shell says it


def test_old_claude_lists_and_no_login_is_signed_out(tmp_path):
    # Catches: scenes that give the wrong verdict, or none.
    old = answers(tmp_path / "old", old_claude)                              # too old
    assert asyncio.run(old.version("/home/user")) == "2.1.300 (Claude Code)" and asyncio.run(old.list_raw("/home/user"))
    out = answers(tmp_path / "out", no_login)                                # signed out
    assert asyncio.run(out.login("/home/user")) is False and asyncio.run(out.list_raw("/home/user"))

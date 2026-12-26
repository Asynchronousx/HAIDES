"""Where the second host looks for Claude Code (`adapters/macos/claude_place`): every folder of the PATH first, as given,
then the two folders its installers use there. The rule is written out case by case; then the whole way, from the
environment of a program started from the desktop to a run, with a stand-in for `claude` in the test's own home."""
import asyncio                                                               # the adapter's reads are coroutines
import json                                                                  # what the stand-in prints
import os                                                                    # the default list; a stand-in's mode
from pathlib import Path                                                     # the home

import pytest                                                                # one case a PATH

from ade.adapters import host, hosted                                        # the environment, as the launcher gets it
from ade.adapters.claude.cli import ClaudeCli                                # who looks for `claude`, and runs it
from ade.adapters.env import Env                                             # the first host's environment
from ade.adapters.macos.claude_place import HOMEBREW, with_places            # under test

HOME = Path("/Users/user")                                                   # a made-up home
OURS = "/Users/user/.local/bin"                                              # the native installer's folder there


@pytest.mark.parametrize("path, want", [
    ("/usr/bin:/bin:/usr/sbin:/sbin", f"/usr/bin:/bin:/usr/sbin:/sbin:{OURS}:{HOMEBREW}"),  # started from the desktop
    (f"/opt/made/bin:{OURS}:/usr/bin", f"/opt/made/bin:{OURS}:/usr/bin:{HOMEBREW}"),  # one is there: at its own place
    (f"{HOMEBREW}:{OURS}", f"{HOMEBREW}:{OURS}"),                            # both are: as given
    (None, f"{os.defpath}:{OURS}:{HOMEBREW}"),                               # no PATH: where a program is looked for then
    ("", f":{OURS}:{HOMEBREW}"),                                             # an empty one: still the current folder
])
def test_the_installers_folders_come_after_the_persons_own(path, want):
    # Catches: a person's own `claude` passed over for another one, a folder named twice, or a session whose PATH lost
    # the entries it was given.
    assert with_places(path, HOME) == want                                   # the person's first, in their order
    assert HOMEBREW == Path("/opt/homebrew/bin")                             # as Homebrew's pages say


def test_every_other_variable_of_a_session_is_the_first_hosts():
    # Catches: a second host's session given something else than its PATH changed, or the launcher's own environment
    # (what the login shell gave) changed too.
    own = {"HOME": str(HOME), "PATH": "/usr/bin", "LANG": "C", "TERM_PROGRAM": "made", "CLAUDE_CODE_SESSION_ID": "made-up"}
    there = hosted.env(own, host.MACOS)                                      # as the launcher gets it
    assert there.pty_environment() == {**Env(own).pty_environment(), "PATH": f"/usr/bin:{OURS}:{HOMEBREW}"}
    assert there.environment() == own                                        # as given


def test_a_claude_in_the_native_installers_folder_is_found_and_run(tmp_path):
    # Catches: «Claude Code was not found» said to a person who has it, because the app was started from the desktop and
    # the login shell gave no answer: the program is looked for, and run, by the same PATH.
    program = tmp_path / ".local" / "bin" / "claude"                         # a stand-in, in the test's own home
    program.parent.mkdir(parents=True)                                       # the installer's folder
    program.write_text("#!/bin/sh\necho '[{\"made\": \"up\"}]'\n", encoding="utf-8")  # a list of one made-up entry
    program.chmod(0o755)                                                     # it may run
    cli = ClaudeCli(hosted.env({"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"}, host.MACOS))  # the short PATH
    assert asyncio.run(cli.installed_program()) == os.path.realpath(program)  # found
    assert asyncio.run(cli.list_raw(str(tmp_path))) == json.loads('[{"made": "up"}]')  # and run

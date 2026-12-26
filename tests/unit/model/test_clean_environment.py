"""The variables a described CLI starts with (`model/clean_environment`): the person's own, less what the app, its
package or a session around it put there. What leaks into a server stays there for days.
"""
from pathlib import Path                                                     # the files of the described CLIs

import pytest                                                                # one case per CLI

from ade.model.clean_environment import cleaned                              # under test
from ade.model.cli_description import parse                                  # the marks as the files give them

PERSON = {"HOME": "/home/made", "PATH": "/made/bin:/usr/bin", "LANG": "it_IT.UTF-8", "HTTPS_PROXY": "http://proxy:1",
          "OPENAI_API_KEY": "made-up", "CODEX_HOME": "/home/made/.codex-work", "PAGER": "less", "NO_COLOR": "1",
          "EDITOR": "vim", "AGENT": "mine"}                                  # a person's terminal: every word is theirs
APPIMAGE = {"APPIMAGE": "/home/made/HAIDES.AppImage", "APPDIR": "/tmp/.mount_HAIDEx", "ARGV0": "HAIDES",
            "OWD": "/home/made"}                                             # as its runtime sets them
FOLDER = Path(__file__).resolve().parents[3] / "ade" / "clis"                # beside the code
MARKS = {path.stem: parse(path.read_text(encoding="utf-8"), path.stem).marks for path in FOLDER.glob("*.toml")}


def test_a_persons_own_environment_is_given_whole():
    """Nothing of the app in it, no session around it: every variable stays, a key and a `NO_COLOR` too, and the
    mapping given is not the one returned."""
    # Catches: a CLI that starts otherwise than in the person's own terminal: signed out because its key was taken for
    # a leak, or without their pager.
    got = cleaned(PERSON, MARKS.values())                                    # the marks of every CLI there is
    assert got == PERSON and got is not PERSON


def test_the_package_and_the_app_leave_nothing():
    """The AppImage's four variables, the window's words to the app, the secret of one terminal."""
    # Catches: a server that runs for days with `APPDIR` pointing at a folder that went with the app.
    ours = {"ADE_SHELL_BACKEND": '["x"]', "OSC7577_TOKEN": "a-secret-of-one-terminal"}  # the app's own
    assert cleaned({**PERSON, **APPIMAGE, **ours}, MARKS.values()) == PERSON


@pytest.mark.parametrize("name", sorted(MARKS))
def test_nothing_of_a_session_the_app_was_started_from(name):
    """The app started by a command of a session of this CLI: every name of its group is gone, no other's is."""
    # Catches: a server that takes itself for a part of the session whose command started the app.
    inside = {variable: "x" for variable in MARKS[name]}                     # as that command has them
    got = cleaned({"HOME": "/home/made", "EDITOR": "vim", **inside}, MARKS.values())
    assert got == {"HOME": "/home/made", "EDITOR": "vim"}


def test_a_group_goes_only_with_its_first():
    """The first name is the session's. Without it the others are the person's; an empty group says nothing."""
    # Catches: a person's `PAGER` lost because a CLI sets one too.
    marks = (("MADEUP_SESSION_ID", "PAGER", "AGENT"), ())                    # one group, and one that is empty
    assert cleaned({"PAGER": "less", "AGENT": "mine"}, marks) == {"PAGER": "less", "AGENT": "mine"}
    assert cleaned({"PAGER": "cat", "AGENT": "1", "MADEUP_SESSION_ID": "", "A": "b"}, marks) == {"A": "b"}  # set, empty

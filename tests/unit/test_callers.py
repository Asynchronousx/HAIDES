"""Whose call it is (`adapters/callers`): the variables that a CLI sets for the commands of its sessions."""
import pytest                                                                # each CLI's

from ade.adapters.callers import LONGEST, session_variables                  # under test
from ade.adapters.descriptions import Descriptions                           # the files of the app itself
from ade.adapters.env import CALLER_VARIABLE                                 # Claude Code's
from tests.fakes.env import FakeEnv                                          # a made-up environment


class With(FakeEnv):
    """A made-up environment with these variables besides."""

    def __init__(self, root, **more):
        """`more`: names and values."""
        super().__init__(root, session_id=more.pop(CALLER_VARIABLE, None))
        self.more = more

    def environment(self):
        """What a command of a session is run with."""
        return {**super().environment(), **self.more}


def test_a_terminal_of_the_persons_own_has_none(tmp_path):
    """Nothing is made up, and an empty variable names nobody."""
    assert session_variables(With(tmp_path)) == {} == session_variables(With(tmp_path, CODEX_SESSION_ID="", AGENT=""))


@pytest.mark.parametrize("name", ["CODEX_SESSION_ID", "OPENCODE_SESSION_ID", "PI_SESSION_ID",
                                  "ANTIGRAVITY_CONVERSATION_ID", "CLAUDECODE", "AI_AGENT", "AGENT"])
def test_a_session_of_any_cli_is_one(tmp_path, name):
    """Those that a file describes, and one that HAIDES does not know but says that it is an agent."""
    assert session_variables(With(tmp_path, **{name: "made-up"})) == {name: "made-up"}


def test_every_described_cli_names_the_variable_that_tells_its_session(tmp_path):
    """The first of its marks, whichever file it comes from; Claude Code inside Codex shows both."""
    named = [one.marks[0] for one in Descriptions(FakeEnv(tmp_path)).now().good]
    assert len(named) >= 4 and all(named)
    around = {CALLER_VARIABLE: "one", "CODEX_SESSION_ID": "x" * 999}
    assert session_variables(With(tmp_path, **around)) == {CALLER_VARIABLE: "one", "CODEX_SESSION_ID": "x" * LONGEST}

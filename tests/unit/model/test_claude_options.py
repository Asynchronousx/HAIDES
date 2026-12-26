"""Everything else a session of Claude Code was started with, when it goes on in another account
(`model/claude/options`): all of it given again on the first arrival, compared on a later one; an option that restricts
is never lost there unsaid, and one that allows more never gained."""
import json                                                                  # inline settings

import pytest                                                                # the table

from ade.model.claude.options import given, more, unlike, worded             # the rules
from ade.model.claude.standing import careful                                # the mode
from ade.model.settings import launch_settings                               # the app's own inline settings

OURS = ["--settings", json.dumps(launch_settings("dark", True))]             # as a start of the app gives them
# as kept; as given again; does its loss let it do more there; does its gain
TABLE = [(["--disallowedTools", "Bash", "Edit"], ["--disallowedTools", "Bash", "Edit"], True, False),
         (["--disallowed-tools=Bash"], ["--disallowedTools", "Bash"], True, False),
         (["--strict-mcp-config"], ["--strict-mcp-config"], True, False),
         (["--append-system-prompt=- ask first"], ["--append-system-prompt=- ask first"], True, True),
         (["--settings", '{"permissions":{"deny":["Bash"]}}'], ["--settings", '{"permissions":{"deny":["Bash"]}}'], True, True),
         (["--tools", "Read"], ["--tools", "Read"], True, True),
         (["--of-a-later-version", "x"], ["--of-a-later-version", "x"], True, True),
         (["--allowedTools=Read,Grep"], ["--allowedTools", "Read,Grep"], False, True),
         (["--add-dir", "/a", "/b"], ["--add-dir", "/a", "/b"], False, True),
         (["--allow-dangerously-skip-permissions"], ["--allow-dangerously-skip-permissions"], False, True),
         (["--verbose"], ["--verbose"], False, False)]


@pytest.mark.parametrize("kept, again, lost, gained", TABLE, ids=[one[0][0] for one in TABLE])
def test_each_option_on_the_first_arrival_and_on_a_later_one(kept, again, lost, gained):
    """Among the words that are read or said elsewhere."""
    found = more(["--name", "one", "--permission-mode", "plan", *kept, "--model=haiku", "--effort", "low", *OURS])
    assert list(given(found)) == again                                       # nothing else, and all of it
    assert [bool(wider) for wider, _ in (unlike(found, ()), unlike((), found), unlike(found, found))] == [lost, gained, False]


def test_what_is_not_known_is_never_taken_for_nothing():
    """Another shape than a list of words; a file that names no option is known to name none."""
    assert more(None) == more([]) == () and more({}) is None and more(["x", "--verbose"]) is None and more([1]) is None


def test_no_value_that_may_be_a_secret_is_said():
    """Which tools and folders are; an address of a server is not."""
    assert worded(("--disallowedTools", "Bash")) == "--disallowedTools Bash" and worded(("--mcp-config", "{k}")) == "--mcp-config"


@pytest.mark.parametrize("job, text, stands, other", [
    ("plan", "acceptEdits", "plan", "acceptEdits"), ("acceptEdits", "plan", "plan", "acceptEdits"),
    ("auto", "default", "default", "auto"), (None, "acceptEdits", "acceptEdits", None), ("plan", None, "plan", None),
    (None, None, "default", None), ("bypassPermissions", "auto", "auto", "bypassPermissions"),
    ("of a later version", "acceptEdits", "default", "acceptEdits"), ("plan", "plan", "plan", None)])
def test_of_two_words_on_its_mode_the_more_careful_one_counts(job, text, stands, other):
    """After a hard kill only one of the two places has heard of the last change."""
    assert careful(job, text) == (stands, other)

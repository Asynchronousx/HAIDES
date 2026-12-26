"""Whether a session runs an older Claude Code than the one installed (`model/behind`): two program paths in, the
words of the key menu's `restart to update` out. Every path is made up; every expected word is written out here."""
import pytest                                                                # one case a row

from ade.model.behind import behind                                          # under test

VERSIONS = "/home/user/.local/share/claude/versions"                         # where each version is a file (made up)
OLD, NEW = f"{VERSIONS}/2.1.346", f"{VERSIONS}/2.1.347"                      # one older, one installed
WORDS = "runs Claude Code 2.1.346; 2.1.347 is installed"                     # the words for the two


@pytest.mark.parametrize("running, installed, expected", [
    (OLD, NEW, WORDS),                                                       # older: the words
    (NEW, NEW, ""),                                                          # equal: nothing
    (NEW, OLD, ""),                                                          # newer than the installed: nothing
    (f"{OLD} (deleted)", NEW, WORDS),                                        # its file removed since: still older
    (OLD, f"{NEW} (deleted)", WORDS),                                        # the same suffix on the other side
    ("/usr/lib/node_modules/.bin/node", NEW, ""),                            # a path with no version (`node`)
    ("/home/user/.npm/claude-code/cli.js", NEW, ""),                         # nor `cli.js`
    (OLD, "/home/user/.local/bin/claude", ""),                               # an installed path with no version
    (None, NEW, ""),                                                         # unread on the running side
    (OLD, None, ""),                                                         # unread on the installed side
    (None, None, ""),                                                        # neither
    ("", NEW, ""),                                                           # an empty path names nothing
    (f"{VERSIONS}/2.1.99", f"{VERSIONS}/2.1.100", "runs Claude Code 2.1.99; 2.1.100 is installed"),  # by numbers
    (f"{VERSIONS}/2.1.100", f"{VERSIONS}/2.1.99", ""),                       # never as text («2.1.99» > «2.1.100»)
    (f"{VERSIONS}/2.1", f"{VERSIONS}/2.1.1", "runs Claude Code 2.1; 2.1.1 is installed"),  # two numbers against three
    (f"{VERSIONS}/2.1", f"{VERSIONS}/2.1.0", ""),                            # 2.1 is 2.1.0: equal
    (f"{VERSIONS}/2.1.3.4", f"{VERSIONS}/2.1.3.5", "runs Claude Code 2.1.3.4; 2.1.3.5 is installed"),  # four
    (f"{VERSIONS}/2", f"{VERSIONS}/3", ""),                                  # one number is no version
    (f"{VERSIONS}/1.2.3.4.5", f"{VERSIONS}/1.2.3.4.6", ""),                  # five numbers is none
    (f"{VERSIONS}/2.1.x", NEW, ""),                                          # a part that is not a whole number
    (f"{VERSIONS}/2.1.346-beta", NEW, ""),                                   # a suffix glued to the number
])
def test_the_words_only_for_a_lower_version_on_both_readable_sides(running, installed, expected):
    # Catches: words for an equal, newer or unreadable version; a comparison as text; a ` (deleted)` that hides one.
    assert behind(running, installed, "Claude Code") == expected             # one assertion a row


def test_the_words_name_the_cli_the_session_runs_on():
    # Catches: another CLI's session said to run Claude Code.
    assert behind(OLD, NEW, "Made-up CLI") == "runs Made-up CLI 2.1.346; 2.1.347 is installed"
    assert behind(NEW, NEW, "Made-up CLI") == ""                             # nothing to update

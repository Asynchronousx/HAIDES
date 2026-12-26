"""What is kept of the starts a person made (`model/starts`): the last one at the end of each list, no more than so
many, and a file's content read back. Every expected value is written out here.
"""
import pytest                                                                # damaged contents

from ade.model.starts import ACCOUNTS_MAX, FOLDERS_MAX, LastChoice, Starts, parsed, stored  # under test

WORK = LastChoice("opus", "high")                                            # what a start ran with
KEPT = Starts((("/home/user/p", "claude@work"), ("/home/user/q", "")), (("claude@work", WORK),))
DATA = {"version": 1,
        "folders": [{"folder": "/home/user/p", "source": "claude@work"}, {"folder": "/home/user/q", "source": ""}],
        "accounts": [{"source": "claude@work", "model": "opus", "effort": "high"}]}  # the same, in the file


def test_a_start_puts_its_folder_and_its_account_last():
    # Catches: the last account used taken for an older one, a folder kept twice, or one choice kept for all accounts.
    after = KEPT.after("/home/user/p", "codex", LastChoice("made-up-5"))
    assert after.folders == (("/home/user/q", ""), ("/home/user/p", "codex"))
    assert after.accounts == (("claude@work", WORK), ("codex", LastChoice("made-up-5", None)))
    again = after.after("/r", "claude@work", LastChoice())                   # left to its CLI this time
    assert again.accounts == (("codex", LastChoice("made-up-5", None)), ("claude@work", LastChoice(None, None)))
    assert KEPT.after("/r", "", None).accounts == KEPT.accounts              # its choice is kept elsewhere
    assert (after.choice("codex").model, after.choice("claude@home")) == ("made-up-5", LastChoice(None, None))


def test_no_more_than_so_many_are_kept_and_the_oldest_leaves():
    # Catches: a file that grows for ever, or one that loses what was used last.
    starts = Starts()
    for n in range(310):
        starts = starts.after(f"/f{n}", f"codex@{n % 105}", LastChoice(str(n)))
    assert (len(starts.folders), starts.folders[0][0], starts.folders[-1][0]) == (300, "/f10", "/f309")
    assert (len(starts.accounts), starts.accounts[-1]) == (100, ("codex@99", LastChoice("309")))
    assert (FOLDERS_MAX, ACCOUNTS_MAX) == (300, 100)
    longer = {**DATA, "folders": [{"folder": f"/f{n}", "source": ""} for n in range(301)]}
    assert parsed(longer).folders[0] == ("/f1", "") and len(parsed(longer).folders) == 300  # a longer file


def test_what_is_written_is_what_is_read():
    # Catches: an order lost on the way, or a field nobody reads back.
    assert stored(KEPT) == DATA and parsed(DATA) == KEPT
    assert parsed({**DATA, "more": 1, "accounts": [{"source": "codex", "later": True}]}).accounts == (
        ("codex", LastChoice(None, None)),)                                  # a later version's fields are passed over
    with pytest.raises(ValueError, match="no folder in"):
        stored(Starts((("", "codex"),)))                                     # what could not be read again


@pytest.mark.parametrize("data, why", [
    ([], "another version or shape"), ({**DATA, "version": 2}, "another version or shape"),
    ({"version": 1, "folders": []}, "accounts is not a list of objects"),
    ({**DATA, "folders": {}}, "folders is not a list of objects"), ({**DATA, "folders": ["/x"]}, "folders is not a"),
    ({**DATA, "folders": [{"folder": 3, "source": ""}]}, "no folder in"),
    ({**DATA, "folders": [{"folder": "/x"}]}, "not the id of an account in"),
    ({**DATA, "folders": [{"folder": "/x", "source": "a/b"}]}, "not the id of an account in"),
    ({**DATA, "accounts": [{"source": "codex", "model": ""}]}, "no model in"),
    ({**DATA, "accounts": [{"source": "codex", "effort": 3}]}, "no effort in"),
])
def test_anything_else_is_refused_in_words(data, why):
    # Catches: a damaged file read by a guess.
    with pytest.raises(ValueError, match=why):
        parsed(data)

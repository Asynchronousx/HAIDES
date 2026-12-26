"""An account's name, folder and id (`model/accounts`), and what is said of the credentials it does not run with. Pure.
Would catch: two accounts one name could mean, a folder of one account read as another's, a folder looked for wherever a
session works, two accounts whose sessions share a key or a file, or a session taken for one of another account.
"""
from itertools import islice                                                 # the first few ids

import pytest                                                                # one case a refusal

from ade.model.accounts import NAME_MAX, folder_of, free_folder, ids, name_of, not_given  # under test
from ade.model.path_form import LINUX, WINDOWS                               # two systems' paths
from ade.model.source import is_id                                           # what an id may be

HOME = "/home/u/.claude"                                                     # the default account's folder
HELD = {"Claude Code": HOME, "work": "/data/work"}                           # whose each folder is


def test_a_name_is_kept_as_it_is_read():
    """Its spaces folded, its letters as typed, up to the last character that fits."""
    assert name_of("  Società   Rossi ", ["work"]) == "Società Rossi"
    assert name_of("a" * NAME_MAX, []) == "a" * NAME_MAX
    assert name_of("  \t \n", ["", "work"]) == ""                            # none at all is no name that is taken


@pytest.mark.parametrize("typed, says", [
    ("a" * (NAME_MAX + 1), "at most 40 characters"), ("wo\u200brk", "characters that can be read"),
    ("wo\x1b[31mrk", "characters that can be read"),
    ("WORK", "there is an account called WORK already"), ("claude  code", "there is an account called claude code")])
def test_a_name_nobody_could_tell_apart_is_refused(typed, says):
    """Too long, holding what cannot be seen, or one that is taken whatever the case."""
    with pytest.raises(ValueError) as raised:
        name_of(typed, ["work", "Claude Code", "claude@work"])
    assert says in str(raised.value)


@pytest.mark.parametrize("typed, host, kept", [
    ("/home/u/.claude-work", LINUX, "/home/u/.claude-work"), (" /home/u/w/ ", LINUX, "/home/u/w"),
    ("C:\\Users\\u\\w\\", WINDOWS, "C:/Users/u/w"), ("c:/Users/u/w", WINDOWS, "C:/Users/u/w")])
def test_a_folder_is_kept_in_the_one_form_of_a_path(typed, host, kept):
    """No space around it, no last slash, and the third system's path in the app's own form."""
    assert folder_of(typed, host) == kept


@pytest.mark.parametrize("typed, host", [
    ("", LINUX), (" ", LINUX), ("work", LINUX), ("./work", LINUX), ("~/work", LINUX), ("~", LINUX),
    ("work", WINDOWS), ("C:work", WINDOWS), ("\\work", WINDOWS), ("/work", WINDOWS),
    ("\\\\server\\share\\work", WINDOWS), ("\\\\?\\pipe\\work", WINDOWS), ("C:\\work\\NUL", WINDOWS)])
def test_a_folder_that_is_no_one_place_on_this_machine_is_refused(typed, host):
    """A relative path would be another folder in each session; `~` is not read; another machine, or a device."""
    with pytest.raises(ValueError, match="folder"):
        folder_of(typed, host)


@pytest.mark.parametrize("folder, host, held, says", [
    (HOME, LINUX, HELD, "that folder is the account Claude Code already"),
    ("/data/work", LINUX, HELD, "that folder is the account work already"),
    ("/data/work/projects/one", LINUX, HELD, "that folder is inside the folder of the account work: /data/work"),
    ("/home/u", LINUX, HELD, "the folder of the account Claude Code is inside that folder: /home/u/.claude"),
    ("/", LINUX, HELD, "is inside that folder"),
    ("C:/USERS/u/.Claude", WINDOWS, {"Claude Code": "C:/Users/u/.claude"}, "that folder is the account Claude Code")])
def test_a_folder_that_is_another_account_s_in_any_way_is_refused(folder, host, held, says):
    """The very one, one in it, one around it, in the spelling its system reads as the same: the account is named."""
    with pytest.raises(ValueError) as raised:
        free_folder(folder, held, host)
    assert says in str(raised.value)


@pytest.mark.parametrize("folder", ["/home/u/.claude-work", "/data/work2", "/dat/work"])
def test_a_folder_beside_another_is_nobody_s(folder):
    """A name that begins as another's is no folder in it."""
    assert free_folder(folder, HELD) is None


@pytest.mark.parametrize("name, first", [
    ("work", "claude@work"), ("Società Rossi", "claude@societa-rossi"), ("a/b\\c..d", "claude@a-b-c-d"),
    ("日本", "claude@account"), ("--", "claude@account"), ("A" * NAME_MAX, "claude@" + "a" * NAME_MAX)])
def test_an_id_says_which_account_in_letters_a_file_can_bear(name, first):
    """The plainest first, then numbered: never the default's, never two alike, each one an id."""
    made = list(islice(ids("claude", name), 3))
    assert made == [first, f"{first}-2", f"{first}-3"] and all(map(is_id, made))
    every = list(ids("claude", name))
    assert len(set(every)) == len(every) > 900


def test_a_credential_taken_out_is_said_by_its_name_alone():
    """Nothing when none was set."""
    assert not_given(()) is None
    assert not_given(("ONE", "TWO")) == ("ONE, TWO: set where HAIDES was started, and not given to this account, which "
                                         "runs on its own login")

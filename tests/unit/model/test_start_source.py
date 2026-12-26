"""Which account New session starts with in a folder, and whether the person has to say it first (`model/start_source`):
the three cases of the study in their order, each on made-up accounts. Every expected value is written out here.
"""
import pytest                                                                # one case each

from ade.model.source import LINE, Capabilities, Source                      # an account
from ade.model.path_form import WINDOWS                                      # the system with drives
from ade.model.start_source import standing, start_source                    # under test

HERE, THERE = "/home/user/p", "/home/user/q"                                 # two repositories


def one(id: str, cli: str = "claude") -> Source:
    """An account of the CLI `cli`."""
    return Source(id, cli, cli.title(), None, Capabilities(open=LINE))


OURS, WORK, CODEX = one(""), one("claude@work"), one("codex", "codex")
TWO, APART = (OURS, WORK), (OURS, CODEX)                                     # one CLI twice; two CLIs, once each


@pytest.mark.parametrize("used, sources, narrowed, answer", [
    # 1. The folder was used before: its last account, whatever the list shows and whatever was used since elsewhere.
    ([(HERE, "claude@work"), (THERE, "")], TWO, None, ("claude@work", False)),
    ([(HERE, "claude@work"), (THERE, "")], TWO, "", ("claude@work", False)),
    ([(HERE, "")], TWO, "claude@work", ("", False)),
    ([(HERE, "codex")], APART, None, ("codex", False)),
    # 2. It never was, and there is no doubt: the last one anywhere, or the one the app runs on.
    ([], APART, None, ("", False)),
    ([(THERE, "codex")], APART, None, ("codex", False)),
    ([(THERE, "codex"), ("/r", "")], APART, None, ("", False)),
    ([(THERE, "codex")], APART, "codex", ("codex", False)),
    ([], APART, "", ("", False)),
    # 3. It never was, and a CLI has two accounts: the person, with the last one chosen, or the one the list shows.
    ([], TWO, None, ("", True)),
    ([(THERE, "claude@work")], TWO, None, ("claude@work", True)),
    ([(THERE, "claude@work")], TWO, "", ("", True)),
    ([(THERE, "claude@work")], TWO, "claude@work", ("claude@work", True)),
    ([(THERE, "codex")], (*APART, WORK), None, ("codex", True)),
    # 3. Or the list shows alone another one than the last used.
    ([(THERE, "codex")], APART, "", ("", True)),
    ([], APART, "codex", ("codex", True)),
])
def test_the_three_cases_in_their_order(used, sources, narrowed, answer):
    # Catches: an account chosen for somebody who has two, or a question where nothing is in doubt.
    assert start_source(HERE, used, sources, {source.id for source in sources}, narrowed) == answer


@pytest.mark.parametrize("used, sources, usable, answer", [
    ([(HERE, "claude@work")], (OURS, CODEX), {"", "codex"}, ("", False)),    # it was forgotten
    ([(HERE, "codex")], APART, {""}, ("", False)),                           # nobody is signed in to it
    ([(THERE, ""), (HERE, "codex")], (*APART, WORK), {"", "claude@work"}, ("", True)),  # the last that works
    ([(THERE, "codex"), (HERE, "")], APART, {"codex"}, ("codex", False)),    # nor to the app's own
    ([(THERE, "claude@gone"), ("/r", "codex")], APART, {""}, ("", False)),   # none of those used works
])
def test_an_account_that_is_gone_or_does_not_work_counts_as_never_used(used, sources, usable, answer):
    # Catches: a panel that opens on an account where nothing can start, though another works.
    assert start_source(HERE, used, sources, usable, None) == answer


@pytest.mark.parametrize("folder, common, kept", [
    ("/home/user/p", "/home/user/p/.git", "/home/user/p"), ("/elsewhere/side/new", "/home/user/p/.git", "/home/user/p"),
    ("/home/user/one", "/home/user/p.git", "/home/user/p.git"),              # a bare one's worktree
    ("/home/user/p/theirs", "/home/user/p/.git/modules/theirs", "/home/user/p/.git/modules/theirs"),
    ("/home/user/notes", None, "/home/user/notes"), ("/", "/.git", "/")])
def test_one_folder_is_kept_for_a_whole_repository(folder, common, kept):
    # Catches: a person asked again in each worktree, or because the session they started made the folder a repository.
    assert standing(folder, common) == kept
    assert standing("C:/side", "C:/.git", WINDOWS) == "C:/"                  # a drive's root stays one


def test_the_one_the_list_shows_alone_is_likely_though_it_does_not_work():
    # Catches: a person who looks at one account's sessions sent to another one without a word.
    assert start_source(HERE, [(THERE, "")], APART, {""}, "codex") == ("codex", True)


@pytest.mark.parametrize("used, sources, narrowed, chosen, likely", [
    ([], APART, None, None, ""), ([(HERE, ""), (THERE, "codex")], APART, None, None, "codex"),  # the last of all
    ([(THERE, "claude@work")], TWO, None, None, "claude@work"),              # a CLI with two accounts
    ([(THERE, "")], APART, "codex", None, "codex"),                          # the one the list shows alone
    ([(THERE, "codex")], APART, None, "", ""),                               # the default one
])
def test_with_no_folder_yet_the_likely_one_is_said_and_nobody_is_asked(used, sources, narrowed, chosen, likely):
    # Catches: a panel with no folder that says no account, or that asks which before there is a folder it is about.
    assert start_source(None, used, sources, {one.id for one in sources}, narrowed, chosen) == (likely, False)


@pytest.mark.parametrize("used, narrowed, chosen, answer", [
    ([(HERE, "claude@work")], None, "codex", ("codex", False)),              # over the folder's own
    ([(HERE, "claude@work")], None, "", ("", False)),                        # the app's own account is one like any
    ([], None, "claude@work", ("claude@work", False)),                       # a new folder: nobody is asked
    ([], "codex", "claude@work", ("claude@work", False)),                    # over a list that shows one alone
    ([(HERE, "claude@work")], None, "claude@gone", ("claude@work", False)),  # it left: as if there were none
    ([], None, None, ("", True)),                                            # none
])
def test_the_default_account_goes_before_everything(used, narrowed, chosen, answer):
    # Catches: a default that a folder or a narrowed list takes the place of, or one that left and is started on.
    sources = (*APART, WORK)
    for usable in ({"", "codex", "claude@work"}, {"", "claude@work"}):       # signed out, it stays chosen
        assert start_source(HERE, used, sources, usable, narrowed, chosen) == answer

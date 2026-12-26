"""What a page is told of the coding CLIs (`model/source_state`, `model/state.with_source`): who each one is, the sign
that stands for it and what it offers, one alone as well as several. Would catch: a page with Claude Code alone that has
no sign for its rows, a control drawn for a CLI that has no such thing, a row whose CLI is not said, two CLIs that a page
cannot tell apart.
"""
from dataclasses import replace                                              # one ability less

import pytest                                                                # one case an ability

from ade.adapters.claude.source import CAN, SIGN                             # what Claude Code offers; its drawing
from ade.model.claude.entry import row_from_entry                            # a row, from an entry
from ade.model.source import ACTS, LINE, Capabilities, Source                # who it is, and what it can do
from ade.model.source_state import source_words, sources_state               # under test
from ade.model.session import WORDS_ASLEEP                                   # a row of the app's record
from ade.model.state import row_state, with_source                           # a row as pushed; under test

CLAUDE = Source("", "claude", "Claude Code", None, CAN, SIGN)                # the default source
OTHER = Source("made-up", "made-up", "Made-up CLI", "/made-up-home", Capabilities(LINE))  # it opens sessions, no more
WORK = replace(CLAUDE, id="claude@work", label="Claude Code (work)", home="/work", account="work",
               cli_label="Claude Code")                                      # the same CLI, on one more account
ALL = ["account", "agent_view", "carry", "delete", "leads", "logout", "pages", "told", "worktree"]     # what the page draws by an ability alone
FIRST = {"id": "", "label": "Claude Code", "can": ALL, "cli": "claude", "account": "", "name": "Claude Code",
         "sign": SIGN}                                                       # as pushed, alone or beside another source
SECOND = {"id": "made-up", "label": "Made-up CLI", "can": [], "cli": "made-up", "account": "", "name": "Made-up CLI",
          "letter": "M"}                                                     # nobody drew a sign for it
RUNNING = row_from_entry({"id": "0000000a", "kind": "background", "cwd": "/home/user/project-1", "pid": 4242,
                          "startedAt": 1794508000000, "sessionId": "00000000-0000-4000-8000-00000000000a",
                          "name": "made-up name", "state": "working", "status": "busy"})  # every act applies to it
DRAWN = row_state(RUNNING, 1, "~/project-1", 1_800_000_000.0)                # as pushed, before its CLI is asked


def test_one_cli_alone_is_told_with_its_sign_and_its_rows_do_not_repeat_it():
    """Every row has its sign, with Claude Code alone too; whose a row is, the default source's never say."""
    # Catches: a page that is told of a CLI only once a second one is there, and so draws no sign.
    assert sources_state([CLAUDE]) == [FIRST]
    assert with_source(DRAWN, CLAUDE) == DRAWN and "source" not in with_source(DRAWN, CLAUDE)


@pytest.mark.parametrize("without, left", [
    ({"account": False}, ALL[1:]), ({"agent_view": False}, ALL[:1] + ALL[2:]), ({"pages": False}, ALL[:6] + ALL[7:]),
    *((({"acts": ACTS - {"delete"}} if one == "delete" else {one: False}), [word for word in ALL if word != one])
      for one in ("carry", "delete", "leads", "logout", "told", "worktree"))])
def test_a_cli_that_lacks_one_of_them_says_the_others(without, left):
    """Alone, and lacking one thing the page draws: the page is told what is there."""
    said = sources_state([replace(CLAUDE, can=replace(CAN, **without))])
    assert said == [{**FIRST, "can": left}]


def test_two_clis_are_both_told_the_default_one_first():
    """Each by its name, what it offers of what the page draws, and what tells it from the other; what shows by itself
    is not repeated."""
    assert sources_state([CLAUDE, OTHER]) == [FIRST, SECOND]
    drawn = sources_state([CLAUDE, replace(OTHER, sign="M4 12h6")])[1]
    assert drawn["sign"] == "M4 12h6" and not {"letter", "line"} & set(drawn)  # it has one of its own
    both = sources_state([CLAUDE, replace(OTHER, sign="0,3f 0", line="M4 12h6")])[1]
    assert (both["sign"], both["line"]) == ("0,3f 0", "M4 12h6")             # Catches: the line kept back: cells in minimal


def test_what_starts_a_session_is_told_where_the_command_alone_does_not_say_it():
    """As a person would type it, for each account of its CLI."""
    # Catches: a launch line that begins with a word its CLI was never given, or with nothing.
    long = replace(CLAUDE, runs="claude --bg")
    told = [one.get("runs") for one in sources_state([long, replace(WORK, runs=long.runs), OTHER])]
    assert told == ["claude --bg", "claude --bg", None]


def test_the_accounts_of_one_cli_say_its_name_and_its_sign_once():
    """Each says which CLI it is and what its person calls it; the first one says the rest for all of them."""
    # Catches: «Claude Code (work)» drawn as a CLI's name, a second account taken for a second CLI.
    usual, work, other = sources_state([CLAUDE, WORK, OTHER])
    assert (usual, other) == (FIRST, SECOND)
    assert work == {"id": "claude@work", "label": "Claude Code (work)", "can": ALL, "cli": "claude", "account": "work"}


def test_the_first_account_of_a_cli_that_joined_under_a_name_leaves_the_cli_its_own():
    """Codex added as «home», with no other account of it: the CLI is Codex, and the account is home."""
    # Catches: «Made-up CLI (home)» for the CLI, and «home» said twice beside it.
    home = replace(OTHER, label="Made-up CLI (home)", account="home", cli_label="Made-up CLI")
    assert sources_state([CLAUDE, home])[1] == {**SECOND, "label": "Made-up CLI (home)", "account": "home"}


def test_an_account_called_as_its_cli_is_has_no_name_of_its_own():
    """A CLI that joined by its own name, whatever its capitals: «codex · codex» would say one thing twice."""
    called = replace(OTHER, account="Made-up CLI", cli_label="Made-up CLI")
    assert sources_state([CLAUDE, called])[1] == SECOND


def test_two_clis_without_a_drawing_have_two_letters():
    """In the order a person sees them; a CLI's second account takes no letter from another."""
    # Catches: «m» on the rows of two CLIs, and a letter used up by an account that shows none.
    again, mine = replace(OTHER, id="made-up@b", account="b", cli_label="Made-up CLI"), replace(OTHER, id="x", cli="mx")
    said = sources_state([CLAUDE, OTHER, again, mine])
    assert [one.get("letter") for one in said] == [None, "M", None, "X"]


def test_the_one_that_is_left_says_what_it_said_beside_another():
    """The second one's account was forgotten, or its CLI has no other any more: nothing about the first is new."""
    # Catches: a CLI whose sign or name goes, or changes, with the account beside it.
    assert sources_state([CLAUDE, OTHER])[:1] == sources_state([CLAUDE, WORK])[:1] == sources_state([CLAUDE]) == [FIRST]
    assert sources_state([OTHER]) == [SECOND]                                # one without a drawing has its letter alone


def test_the_number_of_an_accounts_models_is_told_once_it_has_one():
    """Beside what that account offers, and with one CLI alone as well: a page that asked for its models would never
    learn otherwise that they are others. A first answer has none: nobody has an older one."""
    assert sources_state([CLAUDE, OTHER], numbers={"": 0, "made-up": 2}) == [FIRST, {**SECOND, "models": 2}]
    assert sources_state([CLAUDE], numbers={"": 1}) == [{**FIRST, "models": 1}]
    assert sources_state([CLAUDE], numbers={"": 0}) == [FIRST]


def test_what_an_account_lacks_stands_beside_its_name_alone():
    """A word of its own for a page to draw where it names that account: never a line of what the check said, and
    nothing beside the others."""
    # Catches: every account called signed out because one is; a key that is always there, and says nothing.
    told = sources_state([CLAUDE, WORK, OTHER], lacking={"claude@work": "login"})
    assert [one.get("lacks") for one in told] == [None, "login", None] and "lacks" not in told[0]
    assert sources_state([CLAUDE], lacking={"": "program"}) == [{**FIRST, "lacks": "program"}]


@pytest.mark.parametrize("acts, left", [
    (frozenset(), []), (frozenset({"stop"}), ["stop"]), (frozenset({"logs", "delete"}), ["delete", "logs"])])
def test_a_row_carries_the_acts_its_cli_offers_and_whose_it_is(acts, left):
    """The acts that apply to it are the session's; those that can be asked, its CLI's."""
    said = with_source(DRAWN, replace(OTHER, can=replace(OTHER.can, acts=acts)))
    assert [act for act in said["actions"] if act in ACTS] == [act for act in DRAWN["actions"] if act in left]
    assert [act for act in said["actions"] if act not in ACTS] == [act for act in DRAWN["actions"] if act not in ACTS]
    assert said["source"] == "made-up" and {**said, "actions": 0, "source": 0} == {**DRAWN, "actions": 0, "source": 0}


def test_a_row_that_no_click_wakes_does_not_say_that_one_does():
    """Asleep where its CLI takes up only what it lists: it says so, and what has to happen first."""
    # Catches: «a click wakes it» on a row whose click opens a card that says how to be rid of it.
    drawn = row_state(replace(RUNNING, recorded=True, pid=None, state=None, status=None), 1)
    said = with_source(drawn, OTHER)
    assert drawn["words"] == WORDS_ASLEEP and said["words"] == "asleep"
    assert said["hint"].endswith("the app or the machine stopped, and Made-up CLI does not list it now")
    assert with_source(drawn, CLAUDE) == drawn                               # which takes any conversation up
    assert with_source(drawn, replace(OTHER, can=replace(OTHER.can, resume=("pane",))))["words"] == WORDS_ASLEEP


def test_what_finds_an_accounts_sessions_is_there_with_several_accounts_alone():
    """The CLI's own name, with no account in it, and what the person calls the account."""
    # Catches: a word that finds every session there is; an account found by its label, whose CLI is another word.
    assert source_words([CLAUDE]) == {} == source_words([])
    assert source_words([CLAUDE, WORK, OTHER]) == {
        "": ("Claude Code", ""), WORK.id: ("Claude Code", WORK.account), "made-up": ("Made-up CLI", "")}


def test_a_sign_out_that_asks_something_is_told_apart_from_one_that_does_not():
    """The page says before the second press that the person chooses in the pane."""
    # Catches: «will be signed out» said of a CLI whose own line asks which of its sign-ins to end.
    asks = replace(OTHER, can=replace(OTHER.can, account=True, logout=True, logout_asks=True))
    assert [one["can"] for one in sources_state([CLAUDE, asks])] == [ALL, ["account", "logout", "logout_asks"]]


def test_a_cli_that_holds_several_sign_ins_says_so_and_so_does_one_that_chooses_among_them():
    """The page then offers one more beside those there are, and the choice."""
    # Catches: «it takes the place of this sign-in» said of a CLI that keeps them all.
    holds = replace(OTHER, can=replace(OTHER.can, account=True, login_adds=True, chooses=True))
    assert sources_state([CLAUDE, holds])[1]["can"] == ["account", "chooses", "login_adds"]

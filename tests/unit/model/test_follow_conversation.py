"""The selection follows a conversation whose row changes its key in one read: an interactive row
(`sid:<S>`) gone and exactly one background row with `sessionId` S listed, as when `/bg` is typed in the other
terminal or a bring continues it here. Two pure pieces: the rule (`model.session.followed_key`) and the transition
(`model.view.follow_row`), which keeps the tab, the open file and everything else (`select` would close the file).
"""
import pytest                                                                # parametrised cases

from ade.model import session, view                                          # under test
from ade.model.claude.entry import row_from_entry                            # rows as the list gives them
from tests.usecases.rig import entry, interactive                            # made-up entries, recorded shape

S, T = "00000000-0000-4000-8000-0000000000b1", "00000000-0000-4000-8000-0000000000c2"  # two conversations
KEY = f"sid:{S}"                                                             # the interactive row's key
BG = row_from_entry(entry("000000b1", sessionId=S, state="blocked"))         # the background row of S
TWIN = row_from_entry(entry("000000b2", sessionId=S))                        # a second background row of S
ELSE = row_from_entry(entry("00000001"))                                     # another conversation
STILL = row_from_entry(interactive(sessionId=S))                             # the interactive row of S, still listed
PID_ONLY = row_from_entry(interactive(pid=77, sessionId=None))               # an interactive row with no sessionId


@pytest.mark.parametrize("rows, selected, expected", [
    ([BG, ELSE], KEY, "000000b1"),                                           # gone, and its background row listed
    ([ELSE, BG], KEY, "000000b1"),                                           # wherever it is listed
    ([STILL, BG, ELSE], KEY, None),                                          # the interactive row still listed
    ([BG, TWIN, ELSE], KEY, None),                                           # two background rows of S: which one?
    ([ELSE], KEY, None),                                                     # gone, and nothing of S listed
    ([BG, ELSE], "00000001", None),                                          # another row selected
    ([BG, ELSE], None, None),                                                # nothing selected
    ([BG, ELSE], "000000b1", None),                                          # the background row itself selected
    ([BG, ELSE], f"sid:{T}", None),                                          # another conversation's key
    ([BG, ELSE], "pid:77", None),                                            # a row with no sessionId
    ([row_from_entry(interactive(pid=88, sessionId=S)), ELSE], f"sid:{T}", None),  # an interactive row is no target
])
def test_the_rule_names_the_one_background_row_of_the_conversation(rows, selected, expected):
    # Catches: a selection moved to a row of another conversation, to one of two candidates by a guess, away from
    # an interactive row that is still listed, or away from the person's own choice of another row.
    assert session.followed_key(rows, selected) == expected


def test_an_interactive_row_of_the_conversation_is_never_the_target():
    # Catches: the selection moved from one interactive row to another (only a background row can be attached).
    assert session.followed_key([row_from_entry(interactive(pid=99, sessionId=S, startedAt=2))], KEY) is None


def test_the_transition_moves_the_key_and_keeps_everything_else():
    # Catches: a follow that closes the open file, drops the fold's file, returns the tab to Session, leaves the
    # subagent shown or hides the centre (what `select` does for a new key: the conversation is the same).
    before = view.View(selected=KEY, tab=view.Tab.DIFF, file="a.txt", wings=frozenset({view.Wing.BAR}),
                       remembered=view.Shown(frozenset({view.Wing.MENU}), "b.txt", False),
                       collapsed=frozenset({view.Section.FILES}), subagent="made-up-agent", branch_shown=False,
                       widths=view.Widths(300, 400), centre=False)           # every field set
    after = view.follow_row(before, "000000b1")                              # followed
    assert after == view.View(selected="000000b1", tab=view.Tab.DIFF, file="a.txt", wings=frozenset({view.Wing.BAR}),
                              remembered=view.Shown(frozenset({view.Wing.MENU}), "b.txt", False),
                              collapsed=frozenset({view.Section.FILES}), subagent="made-up-agent",
                              branch_shown=False, widths=view.Widths(300, 400), centre=False,
                              last="000000b1")                               # only the key moved, the last with it
    assert view.select(before, "000000b1").file is None                      # `select` would have closed it

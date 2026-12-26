"""The pane's cards (`model/pane`): where the pane shows no terminal, the Session tab says
why in a card, its words written out here, and whether a click on it opens."""
import json                                                                  # a card travels as JSON

import pytest                                                                # one case per kind

from ade.model import pane                                                   # under test
from ade.model.source import LINE, PANE, Capabilities, Source                # whose session it is

CLAUDE = Source("", "claude", "Claude Code", None, Capabilities(open=LINE, bring=True, resume=(PANE,)))  # named so

ELSEWHERE_1 = ("This session was started with claude in a terminal, and Claude Code lets another window attach "
               "only to background sessions.")                               # the card's words, written out
ELSEWHERE_2 = "Type /bg in that terminal and it moves here. Until then its files, diff and artifacts are shown here."
CASES = {                                                                    # kind → (title, lines, opens)
    "none": ("No session selected", [], False),
    "elsewhere": ("Open in another terminal", [ELSEWHERE_1, ELSEWHERE_2], False),
    "asleep": ("Asleep", ["↵ or a click wakes it. Its conversation is kept; a process starts again."], True),
    "attaching": ("Attaching…", [], False),
    "unread": ("Not attached", ["The list could not be read, so it was not attached."], True),
    "failed": ("Could not attach", ["The session's folder is gone, or claude cannot run there."], True),
}


@pytest.mark.parametrize("kind", sorted(CASES))
def test_each_card_says_the_decided_words(kind):
    # Catches: a card whose words drifted from the task's table, or one that opens where a click must open nothing
    # (an interactive row restarted, a pane with nothing selected «opened»).
    title, lines, opens = CASES[kind]                                        # written out above
    said = pane.card(kind, source=CLAUDE)                                    # in its CLI's name, where it has one
    assert said == {"kind": kind, "title": title, "lines": lines, "opens": opens, "control": None}


def test_a_row_not_in_the_list_is_named_by_its_key():
    # Catches: «not listed» said of a list that could not be read, or the key left out.
    assert pane.card("not_listed", key="0000dead") == {"kind": "not_listed", "lines": [], "opens": False,
                                                       "title": "0000dead, left selected, is not listed now",
                                                       "control": None}
    assert pane.card("not_read", key="0000dead") == {
        "kind": "not_read", "lines": [], "opens": False, "control": None,
        "title": "0000dead, left selected: the list could not be read yet, so it is not attached"}


def test_a_launch_that_could_not_start_says_its_reason_as_written():
    # Catches: the reason lost, or rewritten, when a launch left no pty (lifecycle's «not started: …»).
    said = pane.card("not_started", reason="[Errno 2] No such file or directory: 'claude'")  # as raised
    assert said == {"kind": "not_started", "title": "Not started", "opens": False, "control": None,
                    "lines": ["[Errno 2] No such file or directory: 'claude'"]}


def test_every_kind_is_plain_json_and_an_unknown_kind_is_refused():
    # Catches: a card the page cannot parse, or a made-up kind drawn with no words.
    for kind in (*CASES, "not_listed", "not_read", "not_started"):           # every kind of the table
        card = pane.card(kind, key="0000000a", reason="made-up reason")       # with whatever it may take
        assert json.loads(json.dumps(card)) == card and card["title"]        # JSON, never a blank title
    with pytest.raises(ValueError):                                          # a kind the table does not have
        pane.card("made-up")

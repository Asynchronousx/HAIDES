"""The pane's card of Claude Code's verdict (`model.pane.verdict_card`): the verdict's own kind, title and lines, as
`model.claude.supported` words them, the last one apart as the command to run; no click opens anything; the control
«sign in…» on the one its own login mends, none on the others. `pane.card` keeps its own table."""
from dataclasses import replace                                              # one verdict, its login offered

from ade.model import pane                                                   # under test
from ade.model.source import Verdict                                         # what it is given


def test_a_verdict_s_card_is_its_kind_title_and_lines_as_json():
    # Catches: a card that rewords the verdict (the page draws what it is given), a command left among the words, where
    # nothing tells it from them, one that a click would «open» with nothing selected, or lines left as a tuple the
    # state socket cannot carry.
    said = Verdict(kind="claude-too-old", line="made-up line", title="Made-up title", lines=("one", "two", "run -this"))
    assert pane.verdict_card(said) == {"kind": "claude-too-old", "title": "Made-up title", "lines": ["one", "two"],
                                       "command": "run -this", "opens": False, "control": None}  # written out


def test_a_verdict_its_own_login_mends_offers_the_sign_in_in_one_press():
    # Catches: a card with no sign-in, one whose control waits for a second press (`armed` other words) or carries
    # another act, and a card that shares its control with the next one made.
    said = Verdict(kind="made-up", line="made-up line", title="Made-up title", lines=("one", "run -this"))
    first, second = (pane.verdict_card(replace(said, sign_in=True))["control"] for _ in range(2))  # two cards
    assert first == {"words": "sign in…", "armed": "sign in…", "login": True} and first is not second  # written out
    assert pane.verdict_card(said)["control"] is None                        # not offered elsewhere


def test_the_card_table_is_unchanged():
    # Catches: the three verdicts added to `pane.card`'s table, where `none` and the others keep their own words.
    assert pane.card(pane.NONE)["title"] == "No session selected"            # today's
    for kind in ("claude-absent", "claude-too-old", "claude-not-logged-in"):  # the verdicts' kinds
        try:
            pane.card(kind)                                                  # not a kind of the table
        except ValueError:                                                   # refused, as any unknown kind
            continue                                                         # the next
        raise AssertionError(f"{kind} is in pane.card's table")              # it must not be

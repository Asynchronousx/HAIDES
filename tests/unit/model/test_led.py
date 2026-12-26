"""Which sessions the one that leads has at work, and the rows «Leading» draws: every expected value written out."""
from ade.model.led import led_keys, leading_rows
from ade.model.row import Row

from tests.usecases.lead_rig import row                                      # a made-up session

STATES = ("waits", "typed", "working", "asks_you", "answered", "read", "not_taken", "ended")


def lead(stopped: bool = False) -> dict:
    """`l` leads; one session for each state, called by it."""
    given = [{"session": state, "order": n, "state": state} for n, state in enumerate(STATES, 1)]
    return {"session": "l", "since": 0.0, "orders": 3, "given": given, "needs": None, "stopped": stopped}


def test_those_whose_order_has_no_answer_yet():
    # Catches: an order that waits, or one whose session asks the person, counted as over; one that is over as out.
    assert led_keys(lead()) == ("l", "waits", "typed", "working", "asks_you")
    assert led_keys(None) == () == led_keys(lead(stopped=True))


def test_the_one_that_leads_is_first_and_the_others_keep_their_order():
    # Catches: the list's order lost, the kept row left out, a row drawn with nobody leading.
    rows: "list[Row]" = [row(key) for key in ("a", "read", "typed", "l", "waits")]

    def drawn(led, kept=None):
        return [one.key for one in leading_rows(rows, led, kept)]
    assert drawn(led_keys(lead())) == ["l", "typed", "waits"]
    assert drawn(led_keys(lead()), "read") == ["l", "read", "typed", "waits"] and drawn(("l",), "l") == ["l"]
    assert drawn((), "read") == []

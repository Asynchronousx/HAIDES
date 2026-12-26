"""`model.wall_clock`: what stands in the record under a clock that jumped. How the app reads it at every look is tried in
`tests/usecases/test_record_wrong_clock.py`; here the rule alone, with instants written out.
"""
from ade.model.record import HIDDEN, Entry, Record                           # what is kept
from ade.model.wall_clock import Check, looked                               # under test

DAY, NOON = 24 * 3600.0, 1_800_000_000.0                                     # in seconds; a made-up instant


def test_what_was_hidden_before_a_jump_has_its_own_time_again_once_the_clock_is_right():
    """Read every ten seconds; the clock goes a month ahead ten seconds after the hide, and comes back twenty later."""
    # Catches: the way back that does not find what the jump had moved: «just now» at the top of the history for a month,
    # and gone from it a month late.
    hid = Entry("made-up", "0000000a", None, "background", None, None, "/home/user/p", 1, NOON, HIDDEN, NOON + 5)
    record, look = Record(None, {"made-up": hid}), Check(NOON, 0.0, NOON)
    for ran, set_by in ((10.0, 0.0), (20.0, 31 * DAY), (30.0, 31 * DAY), (40.0, 0.0)):
        record, look = looked(record, look, NOON + ran + set_by, ran)
    assert record.entries["made-up"].hidden_at == NOON + 5

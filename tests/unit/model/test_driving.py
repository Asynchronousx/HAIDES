"""`model/driving`: the quiet period, and the notice of an outside command. Every instant is a number given here; nothing
reads a clock."""
import pytest                                                                # a table of cases

from ade.model import driving                                                # under test
from ade.model.driving import Driving, Outside                               # the state

QUIET = 5.0                                                                  # the default quiet period, seconds
T0, WALL0 = 100.0, 1_800_000_000.0                                           # monotonic and wall instants, made up


@pytest.mark.parametrize("now, quiet", [
    (T0, True), (T0 + 4.999, True), (T0 + QUIET, False), (T0 + 60, False),   # at the press, inside, at its end, after
])
def test_quiet_period_at_its_boundaries(now, quiet):
    """Quiet while the last press is less than `quiet_s` old; at exactly `quiet_s` it is over."""
    # Catches: an off-by-one at the boundary that refuses one instant too long, or accepts one too early.
    assert driving.in_quiet_period(driving.touch(Driving(), T0), now, QUIET) is quiet  # written out


def test_quiet_period_without_a_press_and_with_zero():
    """Nobody pressed anything: never quiet. A quiet period of 0 s: never quiet."""
    assert not driving.in_quiet_period(Driving(), T0, QUIET)                 # a fresh start
    assert not driving.in_quiet_period(driving.touch(Driving(), T0), T0, 0.0)  # no quiet period at all


def test_touch_clears_the_outside_notice_and_record_sets_it():
    """The notice stays until the person's next press."""
    noticed = driving.record_outside(Driving(), "select", "made-up text 1", WALL0 + 5)  # an outside `select`
    assert noticed.outside == Outside("select", "made-up text 1", WALL0 + 5)  # shown with its caller
    assert driving.touch(noticed, T0).outside is None                # gone at the next press

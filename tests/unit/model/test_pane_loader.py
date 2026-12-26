"""`model/pane.after_attach`: while an
attach's pty is open, the card `attaching` stays until the pty's first bytes were given to the pages, or until 3 s
passed with none (`loader_max`: longer for a program that has just started); any other card, and none, is kept. Every
expected value is written out here.
"""
import pytest                                                                # a table of cases

from ade.model import pane                                                   # under test

ATTACHING = pane.card(pane.ATTACHING)                                        # «Attaching…»
ASLEEP = pane.card(pane.ASLEEP)                                              # another card


@pytest.mark.parametrize("card, given, waited, kept", [
    (ATTACHING, False, 0.0, True),                                           # just opened, nothing written
    (ATTACHING, False, 2.99, True),                                          # under the bound
    (ATTACHING, True, 0.0, False),                                           # its first bytes: gone
    (ATTACHING, False, 3.0, False),                                          # silent 3 s: the widget anyway
    (ASLEEP, True, 5.0, True),                                               # not the loader: kept
])
def test_the_loader_goes_at_the_first_bytes_or_after_three_seconds(card, given, waited, kept):
    # Catches: a loader that never ends on a silent attach, one that ends before any byte, or a rule that takes
    # another card away.
    assert pane.LOADER_MAX_S == 3.0                                          # the bound, three seconds
    assert pane.after_attach(card, given, waited) == (card if kept else None)


@pytest.mark.parametrize("ran, most", [
    (None, 3.0),                                                             # a line of its CLI: that program runs
    (0.0, 15.0), (4.0, 11.0),                                                # started for this: a slow one has time
    (12.0, 3.0), (900.0, 3.0),                                               # it has run for long
])
def test_a_program_that_has_just_started_has_longer(ran, most):
    # Catches: words handed to a program that does not read yet, on a computer that is busy.
    assert pane.loader_max(ran) == most
    assert pane.after_attach(ATTACHING, False, most) is None                 # by then it is gone in any case


@pytest.mark.parametrize("ran, rows, needs", [
    (0.0, 36, 3), (14.9, 36, 3),                                             # started for this: it may have no input
    (15.0, 36, 1), (900.0, 36, 1),                                           # it has run for long: it has
    (0.0, 2, 2),                                                             # a pane that has no more
])
def test_a_program_that_has_just_started_is_to_show_a_few_rows(ran, rows, needs):
    # Catches: words given to a program that shows a title or a row of tabs and has no input yet; a session that is
    # open already and waits for more than its first text.
    assert pane.first_rows(ran, rows) == needs


def test_no_card_stays_none():
    # Catches: a card made up where the pane had none (an ended attach says so in its note).
    assert pane.after_attach(None, True, 9.0) is None and pane.after_attach(None, False, 0.0) is None

"""Every refusal of a move to another account says what to do next, in words of the guide (`usecases/carry*`)."""
import re                                                                    # the steps a line may name

import pytest                                                                # one case for each

from ade.model import same_conversation as same                              # the texts
from ade.usecases import carry, carry_back, carry_checks, carry_same, carry_start
from ade.usecases.carry_steps import AGAIN

WHOLE = {"at work": carry_checks.AT_WORK, "elsewhere": carry_checks.ELSEWHERE, "empty": carry_checks.NO_CONVERSATION,
         "not there": carry_checks.NOT_THERE, "cannot": carry_checks.CANNOT, "signed out": carry_checks.SIGNED_OUT,
         "unusable": carry_checks.UNUSABLE, "unread": carry_checks.UNREAD, "opening": carry_checks.OPENING,
         "unreadable": carry_checks.UNREADABLE, "one": carry.ONE_AT_A_TIME, "second": carry_same.SECOND,
         "two": same.TWO, "options": same.NOT_KNOWN, "runs": same.RUNS, "silent": same.SILENT, "out": same.OUT_RUNS,
         "wakes": carry_checks.WAKES, "unsent": carry_checks.UNSENT, "trusted": carry_start.NOT_TRUSTED,
         "again": AGAIN, "trust": carry_start.TRUST, "at rest": carry_back.AT_REST, "asleep": carry_back.UNKNOWN_THERE}
STEP = re.compile(r"try again|start (one|a new session)|choose|sign in there|bring it here|ask again|end it there"
                  r"|change its account (again|once more)|open it again|a click", re.IGNORECASE)
INNER = re.compile(r"\b(spec|key|role|row|pid|carry|resume|respawn|errno|source|poll)\b", re.IGNORECASE)


@pytest.mark.parametrize("words", WHOLE.values(), ids=WHOLE)
def test_it_names_a_step_and_no_inner_word(words):
    """Read alone, as the window shows it."""
    assert STEP.search(words) and not INNER.search(re.sub(r"\{\w+\}", "", words)) and "!" not in words

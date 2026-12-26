"""What the first host answers for a written path and for the key map, frozen in `tests/fixtures/linux-paths.json`: the
rules that learn the other systems' forms are asked here exactly as before, with no host named. Would catch: any
answer of this host that moved with them, a path it opened, refused, compared, completed or wrote otherwise, a chord
that became valid or lost its command.

A change that means to change this host's answers writes the file again (`tests/usecases/linux_rig.py`) and says so.
"""
import json                                                                  # as the file holds an answer

import pytest                                                                # one case a question

from tests.usecases.linux_rig import CHORDS, DEFAULTS, REST, TEXTS, answers, kept  # the questions and the file

THEN = kept()                                                                # as frozen
NOW = json.loads(json.dumps(answers()))                                      # as the tree answers


@pytest.mark.parametrize("name", sorted(THEN))
def test_a_rule_answers_what_it_answered(name):
    """Each question's answers, text by text, against the frozen ones: a difference is named by its text."""
    then, now = THEN[name], NOW[name]                                        # both sides
    moved = {text: (then.get(text), now.get(text)) for text in {**then, **now} if then.get(text) != now.get(text)}
    assert moved == {}                                                       # the differences are the message


def test_the_default_key_map_keeps_its_order():
    """The first chord of a command is the one the page draws. Would catch: the same pairs in another order."""
    assert NOW[DEFAULTS]["pairs"] == THEN[DEFAULTS]["pairs"]                 # a list: its order counts


def test_every_question_and_every_text_is_frozen():
    """Would catch: a rule or a text gone from the rig, so that nothing asks it any more."""
    assert sorted(NOW) == sorted(THEN)                                       # one for one
    assert len(set(TEXTS)) == len(TEXTS) >= 116 and len(CHORDS) == 260         # none said twice, none dropped
    assert not {REST} & {*TEXTS, *CHORDS}                                      # the file's own word is no question

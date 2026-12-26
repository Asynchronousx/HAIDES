"""The state every scene of the fake app publishes, frozen in `tests/fixtures/frozen-states.json`: the page draws that
state and nothing else, so an equal state is an equal window. Would catch: a word, a mark, an order, a count or a
field that moved with the code behind it.

A change that means to change what a person sees writes the file again (`tests/usecases/frozen_rig.py`) and says so.
"""
import json                                                                  # the frozen file

import pytest                                                                # one case a scene

from tests.usecases.frozen_rig import FROZEN, kept, parts, published, scene_names  # the capture

KEPT = json.loads(FROZEN.read_text(encoding="utf-8"))                        # as committed


@pytest.mark.parametrize("name", scene_names())
def test_a_scene_publishes_what_it_published(name):
    """Each step's parts, one by one, against the frozen ones: a difference is named by step and part."""
    assert name in KEPT["scenes"], f"the scene {name} is not frozen yet: run tests/usecases/frozen_rig.py"
    now = {step: parts(state) for step, state in published(name).items()}    # as the tree has it
    then = kept(name, KEPT)                                                  # as frozen
    assert list(now) == list(then)                                           # the same rows, in the same order
    for step, cut in then.items():                                           # each state
        assert sorted(now[step]) == sorted(cut), step                        # no part gone, none new
        moved = {part: (cut[part], now[step][part]) for part in cut if now[step][part] != cut[part]}  # before, after
        assert moved == {}, step                                             # the differences are the message


def test_no_frozen_scene_is_gone():
    """A scene removed from the folder leaves the frozen file in the same change."""
    assert sorted(KEPT["scenes"]) == scene_names()                           # one for one

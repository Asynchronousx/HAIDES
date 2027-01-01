"""The state every scene of the fake app publishes, frozen in `tests/fixtures/frozen-states.json`: the page draws that
state and nothing else, so an equal state is an equal window. Would catch: a word, a mark, an order, a count or a
field that moved with the code behind it.

A change that means to change what a person sees writes the file again (`tests/usecases/frozen_rig.py`) and says so.
"""
import json                                                                  # the frozen file

import pytest                                                                # one case a scene

from ade import launcher                                                     # what a scene may replace
from ade.usecases import wake                                                # and its waits
from tests.usecases.frozen_rig import FROZEN, kept, parts, published, scene_names  # the capture

KEPT = json.loads(FROZEN.read_text(encoding="utf-8"))                        # as committed
SHIPPED = {module: dict(vars(module)) for module in (launcher, wake)}        # before any scene ran here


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


@pytest.mark.parametrize("name", scene_names())
def test_a_scene_leaves_nothing_behind(name):
    """Every attribute of the modules a scene may change is after its states what it was when this file was read."""
    for module, held in SHIPPED.items():                                     # whatever a scene before this one left
        vars(module).update(held)                                            # is not blamed on this one
    published(name)                                                          # prepared, run, given back
    for module, held in SHIPPED.items():                                     # one module at a time
        now = vars(module)                                                   # as the scene left it
        moved = [n for n in held.keys() | now.keys() if held.get(n) is not now.get(n)]  # new, gone or another
        assert moved == [], module.__name__                                  # the names are the message


def test_no_frozen_scene_is_gone():
    """A scene removed from the folder leaves the frozen file in the same change."""
    assert sorted(KEPT["scenes"]) == scene_names()                           # one for one

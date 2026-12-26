"""What a session is called in words about it: a refusal, and the record of a session that sent a command. As the list
says it (`ade/model/session_name.py`): the person's own name before the CLI's, the id's first signs while it has neither.
"""
from dataclasses import replace                                              # a row with other names
from types import SimpleNamespace                                            # the rows, and nothing else

import pytest                                                                # the refusals

from ade.usecases.commands.table import actionable, offered                  # an action's two refusals
from ade.usecases.file_acts import FileActs                                  # a file's acts
from ade.usecases.who_calls import WhoCalls                                  # who sent a command
from ade.usecases.wake import Wake                                           # a session at rest opened
from tests.fakes.default_app import FakeDefaultApp                           # opens nothing
from tests.usecases.test_links import links_over                             # a path on the screen, pressed
from tests.usecases.tree_rig import TreeRig, make_row, run                   # a checkout in memory, a hub

NAMES = [({"label": "mine"}, "mine"), ({}, "made-up text 0000000a"), ({"name": None}, "0000000a")]  # each, as listed


@pytest.mark.parametrize("given, called", NAMES, ids=["the person's", "its CLI's", "none yet"])
def test_words_about_a_session_call_it_as_the_list_does(given, called):
    # Catches: a refusal, or the notice of a session that sent a command, with a name that stands nowhere in the list
    # (the CLI's own, once the person gave another; the key of one that nobody has named).
    rig, row = TreeRig(), replace(make_row(), **given)                       # one session
    rig.fs.add_file("/home/user/x", "x\n"), rig.fs.add_link("leak", "/home/user/x")  # leads out of its checkout
    rig.select(row)
    less = SimpleNamespace(of=lambda key: SimpleNamespace(source=SimpleNamespace(  # a CLI that offers nothing
        label="Made-up CLI", can=SimpleNamespace(offers=lambda what: False))))
    links = links_over(rig, row)[0]                                          # what a press on the screen asks
    acts = FileActs(rig.hub, SimpleNamespace(rows=lambda: (row,)), rig.changes, None, FakeDefaultApp())
    for refused, words in (
            (lambda: actionable(replace(row, pid=None), "stop", less), f"{called} is not running, "),
            (lambda: offered(row, "logs", less), f"{called} runs with Made-up CLI, which keeps no log: "),
            (lambda: Wake.wake(None, row), f"{called} is not asleep here: "),
            (lambda: run(links.open_clicked("leak")), f"not opened: leak lies outside the checkout of {called}"),
            (lambda: run(acts.open_default("leak")), f"not opened: leak lies outside the checkout of {called}")):
        with pytest.raises(ValueError) as said:
            refused()
        assert str(said.value).startswith(words), said.value
    assert run(WhoCalls(SimpleNamespace(rows=lambda: [row], shown_rows=lambda: [row])).caller({"MADE_UP_ID": row.session_id})).label == called

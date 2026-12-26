"""The files with two views (`model/file_views`): each kind's setting, its own and first shown as the table says; the
command `file-view`, which the pane's switch, the menus and the key send; what the pane and the rows of Files are told.
Which names take a kind is in the tests of that kind."""
import asyncio                                                               # the table's call is a coroutine
from dataclasses import asdict                                               # every setting

import pytest                                                                # each kind in turn

from ade.model.file_views import TABLE, VIEWS, two_views                     # under test
from ade.model.settings import DEFAULTS, PERSON_ONLY, validate               # the settings' shape
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # a person's page, an outside caller
from tests.usecases.rig import Rig, Sink, entry                              # the real wiring over the fakes
from tests.usecases.settings_rig import Settled                              # the service over the fakes
from tests.usecases.tree_rig import TreeRig, make_row, run                   # the tree over a fake checkout

CALLER = Caller(Via.CONTROL, None, "made-up caller")                 # the person's own terminal


def other(value: str) -> str:
    """The other of the two views."""
    return next(v for v in VIEWS if v != value)                              # formatted, or text


@pytest.mark.parametrize("kind", list(TABLE))
def test_each_kind_has_a_setting_of_its_own(kind):
    """Would catch: a kind with no setting (a press refused), one that starts in the other view, a choice for one kind
    that another follows, one that only a person's page may change."""
    assert getattr(DEFAULTS, kind) == TABLE[kind].first                      # a first start's view
    chosen = validate({kind: other(TABLE[kind].first)})                      # the other one, as kept
    assert {k: v for k, v in asdict(chosen).items() if v != asdict(DEFAULTS)[k]} == {kind: other(TABLE[kind].first)}
    assert kind not in PERSON_ONLY                                           # any caller's, as `markdown` always was


@pytest.mark.parametrize("kind", list(TABLE))
def test_a_choice_is_kept_and_pushed_for_its_kind_alone(kind):
    """The other view, twice. Would catch: a press that changes every kind, one that goes one way only, a choice no
    window is told or lost at the next start."""
    s = Settled()                                                            # fresh fakes
    s.service.load()                                                         # at start
    before = {k: s.settings["values"][k] for k in TABLE}                     # each kind's, as pushed
    s.service.set_file_view(kind, None)                                      # a press of the switch
    after = {k: s.settings["values"][k] for k in TABLE}                      # as pushed
    assert after == {**before, kind: other(before[kind])}                    # this one alone
    assert {k: s.store.settings.get(k, TABLE[k].first) for k in TABLE} == after  # and kept; a first view is left out
    s.service.set_file_view(kind, None)                                      # pressed again
    assert {k: s.settings["values"][k] for k in TABLE} == before             # back


def test_the_command_from_the_page_and_from_outside(tmp_path):
    """A press, a value named by an outside caller in the quiet period, a kind and a view that are none. Would catch: a
    command refused while the person types, a wrong word let through, the older `markdown` telling another story."""
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        rig.settings.load()                                                  # as at start
        await rig.sessions.poll_once()                                       # listed
        rig.terminal.report(rig.terminal.join(Sink()), "input", False)       # the person pressed a key just now
        out = []                                                             # each answer, and what is pushed after it
        for name, args, caller in (("file-view", {"kind": "markdown"}, PAGE_CALLER),
                                   ("file-view", {"kind": "markdown", "value": "formatted"}, CALLER),
                                   ("markdown", {}, PAGE_CALLER), ("file-view", {"kind": "python"}, PAGE_CALLER),
                                   ("file-view", {"kind": "markdown", "value": "html"}, PAGE_CALLER)):
            answer = await rig.table.call(name, args, caller)                # one call
            out.append((answer, rig.hub.state()["settings"]["values"]["markdown"]))  # what every window has
        return out
    pressed, outside, older, kind, value = asyncio.run(body())               # one run
    assert pressed == ({"ok": True, "result": None}, "text")                 # the other one
    assert outside == ({"ok": True, "result": None}, "formatted")            # named
    assert older == ({"ok": True, "result": None}, "text")                   # the same setting
    assert kind == ({"ok": False, "error": f"file-view: argument 'kind' must be one of the choices {list(TABLE)}, not "
                                           "'python'"}, "text")              # the table's own check; unchanged
    assert value == ({"ok": False, "error": "file-view: argument 'value' must be one of the choices "
                                            "['formatted', 'text'], not 'html'"}, "text")  # likewise


def test_the_rows_of_files_say_which_have_two_views():
    """A page, a program, a folder named as a page. Would catch: a menu with no other view on a page's row, or with one
    where there is none."""
    rig, row = TreeRig(), make_row()                                         # an empty checkout
    rig.fs.add_file("README.md", "# a\n")                                    # a page
    rig.fs.add_file("run.py", "x = 1\n")                                     # a program
    rig.fs.add_file("folder.md/a.txt", "a\n")                                # a folder named as a page
    nodes = run(rig.tree.listing(row, ""))["nodes"]                          # the checkout's top
    told = {n["name"]: n.get("two_views") for n in nodes}                    # what each row says
    assert told == {"folder.md": None, "README.md": "markdown", "run.py": None}  # one page
    assert [n["name"] for n in nodes if "two_views" in n] == ["README.md"]   # left out for every other line
    assert two_views("README.md") == "markdown" and two_views("run.py") is None  # by the one rule

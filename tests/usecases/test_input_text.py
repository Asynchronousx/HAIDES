"""`usecases/input_text` behind `reference`: the file checked as every read is, the list read once for the press, the
rule asked with nothing awaited after, the session back in sight only when the text may be typed. No byte reaches a pty:
the answer is the text."""
import asyncio                                                               # two things at once
from dataclasses import replace                                              # the pane as another test needs it

import pytest                                                                # the refusals

from ade.model.command_line import CliError, CliResult                       # a list that failed
from ade.model.input_text import NotTyped                                    # why not
from ade.model.source import DEFAULT, LINE, LISTED, Capabilities, full_row   # what a CLI offers; a row of another's
from ade.model.view import Tab, open_file, select, set_centre, set_tab, show_subagent  # where the person was
from ade.usecases.input_text import InputText                                # under test
from ade.usecases.sources import Sources                                     # who is asked
from tests.fakes.source import FakeSource                                    # a CLI with nothing behind it
from tests.usecases.tree_rig import ROOT, TreeRig, make_row, run             # a checkout in memory, a hub

APP = "src/app.py"                                                           # the open file
CAN = Capabilities(LINE, live=LISTED, waiting=True)                          # it lists its sessions, and their waits


class Shown:
    """`Sessions` as this use case asks it: the rows as last polled, and the rows pushed again."""

    def __init__(self, row):
        """One session."""
        self._row, self.put = row, 0                                         # the poll's; the pushes

    def shown_rows(self):
        """The rows as drawn."""
        return (self._row,)                                                  # one session

    def put_rows(self):
        """The rows pushed again."""
        self.put += 1                                                        # counted


class Listed(FakeSource):
    """The session's CLI: what a read finds now, with what happens while it is read; its reads counted."""

    def __init__(self, row, readable=True, meanwhile=lambda: None, id=DEFAULT, can=CAN):
        """`row` is what a read finds."""
        super().__init__(id, can)                                            # the default one, unless named
        self.rows, self.read, self._meanwhile = (row,), 0, meanwhile         # its list; the reads; meanwhile
        self.error = None if readable else CliError("made-up failure", CliResult((), 1, "", ""))  # a list that failed

    async def read_rows(self):
        """The list, other things done first."""
        self.read += 1                                                       # one read a press
        await asyncio.sleep(0)                                               # other things run here
        self._meanwhile()                                                    # such as a selection
        return await super().read_rows()                                     # as it is now


def inputs_over(rig, row, source, *others) -> "tuple[InputText, Shown]":
    """The use case over `source` (and others), with `row` as last polled."""
    shown = Shown(row)                                                       # the rows as drawn
    sources = Sources({s.source.id: s for s in (source, *others)})           # the default one among them
    return InputText(rig.hub, sources, shown, rig.changes), shown            # as the family builds it


def rig_of(row=None, fresh=None, **listed) -> "tuple[TreeRig, InputText, Shown, Listed]":
    """A checkout holding `src/app.py` and `README.md`, the session of `row` selected, attached and shown; `fresh` is what
    its CLI lists now (the same when left out)."""
    rig, row = TreeRig(), row or make_row()                                  # the checkout; the session
    rig.fs.add_file(APP, "a\nb\n"), rig.fs.add_file("README.md", "x\n")      # two files
    if row.cwd != ROOT:                                                      # started below the checkout's top
        rig.git.roots[row.cwd] = ROOT                                        # git says where it lies
        rig.fs.add_dir(row.cwd)                                              # and the folder is there
    rig.select(row)                                                          # the shared selection
    pane = rig.hub.state()["terminal"]                                       # as a fresh start pushes it
    rig.hub.put("terminal", {**pane, "kind": "attach", "session": row.key, "alive": True, "card": None})  # attached
    source = Listed(fresh or row, **listed)                                  # its CLI
    inputs, shown = inputs_over(rig, row, source)                            # the use case
    return rig, inputs, shown, source                                        # and who was asked


def place(rig) -> tuple:
    """What the person sees: the tab, the subagent, whether the session is drawn beside the file, the file."""
    view = rig.hub.view                                                      # the shared view
    return view.tab, view.subagent, view.centre, view.file                   # four of its facts


def away(view):
    """The person elsewhere: a file alone, on the Diff tab, a subagent picked."""
    shown = set_centre(open_file(view, APP), False)                          # the file has the centre's place
    return show_subagent(set_tab(shown, Tab.DIFF), "a1")                     # and under it, not the session


def test_the_text_is_given_and_the_session_comes_back_in_sight():
    """One read of the list, the text, the Session tab on `main` beside the file, one push. Would catch: a text for
    a session nobody sees, the file closed by its own reference, the last poll trusted."""
    rig, inputs, shown, source = rig_of()
    rig.hub.apply(away)                                                      # the session is not in sight
    assert run(inputs.reference(APP, 2)) == {"text": "src/app.py:2 "}
    assert place(rig) == (Tab.SESSION, None, True, APP)                      # in sight, the file still open
    assert (source.read, shown.put) == (1, 1)                                             # asked once, drawn once
    assert run(inputs.reference(APP, 9, 4)) == {"text": "src/app.py:4-9 "}   # a range, from below


def test_an_approval_that_came_since_the_last_poll_refuses_and_nothing_moves():
    """The poll saw it at work; the read of the press finds an approval. Refused, the view as it was. Would catch: the
    rule asked of the last poll's row, two seconds old, or the tab changed before the rule is asked."""
    asked = make_row(status="waiting", state="blocked", waitingFor="permission prompt")  # as listed now
    rig, inputs, shown, _ = rig_of(make_row(status="busy", state="working"), fresh=asked)
    rig.hub.apply(away)                                                      # elsewhere
    before = place(rig)                                                      # as it was
    with pytest.raises(ValueError, match="^this session needs approval: answer it first$"):
        run(inputs.reference(APP, 1))
    assert place(rig) == before and shown.put == 0                           # nothing moved, nothing drawn


def test_another_session_selected_while_the_list_is_read_refuses():
    """The selection moves during the read. Would catch: the facts gathered before it, and a text for one session
    typed into another."""
    rig, *_ = rig_of()
    moves = Listed(make_row(), meanwhile=lambda: rig.hub.apply(lambda view: select(view, "0000000b")))
    inputs, _ = inputs_over(rig, make_row(), moves)                          # the same, moved meanwhile
    with pytest.raises(ValueError, match=f"^{NotTyped.MOVED.value}$"):
        run(inputs.reference(APP, 1))


def test_a_pane_that_ended_while_the_list_was_read_refuses():
    """The attach ends during the read. Would catch: the pane judged before the read."""
    rig, *_ = rig_of()
    ended = {**rig.hub.state()["terminal"], "alive": False}                  # the pty gone
    inputs, _ = inputs_over(rig, make_row(), Listed(make_row(), meanwhile=lambda: rig.hub.put("terminal", ended)))
    with pytest.raises(ValueError, match=f"^{NotTyped.NOT_ATTACHED.value}$"):
        run(inputs.reference(APP, 1))


def test_a_list_that_cannot_be_read_refuses():
    """Nothing known: nothing typed."""
    _rig, inputs, *_ = rig_of(readable=False)
    with pytest.raises(ValueError, match=f"^{NotTyped.UNREAD.value}$"):
        run(inputs.reference(APP, 1))


def test_each_session_is_asked_of_its_own_cli_and_one_that_cannot_say_every_wait_is_given_the_text():
    """A session of another account, idle, then one of a CLI whose list does not tell every wait. Would catch: the default
    CLI asked of every session (it does not list this one), a text refused in every session of Codex's and Pi's."""
    rig, *_ = rig_of()
    own = make_row()                                                         # as its CLI lists it
    row = full_row("work", own)                                              # as the app names it
    rig.hub.apply(lambda view: select(view, row.key))                        # selected
    rig.hub.put("terminal", {**rig.hub.state()["terminal"], "session": row.key})  # and shown
    first, second = Listed(make_row("0000000b")), Listed(own, id="work")     # the default one does not know it
    inputs, _ = inputs_over(rig, row, first, second)                         # two CLIs
    assert run(inputs.reference(APP, 1)) == {"text": "src/app.py:1 "}        # it may be typed
    assert (first.read, second.read) == (0, 1)                               # its own was asked, alone
    mute = Listed(own, id="work", can=Capabilities(LINE, live=LISTED))       # it does not tell each of its waits
    inputs, _ = inputs_over(rig, row, first, mute)                           # in its place
    assert run(inputs.reference(APP, 1)) == {"text": "src/app.py:1 "}
    assert run(inputs.dropped(["/home/user/1.png"])) == {"texts": ["'/home/user/1.png' "]}


def test_no_session_selected_is_said():
    """Would catch: a reference typed into whatever the pane shows."""
    rig, inputs, _, source = rig_of()
    rig.hub.apply(lambda view: replace(view, selected=None))                 # none
    with pytest.raises(LookupError, match="^no session is selected$"):
        run(inputs.reference(APP, 1))
    assert source.read == 0                                                  # no list read


@pytest.mark.parametrize("path, words", [
    ("leak.txt", "leak.txt lies outside the checkout"),                      # a link that leads out
    ("up/secret.txt", "up/secret.txt lies outside the checkout"),            # through a folder that does
    ("gone.py", "gone.py: no such file or folder in the checkout"),
    ("ring/loop", "ring/loop: could not be read (too many levels of symbolic links)"),  # a link to itself
])
def test_a_file_out_of_the_folder_or_not_there_is_refused_before_the_list_is_read(path, words):
    """Links followed, as every read. Would catch: a path only checked as text, a link's target named to the
    session."""
    rig, inputs, _, source = rig_of()
    rig.fs.add_file("/home/user/secret.txt", "s\n")                          # outside the checkout
    rig.fs.add_link("leak.txt", "/home/user/secret.txt"), rig.fs.add_link("up", "/home/user")  # two ways out
    rig.fs.add_link("ring/loop", "loop")                                     # a link to itself
    with pytest.raises((ValueError, OSError)) as refused:
        run(inputs.reference(path, 1))
    assert str(refused.value) == words and source.read == 0                  # said in the app's words; no list read


@pytest.mark.parametrize("path", ["../secret.txt", "/etc/passwd", "a/../../b"])
def test_a_path_that_climbs_or_is_absolute_is_refused(path):
    """Refused as text, before any read."""
    _rig, inputs, _, source = rig_of()
    with pytest.raises(ValueError, match="^reference takes a path inside the selected session's checkout, not "):
        run(inputs.reference(path, 1))
    assert source.read == 0                                                  # nothing asked


def test_a_link_inside_keeps_its_own_name():
    """A link to a file of the same checkout is what the pane shows: its own name is given. Would catch: the resolved
    path typed in its place."""
    rig, inputs, *_ = rig_of()
    rig.fs.add_link("now.py", f"{ROOT}/{APP}")                               # inside, leading inside
    assert run(inputs.reference("now.py", 1)) == {"text": "now.py:1 "}


def test_a_session_below_the_checkouts_top_gets_the_path_from_its_own_folder():
    """The pane's paths start at the checkout's top; the session's at its own folder. Would catch: a path the session
    cannot find."""
    _rig, inputs, *_ = rig_of(make_row(cwd=f"{ROOT}/src"))                    # started in `src`
    assert run(inputs.reference(APP, 1)) == {"text": "app.py:1 "}
    assert run(inputs.reference("README.md", 1)) == {"text": "../README.md:1 "}


def test_a_worktree_picked_in_files_gives_an_absolute_path():
    """Files shows another folder than the session's: the path is whole. Would catch: a file of the worktree named as
    if it were the session's own."""
    rig, inputs, *_ = rig_of()
    rig.changes.shown_folder = lambda row: "/home/user/other"                # picked in Files
    assert run(inputs.reference(APP, 3)) == {"text": f"{ROOT}/{APP}:3 "}     # from the shown checkout's own top


def test_a_name_that_would_send_the_prompt_is_refused():
    """A file's name with a line's end, on the disk and open. Would catch: a name typed as it is."""
    rig, inputs, _, source = rig_of()
    rig.fs.add_file("a\nrm -rf x.py", "s\n")                                 # a name another program wrote
    with pytest.raises(ValueError, match="^the file's name holds a control character$"):
        run(inputs.reference("a\nrm -rf x.py", 1))
    assert source.read == 0                                                  # no list read


def test_dropped_files_give_their_paths_and_nothing_of_them_is_read():
    """Two files outside the checkout, one of them not there: the desktop gave the paths. Would catch: two files in one
    text, in which some CLIs see no picture; a dropped file refused as a reference's is, one read to know
    what it is, the session left out of sight."""
    rig, inputs, shown, source = rig_of()
    rig.hub.apply(lambda view: set_tab(view, Tab.DIFF))                      # another tab in front
    before = (list(rig.fs.listed), list(rig.fs.read), list(rig.fs.looked))   # what was read of the disk so far
    answer = run(inputs.dropped(["/home/user/a plan.pdf", "/gone/b.png"]))   # as the page sends them
    assert answer == {"texts": ["'/home/user/a plan.pdf' ", "'/gone/b.png' "]}  # each a text of its own, in order
    assert (rig.fs.listed, rig.fs.read, rig.fs.looked) == before and source.read == 1  # no disk; its list, once
    assert rig.hub.view.tab is Tab.SESSION and shown.put == 1                # in sight, drawn


def test_a_drop_is_under_the_same_rule():
    """A session that asks for an approval, then no session at all. Would catch: a drop that goes past the rule, whose
    text would answer."""
    asked = make_row(status="waiting", state="blocked", waitingFor="permission prompt")  # as listed now
    rig, inputs, shown, source = rig_of(make_row(status="busy", state="working"), fresh=asked)
    with pytest.raises(ValueError, match="^this session needs approval: answer it first$"):
        run(inputs.dropped(["/home/user/1.png"]))
    assert shown.put == 0 and source.read == 1                               # asked, and nothing moved
    rig.hub.apply(lambda view: replace(view, selected=None))                 # none
    with pytest.raises(LookupError, match="^no session is selected$"):
        run(inputs.dropped(["/home/user/1.png"]))


def test_words_for_the_session_in_front_alone():
    """Would catch: the first words of the leading written into another session, or into a question."""
    rig, inputs, _shown, _source = rig_of()
    key = rig.hub.view.selected
    assert run(inputs.words(key, lambda row: f"for {row.key}")) == {"text": f"for {key}"}
    with pytest.raises(ValueError, match="another"):
        run(inputs.words("another0", lambda _row: "x"))
    _rig, inputs, _shown, _source = rig_of(fresh=make_row(status="waiting", waitingFor="permission prompt"))
    with pytest.raises(ValueError, match="approval"):
        run(inputs.words(key, lambda _row: "x"))

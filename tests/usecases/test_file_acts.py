"""`FileActs` behind `reveal-file` and `open-default`: a Files row's path (relative to the session's checkout) shown
selected in its folder, or opened with the default program. The path is read as `open-file` reads its own before
anything is looked at; `reveal-file` shows a link as itself (its parent confined, the item `lstat`ed), `open-default`
follows every link and hands the adapter the resolved path. Expected values are written out here."""
import asyncio                                                               # the table's call

import pytest                                                                # the refusals

from ade.adapters.default_app import DefaultAppError, unopened               # the opener's one error; its words
from ade.adapters.file_manager import FileManagerError                       # the file manager's one error
from ade.model.command import Kind                                           # who may call
from ade.usecases.commands.arrange import SPECS                              # the declared commands
from ade.usecases.commands.table import PAGE_CALLER, Caller, Via             # the page; an outside caller
from ade.usecases.file_acts import FileActs                                  # under test
from tests.fakes.default_app import FakeDefaultApp                           # opens nothing, keeps the paths
from tests.fakes.file_manager import FakeFileManager                         # shows nothing, keeps the paths
from tests.usecases.rig import Rig                                           # the real wiring over the fakes
from tests.usecases.test_links import Listed                                 # the rows of the last poll
from tests.usecases.tree_rig import ROOT, TreeRig, make_row, run             # a checkout in memory, a hub

ODD = ["a b.md", "notes.md:12", "it's.md", "café.md", 'say "hi".md']         # names the screen's reading would refuse


class DiskFiles(FakeFileManager):
    """The fake file manager, its one `lstat` answered by the rig's in-memory disk: a file, a folder or a link
    (one that leads nowhere included) is there."""

    def __init__(self, fs):
        """Over `fs`, the rig's disk."""
        super().__init__()                                                   # keeps what it would show
        self._fs = fs                                                        # files, folders, links

    def exists(self, path):
        """True for anything at `path` on the in-memory disk, never following a final link."""
        full = str(path)                                                     # absolute
        return full in self._fs.files or full in self._fs.dirs or full in self._fs.links


class NoDisk:
    """A `Changes` that fails the test at its first use: nothing may be read."""

    def __getattr__(self, name):
        """Any method asked for is a read the rule forbids."""
        raise AssertionError(f"read before the path was checked: {name}")   # fails the test


def acts_rig(*paths: str, cwd: str = ROOT) -> "tuple[TreeRig, FileActs, DiskFiles, FakeDefaultApp]":
    """A checkout at ROOT holding `paths`, a session in `cwd` selected, `FileActs` over it."""
    rig, row = TreeRig(), make_row(cwd=cwd)                                  # the checkout; the session
    if cwd != ROOT:                                                          # started below the checkout's top
        rig.git.roots[cwd] = ROOT                                            # git says where it lies
    for path in paths:                                                       # each file inside
        rig.fs.add_file(path, "a\n")                                         # on the in-memory disk
    rig.select(row)                                                          # its session selected
    files, app = DiskFiles(rig.fs), FakeDefaultApp()                         # keep what they would show, open
    return rig, FileActs(rig.hub, Listed(row), rig.changes, files, app), files, app  # as `register` builds it


@pytest.mark.parametrize("name", ODD)
def test_a_name_the_screen_would_misread_is_shown_and_opened_as_it_is(name):
    """A space, a `:12` suffix, a quote, a letter outside ASCII: a name, never cut or refused. Would catch: the
    screen's reading (`clean_clicked`) reused for a Files path."""
    _rig, acts, files, app = acts_rig(f"docs/{name}")
    assert run(acts.reveal(f"docs/{name}")) == {"shown": "item", "target": f"docs/{name}", "problem": None}
    assert run(acts.open_default(f"docs/{name}")) == {"opened": "default-program", "target": f"docs/{name}",
                                                      "problem": None}
    assert files.revealed == [f"{ROOT}/docs/{name}"] and app.opened == [f"{ROOT}/docs/{name}"]


def test_a_folder_is_shown_and_the_opener_says_it_is_a_folder():
    """Shown selected in its parent; the opener's refusal (`is a folder`) is the answer's problem. Would catch: a
    folder refused by the file manager, or handed to the opener as if it were a file."""
    rig, acts, files, app = acts_rig("src/app.py")
    app.kinds[f"{ROOT}/src"] = "folder"                                      # what the real `stat` would find
    assert run(acts.reveal("src"))["shown"] == "item" and files.revealed == [f"{ROOT}/src"]
    assert run(acts.open_default("src")) == {"opened": None, "target": "src", "problem": {
        "kind": "default-app", "message": "not opened: src: is a folder", "raw": None}}
    assert app.opened == []                                                  # nothing opened


def test_a_link_inside_is_shown_as_itself_and_opened_through_it():
    """`reveal-file` shows the link at its own place; `open-default` opens what it leads to, resolved. Would catch:
    the target shown instead of the link, or the typed path handed to the opener."""
    rig, acts, files, app = acts_rig("README.md")
    rig.fs.add_link("docs/readme-link.md", f"{ROOT}/README.md")              # inside, to a file inside
    assert run(acts.reveal("docs/readme-link.md"))["target"] == "docs/readme-link.md"
    assert files.revealed == [f"{ROOT}/docs/readme-link.md"]                 # the link itself
    assert run(acts.open_default("docs/readme-link.md"))["opened"] == "default-program"
    assert app.opened == [f"{ROOT}/README.md"]                               # the resolved file, exactly


def test_a_link_leading_out_is_shown_as_itself_and_never_opened():
    """Shown at its place in the tree; `open-default` refuses it in `links.py`'s words. Would catch: a file outside
    the checkout opened by way of a link."""
    rig, acts, files, app = acts_rig("README.md")
    rig.fs.add_file("/home/user/outside.txt", "x\n")                         # outside the checkout
    rig.fs.add_link("leak", "/home/user/outside.txt")                        # inside, leading out
    assert run(acts.reveal("leak"))["shown"] == "item" and files.revealed == [f"{ROOT}/leak"]
    with pytest.raises(ValueError, match="^not opened: leak lies outside the checkout of "):
        run(acts.open_default("leak"))
    assert app.opened == []                                                  # nothing opened


def test_a_link_that_leads_nowhere_is_shown_as_itself():
    """One `lstat` finds it: shown; the confinement refuses to follow it, so it is never opened. Would catch: a
    dangling link said to be missing, or its nowhere handed on."""
    rig, acts, files, app = acts_rig("README.md")
    rig.fs.add_link("dangling", f"{ROOT}/gone.md")                           # leads nowhere
    assert run(acts.reveal("dangling"))["shown"] == "item" and files.revealed == [f"{ROOT}/dangling"]
    with pytest.raises(ValueError, match="^not opened: dangling "):
        run(acts.open_default("dangling"))
    assert app.opened == []


def test_a_parent_that_leaves_through_a_link_is_outside():
    """A folder link leading out, then a name under it: refused for both acts. Would catch: a file outside shown
    or opened because its parent was taken as written."""
    rig, acts, files, app = acts_rig("README.md")
    rig.fs.add_file("/home/user/elsewhere/notes.md", "x\n")                  # outside
    rig.fs.add_link("out", "/home/user/elsewhere")                           # a folder link leading out
    with pytest.raises(ValueError, match="^not shown: out/notes.md lies outside the checkout of "):
        run(acts.reveal("out/notes.md"))
    with pytest.raises(ValueError, match="^not opened: out/notes.md lies outside the checkout of "):
        run(acts.open_default("out/notes.md"))
    assert files.revealed == [] and app.opened == []


def test_a_path_that_is_not_there_is_refused_in_the_words_of_links():
    """A deleted file (a ghost row): refused, nothing shown or opened. Would catch: its folder shown instead."""
    _rig, acts, files, app = acts_rig("src/app.py")
    with pytest.raises(ValueError, match="^not shown: src/legacy.py: No such file or directory$"):
        run(acts.reveal("src/legacy.py"))
    with pytest.raises(ValueError, match="^not opened: src/legacy.py: No such file or directory$"):
        run(acts.open_default("src/legacy.py"))
    assert files.revealed == [] and app.opened == []


@pytest.mark.parametrize("path", [f"{ROOT}/src/app.py", "/etc/passwd", "..", "../x", "src/../../x"])
def test_an_absolute_path_and_a_climb_are_refused_before_any_read(path):
    """Refused as `open-file` refuses them, before the checkout is located or the disk looked at. Would catch: a
    path read first and refused after, or a climb that `normpath` hides."""
    files, app = FakeFileManager(), FakeDefaultApp()                         # keep what they would do
    acts = FileActs(TreeRig().hub, Listed(make_row()), NoDisk(), files, app)  # any read fails the test
    with pytest.raises(ValueError, match="^reveal-file takes a path inside the selected session's checkout"):
        run(acts.reveal(path))
    with pytest.raises(ValueError, match="^open-default takes a path inside the selected session's checkout"):
        run(acts.open_default(path))
    assert files.revealed == [] and app.opened == []


def test_the_checkout_itself_is_refused():
    """`.` names the checkout, never a row of the tree. Would catch: the checkout's own parent opened."""
    _rig, acts, files, app = acts_rig("src/app.py")
    with pytest.raises(ValueError, match="^not shown: . is the checkout itself"):
        run(acts.reveal("."))
    with pytest.raises(ValueError, match="^not opened: ./ is the checkout itself"):
        run(acts.open_default("./"))
    assert files.revealed == [] and app.opened == []


def test_the_adapters_failures_are_the_answers_problems():
    """No file manager, no opener: said, never raised to the page as a failed command."""
    _rig, acts, files, app = acts_rig("src/app.py")
    files.answer = FileManagerError("no file manager could be started: xdg-open: No such file or directory")
    app.error = DefaultAppError("no default program could be started: xdg-open: No such file or directory")
    assert run(acts.reveal("src/app.py"))["problem"] == {"kind": "file-manager", "message": "not shown: src/app.py: "
                                                         "no file manager could be started: xdg-open: No such file or "
                                                         "directory", "raw": None}
    assert run(acts.open_default("src/app.py")) == {"opened": None, "target": "src/app.py", "problem": {
        "kind": "default-app", "message": "not opened: src/app.py: no default program could be started: xdg-open: "
                                          "No such file or directory", "raw": None}}


def test_an_opener_that_answered_a_failure_is_the_answers_problem():
    """`xdg-open` answered 4 (no program for the type): the adapter's words, code and meaning, reach the answer.
    Would catch: a failed opener said as opened, or its words lost on the way."""
    _rig, acts, _files, app = acts_rig("src/app.py")                         # a plain file listed
    app.error = DefaultAppError(unopened(4))                                 # the adapter's own words
    assert run(acts.open_default("src/app.py")) == {"opened": None, "target": "src/app.py", "problem": {
        "kind": "default-app", "message": "not opened: src/app.py: no program opened it: xdg-open answered 4 "
                                          "(the action failed)", "raw": None}}


def test_no_session_selected_and_no_opener_are_said():
    """Would catch: a path read against no checkout, or an `AttributeError` from a backend built without the
    opener."""
    rig, files = TreeRig(), FakeFileManager()                                # nothing selected
    acts = FileActs(rig.hub, Listed(), rig.changes, files, FakeDefaultApp())  # no row listed
    with pytest.raises(LookupError, match="^not shown: a.py names a file, and no session is selected$"):
        run(acts.reveal("a.py"))
    with pytest.raises(LookupError, match="^not opened: a.py names a file, and no session is selected$"):
        run(acts.open_default("a.py"))
    rig, bare, _files, _app = acts_rig("a.py")                               # a session selected
    bare = FileActs(rig.hub, Listed(make_row()), rig.changes, files, None)   # built without the opener
    with pytest.raises(RuntimeError, match="^not opened: a.py: no default program can be started here$"):
        run(bare.open_default("a.py"))


@pytest.mark.parametrize("name", ["a.exe", "a.JAR", "a.desktop", "a.txt.AppImage", "dir/a.msi"])
def test_a_program_is_opened_by_nobody_on_any_system(name):
    """Would catch: a program handed to another one that runs it (an archive of Java, one of another system)."""
    _rig, acts, files, app = acts_rig(name)                                  # it is there, a plain file
    with pytest.raises(ValueError, match="is of a kind that can start a program, and none is started from here"):
        run(acts.open_default(name))                                         # refused
    assert app.opened == [] and run(acts.reveal(name))["shown"] == "item"    # its place is shown all the same


def test_a_session_below_the_checkouts_top_uses_the_checkout_path():
    """Row in `billing/`: the path the row carries (`billing/x.py`) is the checkout's, never joined to the folder
    again. Would catch: `<checkout>/billing/billing/x.py`."""
    _rig, acts, files, app = acts_rig("billing/x.py", cwd=f"{ROOT}/billing")
    assert run(acts.reveal("billing/x.py"))["shown"] == "item" and files.revealed == [f"{ROOT}/billing/x.py"]
    run(acts.open_default("billing/x.py"))                                   # opened
    assert app.opened == [f"{ROOT}/billing/x.py"]                            # the same file


def test_a_row_is_left_to_the_window_that_asks_where_a_file_manager_stays_behind():
    """The same way as a clicked path's (`show_in_folder`), with this act's own words for a refusal. Would catch: one of
    the ways to ask for the file manager that still opens it behind the app."""
    _rig, acts, files, _app = acts_rig("src/app.py")
    files.behind = True                                                      # the third host's desktop
    assert run(acts.reveal("src/app.py", window=True)) == {
        "shown": "window", "target": "src/app.py", "problem": None, "path": f"{ROOT}/src/app.py"}
    assert files.revealed == [] and run(acts.reveal("src/app.py"))["shown"] == "item"  # a browser asks: shown here
    files.answer = FileManagerError("made up: on another computer")          # the adapter's own refusal
    assert run(acts.reveal("src", window=True)) == {"shown": None, "target": "src", "problem": {
        "kind": "file-manager", "message": "not shown: src: made up: on another computer", "raw": None}}


def test_the_two_commands_are_declared_and_reached_through_the_table(tmp_path):
    """`reveal-file` is open and changes the view as `reveal-link` does; `open-default` is a person's, refused at
    the control endpoint; both take one path, the first also who asks. Would catch: a session starting the desktop's
    opener, or a command the table does not reach."""
    specs = {spec.name: spec for spec in SPECS}                              # the family's commands
    assert (specs["reveal-file"].kind, specs["reveal-file"].changes_view) == (Kind.OPEN, True)
    assert (specs["open-default"].kind, specs["open-default"].changes_view) == (Kind.PERSON, False)
    assert [(a.name, a.type) for a in specs["reveal-file"].args + specs["open-default"].args] == [
        ("path", "path"), ("window", "bool"), ("path", "path"), ("listed", "bool"), ("window", "bool")]  # the pane's
    rig = Rig(tmp_path)                                                      # the real wiring
    outside = Caller(Via.CONTROL, None, "a script")                          # a session's call
    assert asyncio.run(rig.table.call("open-default", {"path": "a.py"}, outside)) == {
        "ok": False, "error": "open-default: only the person does this, in HAIDES's window"}
    assert asyncio.run(rig.table.call("reveal-file", {"path": "/a.py"}, PAGE_CALLER)) == {
        "ok": False, "error": "reveal-file takes a path inside the selected session's checkout, not '/a.py'"}
    assert rig.file_manager.revealed == [] and rig.default_app.opened == []  # nothing shown, nothing opened

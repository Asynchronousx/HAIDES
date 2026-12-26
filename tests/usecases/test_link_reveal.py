"""`Links.reveal_clicked` behind `reveal-link`: the one clicked string shown in the file manager, selected in its
folder. A path inside the selected session's checkout goes through the same reading as `open-link`; a path outside
it that exists is shown too (`there` of the fake), and its underline is the `link` check's third kind, `outside`.
Nothing else is opened, and the file pane is never touched. Expected values are written out here."""
import asyncio                                                               # the table's call

import pytest                                                                # the refusals

from ade.adapters.file_manager import FileManagerError                       # the adapter's one error
from ade.usecases.commands.arrange import SPECS, STAGE                       # the declared commands
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller record
from ade.usecases.links import Links                                         # under test
from tests.fakes.browser import FakeBrowser                                  # opens nothing
from tests.fakes.file_manager import FakeFileManager                         # shows nothing, keeps the paths
from tests.usecases.rig import Rig                                           # the real wiring over the fakes
from tests.usecases.test_links import Listed                                 # the rows of the last poll
from tests.usecases.tree_rig import ROOT, TreeRig, make_row, run             # a checkout in memory, a hub

OUT = "/home/user/elsewhere/notes.md"                                        # a file outside the checkout


def reveal_rig(*paths: str) -> "tuple[TreeRig, Links, FakeFileManager]":
    """A checkout holding `paths`, its session selected, `Links` over it with a fake file manager."""
    rig, row = TreeRig(), make_row()                                         # the checkout at ROOT
    for path in paths:                                                       # each file inside
        rig.fs.add_file(path, "a\n")                                         # on the fake disk
    rig.select(row)                                                          # its session selected
    files = FakeFileManager()                                                # keeps what it would show
    return rig, Links(rig.hub, Listed(row), rig.changes, FakeBrowser(), files), files  # as `register` builds it


def test_a_path_inside_is_shown_by_its_absolute_path_and_the_pane_is_untouched():
    """Would catch: a relative path handed to the file manager, a second call, or the file pane opened too."""
    rig, links, files = reveal_rig("src/app.py")
    before = rig.hub.state()["view"]                                         # the view now
    assert run(links.reveal_clicked("src/app.py")) == {"shown": "item", "target": "src/app.py", "problem": None}
    assert files.revealed == [f"{ROOT}/src/app.py"] and rig.hub.state()["view"] == before


@pytest.mark.parametrize("text", ['"src/app.py:12:3",', "./src/app.py", "../project-1/src/app.py",
                                  f"{ROOT}/src/app.py"])
def test_the_forms_open_link_reads_are_read_the_same(text):
    """A position, `./`, a `../` that stays inside, an absolute path: the same file. Would catch: a reading of its
    own beside `open-link`'s."""
    _rig, links, files = reveal_rig("src/app.py")
    assert run(links.reveal_clicked(text))["target"] == "src/app.py"
    assert files.revealed == [f"{ROOT}/src/app.py"]


def test_a_folder_is_given_as_it_is():
    """A folder is shown like a file, selected in its parent. Would catch: a folder refused, or opened inside."""
    _rig, links, files = reveal_rig("src/app.py")
    assert run(links.reveal_clicked("src"))["shown"] == "item" and files.revealed == [f"{ROOT}/src"]


def test_the_refusals_say_why_and_show_nothing():
    """An address, a word, a file gone, a path outside that is not there: refused in `open-link`'s words, `shown`
    for `opened`. Would catch: an address sent to the file manager, or a missing file's folder opened."""
    _rig, links, files = reveal_rig("src/app.py")
    with pytest.raises(ValueError, match="not shown: https://made-up.invalid/x is an address"):
        run(links.reveal_clicked("https://made-up.invalid/x"))
    with pytest.raises(ValueError, match="neither a path nor an http or https address"):
        run(links.reveal_clicked("two words"))
    with pytest.raises(ValueError, match="^not shown: src/gone.py: No such file or directory$"):
        run(links.reveal_clicked("src/gone.py"))
    for text in ("../outside.txt", OUT):                                     # outside, and not there
        with pytest.raises(ValueError, match=f"^not shown: {text}: No such file or directory$"):
            run(links.reveal_clicked(text))
    assert files.revealed == []                                              # nothing shown


def test_no_session_selected_is_a_lookup_refusal():
    """Would catch: a path read against no checkout."""
    rig, files = TreeRig(), FakeFileManager()                                # nothing selected
    links = Links(rig.hub, Listed(), rig.changes, FakeBrowser(), files)      # no row listed
    with pytest.raises(LookupError, match="no session is selected"):
        run(links.reveal_clicked("src/app.py"))
    assert files.revealed == []


def test_a_file_manager_that_cannot_start_is_a_problem():
    """Would catch: the adapter's error lost, or raised to the page as a failed command."""
    _rig, links, files = reveal_rig("src/app.py")
    files.answer = FileManagerError("no file manager could be started: xdg-open: No such file or directory")
    answer = run(links.reveal_clicked("src/app.py"))
    assert answer == {"shown": None, "target": "src/app.py", "problem": {
        "kind": "file-manager", "message": "no file manager could be started: xdg-open: No such file or directory",
        "raw": None}}


def test_a_path_outside_that_exists_is_shown_and_underlined_as_outside():
    """Outside and there: the file manager gets its absolute path once, `target` is that path, the pane untouched;
    `link` says `outside`. Would catch: an outside file refused (the person's «feels like a bug»), or opened in the
    pane."""
    rig, links, files = reveal_rig("src/app.py")
    files.there.add(OUT)                                                     # on the made-up disk
    before = rig.hub.state()["view"]                                         # the view now
    assert run(links.would_open(OUT)) == {"kind": "outside", "target": OUT}
    assert run(links.reveal_clicked(OUT)) == {"shown": "item", "target": OUT, "problem": None}
    assert files.revealed == [OUT] and rig.hub.state()["view"] == before
    with pytest.raises(ValueError, match="lies outside"):                    # `open-link` says it as before
        run(links.open_clicked(OUT))


def test_a_climb_out_and_a_link_leading_out_are_outside():
    """`../` leaving the checkout and a link inside that leads out are read as written, never through the link.
    Would catch: the link's target shown instead of the path the screen wrote."""
    rig, links, files = reveal_rig("src/app.py")
    rig.fs.add_dir("/home/user/elsewhere")                                   # a folder outside
    rig.fs.add_link("out", "/home/user/elsewhere")                           # inside, leading out
    files.there.update({"/home/user/sibling.md", f"{ROOT}/out/notes.md"})    # both there
    assert run(links.would_open("../sibling.md")) == {"kind": "outside", "target": "/home/user/sibling.md"}
    assert run(links.would_open("out/notes.md")) == {"kind": "outside", "target": f"{ROOT}/out/notes.md"}


def test_the_home_form_is_read_from_the_home_folder():
    """`~/x` outside and there is shown from the fake's home; `~/…` naming a file inside opens in the pane and
    `link` says `file`. Would catch: `~` read as a folder of the checkout only, or the home's path refused."""
    rig, links, files = reveal_rig("src/app.py")
    files.there.add("/home/user/x.md")                                       # in the made-up home
    assert run(links.reveal_clicked("~/x.md")) == {"shown": "item", "target": "/home/user/x.md", "problem": None}
    inside = "~/project-1/src/app.py"                                        # the checkout lies in the home
    assert run(links.would_open(inside)) == {"kind": "file", "target": "src/app.py"}
    assert run(links.open_clicked(inside))["opened"] == "file" and rig.hub.state()["view"]["file"] == "src/app.py"
    assert files.revealed == ["/home/user/x.md"]                             # nothing else shown


def test_a_folder_named_tilde_inside_the_checkout_is_read_first():
    """Would catch: a `~` folder of the checkout skipped for the home."""
    _rig, links, files = reveal_rig("~/x.md")
    files.there.add("/home/user/x.md")                                       # the home has one too
    assert run(links.would_open("~/x.md")) == {"kind": "file", "target": "~/x.md"}


def test_the_root_and_what_lies_under_it_are_never_underlined():
    """`/run` exists: still no underline (a slash command on a terminal). Would catch: `/` or `/name` underlined."""
    _rig, links, files = reveal_rig("src/app.py")
    files.there.update({"/", "/run"})                                        # both there
    assert run(links.would_open("/run")) is None and run(links.would_open("/")) is None


def test_the_window_that_asks_shows_a_path_itself_where_a_file_manager_stays_behind():
    """`behind`, the third host's desktop: the path chosen and checked as ever, and handed to the app's own window with
    nothing shown here. Would catch: Explorer behind the app; the window of another host asked for nothing; a path the
    checks refuse handed on; a page in a browser left with no file manager at all."""
    _rig, links, files = reveal_rig("src/app.py")
    files.there.add(OUT)                                                     # one outside the checkout, there
    inside = {"shown": "item", "target": "src/app.py", "problem": None}      # shown by the backend
    assert run(links.reveal_clicked("src/app.py", window=True)) == inside    # the first host: whoever asks
    files.behind = True                                                      # the third one's desktop
    assert run(links.reveal_clicked("src/app.py")) == inside                 # a browser asks: as without a window
    files.revealed.clear()                                                   # from here
    own = {"shown": "window", "problem": None}                               # the window's to show
    assert run(links.reveal_clicked("src/app.py", window=True)) == {
        **own, "target": "src/app.py", "path": f"{ROOT}/src/app.py"}
    assert run(links.reveal_clicked(OUT, window=True)) == {**own, "target": OUT, "path": OUT}
    with pytest.raises(ValueError, match="No such file or directory"):       # not there: refused before any window
        run(links.reveal_clicked("/home/user/gone.md", window=True))
    files.answer = FileManagerError("made up: on another computer")          # the adapter's own refusal
    assert run(links.reveal_clicked("src/app.py", window=True)) == {"shown": None, "target": "src/app.py", "problem": {
        "kind": "file-manager", "message": "made up: on another computer", "raw": None}}
    assert files.revealed == []                                              # nothing was shown from here


def test_reveal_link_is_one_command_with_one_text_argument(tmp_path):
    """Declared beside `open-link` with the same kind and argument, and one call of the use case through the table; who
    asks is its other one. Would catch: the command left out of the table, an argument of its own, or a handler that
    decides by itself."""
    specs = {spec.name: spec for spec in SPECS}                              # the family's commands
    text, window, session = specs["reveal-link"].args                        # what was clicked; who asks; whose window
    assert (specs["reveal-link"].kind, (text, session)) == (specs["open-link"].kind, specs["open-link"].args)
    assert (window.name, window.type, window.required) == ("window", "bool", False)
    assert STAGE["reveal-link"] == STAGE["open-link"]                        # the same build label
    rig = Rig(tmp_path)                                                      # the real wiring
    refused = asyncio.run(rig.table.call("reveal-link", {"text": "two words"}, PAGE_CALLER))
    assert refused == {"ok": False, "error": "not shown: 'two words' is neither a path nor an http or https address"}
    assert rig.file_manager.revealed == []                                   # nothing shown

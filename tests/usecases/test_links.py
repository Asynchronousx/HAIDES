"""`usecases/links` behind `open-link`: the one clicked string, cleaned by `model.paths.clean_clicked`; a path inside
the selected session's checkout opens in the file pane (confined after every link is followed, as every read); an
http(s) address is handed to `Browser.open_window` and to nothing else; everything else is refused with why.
"""
import asyncio                                                               # the table's call

import pytest                                                                # the refusals

from ade.model.state import CountsState, DiffPanel, FileState                # the Diff tab as pushed
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller record
from ade.usecases.links import Links                                         # under test
from tests.fakes.browser import FakeBrowser                                  # opens nothing, keeps the addresses
from tests.fakes.file_manager import FakeFileManager                         # shows nothing
from tests.usecases.rig import Rig                                            # the real wiring over the fakes
from tests.usecases.tree_rig import ROOT, TreeRig, make_row, run             # a checkout in memory, a hub


class Listed:
    """The rows of the last poll, as `Sessions.rows()` gives them."""

    def __init__(self, *rows):
        """These rows, in order."""
        self._rows = tuple(rows)                                             # as listed

    def rows(self):
        """The rows."""
        return self._rows                                                    # as listed


def links_over(rig: TreeRig, *rows) -> "tuple[Links, FakeBrowser]":
    """`Links` over the rig's hub and C's `Changes`, the given rows listed, a fake browser."""
    browser = FakeBrowser()                                                  # keeps what it would open
    return Links(rig.hub, Listed(*rows), rig.changes, browser, FakeFileManager()), browser  # as `register` builds it


def test_a_path_inside_opens_in_the_file_pane():
    """A path as the screen shows it (relative to the session's folder, with its `:line:col`, in quotes) opens in
    the file pane, in text mode; the view's file is it. Would catch: a path opened in the browser, or the
    position kept in the path."""
    rig, row = TreeRig(), make_row()
    rig.fs.add_file("src/app.py", "a\n")
    rig.select(row)
    links, browser = links_over(rig, row)
    answer = run(links.open_clicked('"src/app.py:12:3",'))                   # as it stands on the screen
    assert answer == {"opened": "file", "target": "src/app.py", "problem": None}
    state = rig.hub.state()                                                  # as pushed
    assert state["view"]["file"] == "src/app.py" and state["panels"]["file"] == {"path": "src/app.py", "mode": "text",
                                                                                 "note": None, "file_kind": "code"}
    assert browser.opened == []                                              # nothing else opened


def test_a_tools_line_opens_the_file_between_its_brackets():
    """`Update(src/app.py)` on the screen opens `src/app.py`, with a position or cut off by a space too; a file whose
    own name holds brackets opens as itself."""
    # Catches: the line a session prints for each file it touches opening nothing, or the wrong one of two files.
    rig, row = TreeRig(), make_row()
    for path in ("src/app.py", "a(b).py", "b"):                              # `b`: what a wrong reading would find
        rig.fs.add_file(path, "a\n")
    rig.select(row)
    links, browser = links_over(rig, row)
    for text, path in (("Update(src/app.py)", "src/app.py"), ("Read(src/app.py:12)", "src/app.py"),
                       ("Read(src/app.py", "src/app.py"), ("a(b).py", "a(b).py"), ("Read(a(b).py:3)", "a(b).py")):
        assert run(links.would_open(text)) == {"kind": "file", "target": path}, text  # underlined
        assert run(links.open_clicked(text)) == {"opened": "file", "target": path, "problem": None}, text  # opened
        assert rig.hub.view.file == path                                     # in the file pane
    assert browser.opened == []                                              # nothing else opened


def test_an_absolute_path_inside_that_changed_opens_its_diff():
    """An absolute path inside the checkout, listed by the Diff tab, opens in `diff` mode (the rule of
    `open-file`). Would catch: a changed file shown as plain text from a link."""
    rig, row = TreeRig(), make_row()
    rig.fs.add_file("src/app.py", "a\n")
    rig.select(row)
    rig.hub.put("panels.diff", DiffPanel(label="", first=[FileState(path="src/app.py", status="modified", counts=None,
                                         old_path=None, drawable=True)], listed=[], second=[],
                                         counts=CountsState(added=0, removed=0), notes=[]))  # the Diff tab lists it
    links, _ = links_over(rig, row)
    run(links.open_clicked(f"{ROOT}/src/app.py"))
    assert rig.hub.state()["panels"]["file"] == {"path": "src/app.py", "mode": "diff", "note": None, "file_kind": "code"}


def test_a_path_outside_and_a_link_leaving_the_checkout_are_refused():
    """A path outside the checkout, a climbing one and a link inside that leads out are refused, saying why, and
    nothing opens. Would catch: a file outside the checkout opened from the screen."""
    rig, row = TreeRig(), make_row()
    rig.fs.add_file("/etc/passwd", "root\n"), rig.fs.add_file("/home/user/secret.txt", "s\n")  # outside
    rig.fs.add_link("leak.txt", "/home/user/secret.txt")                     # inside, leading out
    rig.select(row)
    links, browser = links_over(rig, row)
    for text in ("/etc/passwd", "../secret.txt", "leak.txt"):                # three ways out
        with pytest.raises(ValueError, match=f"not opened: {text} lies outside the checkout of made-up text 0000000a"):
            run(links.open_clicked(text))
    assert rig.hub.state()["view"]["file"] is None and rig.hub.state()["panels"]["file"] is None
    assert browser.opened == []


def test_a_path_that_does_not_exist_or_with_nothing_selected_is_refused():
    """A missing file is refused with the system's words; a path with no session selected names the reason.
    Would catch: a pane opened on a file that is not there."""
    rig, row = TreeRig(), make_row()
    links, _ = links_over(rig, row)
    with pytest.raises(LookupError, match="not opened: a.py names a file, and no session is selected"):
        run(links.open_clicked("a.py"))                                      # nothing selected yet
    rig.select(row)
    with pytest.raises(ValueError, match="not opened: nope.py: No such file or directory"):
        run(links.open_clicked("nope.py"))
    assert rig.hub.state()["panels"]["file"] is None


def test_an_http_address_goes_to_the_browser_alone():
    """An http(s) address, with its surrounding punctuation dropped, is handed to the browser; the view does
    not change. Would catch: an address opened by anything but `Browser.open_window`, or read as a path."""
    rig, row = TreeRig(), make_row()
    rig.select(row)
    links, browser = links_over(rig, row)
    before = rig.hub.state()                                                 # the view before
    answer = run(links.open_clicked("(https://example.org/docs/a_(b).html)."))
    assert answer == {"opened": "browser", "target": "https://example.org/docs/a_(b).html", "problem": None}
    assert browser.opened == ["https://example.org/docs/a_(b).html"] and rig.hub.state() == before


def test_anything_else_is_refused():
    """Another scheme, a word with a space, an empty string: refused with why, nothing opened. Would catch:
    `file:` or `javascript:` addresses opened, or a guess made from text."""
    rig, row = TreeRig(), make_row()
    rig.select(row)
    links, browser = links_over(rig, row)
    for text in ("mailto:a@b.c", "file:///etc/passwd", "javascript:alert(1)", "two words", ""):
        with pytest.raises(ValueError, match="is neither a path nor an http or https address"):
            run(links.open_clicked(text))
    assert browser.opened == [] and rig.hub.state()["panels"]["file"] is None


def test_a_browser_that_fails_is_said_as_a_problem():
    """No browser on the machine: the answer carries a `Problem` of kind `browser` with the adapter's words.
    Would catch: a failure answered as opened, or lost."""
    rig, row = TreeRig(), make_row()
    links, browser = links_over(rig, row)
    browser.unavailable = True                                               # no browser, made up
    answer = run(links.open_clicked("https://example.org/"))
    assert answer == {"opened": None, "target": "https://example.org/", "problem": {
        "kind": "browser", "message": "no browser could be started: xdg-open: No such file or directory", "raw": None}}


def test_open_link_is_one_call_through_the_table(tmp_path):
    """Through the command table, as the page sends it: an address reaches the browser; a word is refused with
    the use case's words. Would catch: `open-link` left «not built», or a handler that decides by itself."""
    rig = Rig(tmp_path)                                                      # the real wiring

    async def body():
        opened = await rig.table.call("open-link", {"text": "https://example.org/x"}, PAGE_CALLER)
        refused = await rig.table.call("open-link", {"text": "two words"}, PAGE_CALLER)
        return opened, refused
    opened, refused = asyncio.run(body())
    assert opened == {"ok": True, "result": {"opened": "browser", "target": "https://example.org/x", "problem": None}}
    assert refused == {"ok": False, "error": "not opened: 'two words' is neither a path nor an http or https address"}
    assert rig.browser.opened == ["https://example.org/x"]

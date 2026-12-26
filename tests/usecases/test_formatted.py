"""`usecases.formatted`: a Markdown file as the pieces the pane draws, read by the one way every file of the checkout is
read (confined after every link is followed, bounded, named when it is not text), its code coloured as a file's lines
are, off the loop. And the fact that tells the pane a file has this view (`usecases.filepane.pane_for`)."""
import threading                                                             # where the work runs

import pytest                                                                # the refusals

from ade.adapters.highlighter import Highlighter                             # the real classes, for one case
from ade.model.file_views import two_views                                   # by the name alone
from ade.model.paths import OutsideRoot                                      # a path that leaves the checkout
from ade.model.settings import FILE_MAX_BYTES                                # the cap per file shown
from ade.usecases.filepane import pane_for                                   # what the pane is told
from tests.fakes.highlighter import FakeHighlighter                          # plain lines
from tests.unit.model.markdown_rig import words                              # a text's runs, in one line
from tests.usecases.tree_rig import ROOT, TreeRig, make_row, run             # the rig


def test_a_page_comes_as_pieces_its_code_as_a_files_lines():
    """A heading, a paragraph, code in a list, in a quote and alone: each block of code has `lines` in the place of its
    text, coloured by its language. Would catch: code inside a container left as text, a block with no language refused,
    the count of lines lost."""
    rig, row = TreeRig(highlighter=Highlighter()), make_row()                # the real classes
    rig.fs.add_file("docs/a.md", "# T\n\nwords\n\n- ```python\n  def go():\n  ```\n\n> ```\n> x\n> ```\n\n    y\n")
    answer = run(rig.tree.formatted.read(row, "docs/a.md"))                  # as the page asks
    assert {k: answer[k] for k in ("path", "lines", "cut", "more", "note")} == {
        "path": "docs/a.md", "lines": 14, "cut": False, "more": False, "note": None}
    heading, text, items, quote, code = answer["blocks"]                     # five blocks
    assert (heading["level"], words(heading["runs"]), words(text["runs"])) == (1, "T", "words")
    assert items["items"][0]["blocks"] == [{"kind": "code", "name": "code.py", "lines": [
        [["keyword", "def"], ["", " "], ["name", "go"], ["", "():"]]]}]      # by its language
    assert quote["blocks"] == [{"kind": "code", "name": "code", "lines": [[["", "x"]]]}]  # plain
    assert code == {"kind": "code", "name": "code", "line": 13, "lines": [[["", "y"]]]}


def test_links_are_read_from_the_folder_the_file_lies_in():
    """Through a link of the checkout too: `README.md` that leads to `docs/start.md`. Would catch: a page whose links
    all miss, read from the top or from where the link stands."""
    rig, row = TreeRig(), make_row()                                         # an empty checkout
    rig.fs.add_file("docs/start.md", "[a](style.md) [b](../a.py)\n")         # beside it, and above
    rig.fs.add_link("README.md", f"{ROOT}/docs/start.md")                    # as some projects do
    for path in ("docs/start.md", "README.md"):                              # both names of it
        answer = run(rig.tree.formatted.read(row, path))                     # one file
        assert words(answer["blocks"][0]["runs"]) == "{a|file docs/style.md} {b|file a.py}"  # its folder's
        assert answer["path"] == path                                        # as it was asked


def test_a_file_outside_the_checkout_is_refused_and_nothing_is_read():
    """A climb, an absolute path elsewhere, a link that leads out. Would catch: this view as a way round the
    confinement of `file`."""
    rig, row = TreeRig(), make_row()                                         # an empty checkout
    rig.fs.add_file("/home/user/secret.md", "# s\n")                         # outside it
    rig.fs.add_link("leak.md", "/home/user/secret.md")                       # a link inside, leading out
    for path in ("../secret.md", "/home/user/secret.md", "leak.md"):         # three ways out
        with pytest.raises(OutsideRoot):                                     # refused
            run(rig.tree.formatted.read(row, path))                          # before any read
    assert rig.fs.read == []                                                 # nothing was read


def test_a_file_too_long_not_text_or_not_there_is_said():
    """The read's bound, the bound of pieces, a binary file, a folder, no file. Would catch: an uncapped read, a cut not
    said, half a file drawn as a page, bytes drawn, the system's raw words."""
    rig, row = TreeRig(), make_row()                                         # an empty checkout
    rig.fs.add_file("long.md", "word " * (FILE_MAX_BYTES // 5 + 9))          # over the cap
    rig.fs.add_file("many.md", "# a\n" * 9_000)                              # more headings than are drawn
    rig.fs.add_file("odd\nname.md", b"# a\n\x00")                            # not text, and a name with a line's end
    rig.fs.add_file("folder.md/a.txt", "a\n")                                # a folder named as a page
    read = lambda path: run(rig.tree.formatted.read(row, path))              # as the page asks
    said = lambda path: {k: v for k, v in read(path).items() if k in ("cut", "more", "note")}  # what it says of it
    assert said("long.md") == {"cut": True, "more": False, "note": None}     # as `file` says it
    assert (read("long.md")["blocks"], read("long.md")["why"]) == ([], "over 1 MB")  # its text is shown, and why
    assert said("many.md") == {"cut": False, "more": True, "note": None} and len(read("many.md")["blocks"]) == 4_000
    assert "why" not in read("many.md")                                      # drawn, with a way to the rest
    assert said("odd\nname.md") == {"cut": False, "more": False, "note": "odd\nname.md: not text"}
    assert said("folder.md") == {"cut": False, "more": False, "note": "folder.md: a folder, not a file"}
    with pytest.raises(OSError, match="gone.md: no such file or folder in the checkout"):  # the app's words
        read("gone.md")
    assert all(most == FILE_MAX_BYTES for _path, most in rig.fs.read)        # the same bound for each


def test_it_is_parsed_and_coloured_off_the_loop():
    """Would catch: 1 MB parsed on the loop, over a second with nothing served."""
    seen = []                                                                # the threads that coloured

    class Watched(FakeHighlighter):
        """Plain lines, and which thread asked for them."""
        def tokens(self, path, text):
            """The thread noted."""
            seen.append(threading.get_ident())                               # not the loop's
            return super().tokens(path, text)                                # plain
    rig, row = TreeRig(highlighter=Watched()), make_row()                    # watched
    rig.fs.add_file("a.md", "```\nx\n```\n")                                  # one block of code
    run(rig.tree.formatted.read(row, "a.md"))                                # this thread runs the loop
    assert seen and threading.get_ident() not in seen                        # a worker's


@pytest.mark.parametrize("name, yes", [
    ("README.md", True), ("docs/a.MARKDOWN", True), (".md", True), ("a.md.txt", False), ("a.mdx", False), ("md", False),
    ("a.rst", False), ("notes.md\n", False), ("README", False)])
def test_which_files_have_this_view(name, yes):
    """By the name's end, any case. Would catch: a program read as a page (`.mdx`), a name that only holds `.md`."""
    assert (two_views(name) == "markdown") is yes                            # the rule
    facts = pane_for(TreeRig().hub, name)                                    # what the pane is told
    assert facts.get("two_views") == ("markdown" if yes else None) and ("two_views" in facts) is yes  # else left out

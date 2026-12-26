"""The Diff tab with the Files tree, both halves for real: `Tree` and
`Links` over `Changes`, wired by `launcher.build` over the fakes with the scene `files`, through the table.

`Changes.confine` as the tree calls it (an absolute path, `""` for the root), the file pane's two modes from a tree click
(`open-file`) and from a link (`open-link`), the text mode read through `Tree.file_text` and the diff mode through
`Changes.file_diff`, and the watcher's batches reaching `Tree.on_events` under `Changes.root`.
"""
import asyncio                                                               # the use cases are async

from ade import launcher                                                     # the real composition
from ade.model.tree import ADDED, FsEvent                                    # the watcher's vocabulary
from ade.model.view import select                                            # the shared selection
from ade.usecases.commands.table import PAGE_CALLER                          # the page's caller record
from tests.fakes.app import FIXTURE_HOME, fake_adapters                      # the fake app's adapters
from tests.fakes.scenes import files                                         # the checkout, its git, the transcripts

ROW = "00000002"                                                             # a row of the default fixture


async def wired(tmp_path):
    """The backend over the fakes and the scene, row 00000002 selected and followed; the adapters."""
    adapters = fake_adapters(tmp_path, home=FIXTURE_HOME)                    # the fake app's defaults
    files.prepare(adapters, tmp_path)                                        # the scene
    backend = launcher.build(adapters)                                       # the real wiring
    await backend.sessions.poll_once()                                       # the rows
    backend.hub.apply(lambda view: select(view, ROW))                        # selected
    await backend.sessions.poll_once()                                       # the follow rule: diff, tree
    return backend, adapters                                                 # for the case


async def call(backend, name: str, **args) -> dict:
    """One command as the page sends it."""
    return await backend.table.call(name, args, PAGE_CALLER)                 # through the table's checks


def test_confine_and_root_as_the_tree_and_the_links_call_them(tmp_path):
    """C's `confine` takes an absolute path inside and answers `""` for the root; the watcher is rooted at
    `root(row)`, so its event paths compare with the tree's root. Would catch: D's absolute paths refused by C,
    or a watcher rooted elsewhere than the tree."""
    async def body():
        backend, adapters = await wired(tmp_path)
        row = next(r for r in backend.sessions.rows() if r.key == ROW)       # as listed
        root = await backend.changes.root(row)                               # C's
        inside = await backend.changes.confine(row, f"{files.CHECKOUT}/billing/config/loader.py")  # absolute
        top = await backend.changes.confine(row, files.CHECKOUT)             # the root itself
        for _ in range(10):                                                  # the watcher starts in a kept task
            await asyncio.sleep(0)                                           # no time passes
        return root, inside, top, adapters.watch.watched[-1][0]
    root, inside, top, watched = asyncio.run(body())
    assert root == files.CHECKOUT and inside == "billing/config/loader.py" and top == ""
    assert watched[0] == files.CHECKOUT                                      # the first root watched is the tree's


def test_a_tree_click_opens_a_changed_file_in_diff_and_another_in_text(tmp_path):
    """`open-file` of a file the Diff tab lists opens its diff, whose lines `file-diff` reads through C's code; of an
    unchanged file its text, which `file` reads through D's `Tree.file_text`. Would catch: the pane's two modes
    swapped, or either read failing over the real pair."""
    async def body():
        backend, _ = await wired(tmp_path)
        await call(backend, "open-file", path="billing/config/loader.py")    # changed
        changed = backend.hub.state()["panels"]["file"]                      # its panel
        lines = await call(backend, "file-diff", session=ROW, path="billing/config/loader.py")
        await call(backend, "open-file", path="Makefile")                    # unchanged
        plain = backend.hub.state()["panels"]["file"]                        # its panel
        text = await call(backend, "file", session=ROW, path="Makefile")
        return changed, lines, plain, text
    changed, lines, plain, text = asyncio.run(body())
    assert changed == {"path": "billing/config/loader.py", "mode": "diff", "note": None, "file_kind": "code"}
    assert [(x["kind"], x["text"]) for x in lines["result"]["lines"]] == [
        ("-", "made-up old line 1 of billing/config/loader.py"), ("-", "made-up old line 2 of billing/config/loader.py"),
        ("-", "made-up old line 3 of billing/config/loader.py"), ("+", "made-up line 1 of billing/config/loader.py"),
        ("+", "made-up line 2 of billing/config/loader.py")]                 # the scene's hunk, 2 in, 3 out
    assert plain == {"path": "Makefile", "mode": "text", "note": None, "file_kind": "code"}
    assert text == {"ok": True, "result": {"path": "Makefile", "lines": [[["", "made-up content of Makefile"]]],
                                           "cut": False, "note": None}}      # the fake highlighter's plain line


def test_a_link_opens_the_same_modes_and_refuses_what_is_not_there(tmp_path):
    """`open-link` of a changed path with its position opens its diff; of an unchanged one its text; of a path that
    is not on disk it is refused (C's `confine` accepts it for a deleted file's diff). Would catch: a link opening
    the wrong mode, or an empty pane for a path that is not there."""
    async def body():
        backend, _ = await wired(tmp_path)
        changed = await call(backend, "open-link", text="billing/config/loader.py:12")
        mode = backend.hub.state()["panels"]["file"]["mode"]                 # as pushed
        plain = await call(backend, "open-link", text="./README.md")
        missing = await call(backend, "open-link", text="billing/nope.py")
        return changed, mode, plain, backend.hub.state()["panels"]["file"], missing
    changed, mode, plain, panel, missing = asyncio.run(body())
    assert changed["result"] == {"opened": "file", "target": "billing/config/loader.py", "problem": None} and mode == "diff"
    assert plain["result"]["target"] == "README.md" and panel == {"path": "README.md", "mode": "text", "note": None, "file_kind": "text",
                                                                    "two_views": "markdown"}  # and formatted
    assert missing == {"ok": False, "error": "not opened: billing/nope.py: No such file or directory"}


def test_the_watchers_batches_reach_the_tree(tmp_path):
    """A file created in the checkout: C's watcher hands the batch to D's `Tree.on_events`, which lists the root
    again. Would catch: the feed not wired, or the tree deaf to the watcher over C's real paths."""
    async def body():
        backend, adapters = await wired(tmp_path)
        for _ in range(10):                                                  # the watcher started: the batch
            await asyncio.sleep(0)                                           # reaches an open stream
        before = [n["name"] for n in backend.hub.state()["panels"]["files"]["listings"][""]["nodes"]]
        adapters.fs.add_file("CHANGELOG.md", "made-up\n")                    # on disk
        adapters.watch.push(FsEvent(ADDED, f"{files.CHECKOUT}/CHANGELOG.md"))  # the watcher sees it
        for _ in range(20):                                                  # the consumer's turns
            await asyncio.sleep(0)                                           # no time passes
        after = [n["name"] for n in backend.hub.state()["panels"]["files"]["listings"][""]["nodes"]]
        return before, after
    before, after = asyncio.run(body())
    assert "CHANGELOG.md" not in before and "CHANGELOG.md" in after          # listed again from the batch

"""The command `about` (family «see»): the app's name, version, creator, repository and licence, read from its own
product files at each call; open to every caller, it moves no view; an outside caller's read shows the window's
outside notice, as every outside command that ran does. A file that cannot be read is the table's refusal, with its
text. Expected values written out (the version as this check reads `pyproject.toml` itself).
"""
import asyncio                                                               # the use cases are async
import tomllib                                                               # the check's own read of the version
from pathlib import Path                                                     # the repository's files
from types import SimpleNamespace                                            # a handler's one collaborator

from ade.adapters.product_files import ProductFileError, ProductFiles        # the files, and their refusal
from ade.usecases.commands import see                                        # the family under test
from ade.usecases.commands.table import PAGE_CALLER, Caller, Table, Via      # the two ways in
from tests.usecases.rig import Rig, entry                                    # the real wiring over the fakes

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
VERSION = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
ANSWER = {"name": "HAIDES", "version": VERSION, "creator": "Asynchronousx",  # product.json's maintainer, its name
          "repository": "https://github.com/Asynchronousx/HAIDES",          # as product.json writes it
          "repository_url": "https://github.com/Asynchronousx/HAIDES",      # and linked
          "licence": "AGPL-3.0-only", "notice": "HAIDES is an independent open-source "
          "project. It is not affiliated with, endorsed by or sponsored by the makers of the coding CLIs it runs. Claude "
          "and Claude Code are trademarks of Anthropic, PBC; the names of the other CLIs belong to their makers.",
          "placeholders": []}                                                # none left: the maintainer is named
CALLER = Caller(Via.CONTROL, None, "a script")                               # an outside caller with no session


def test_about_through_the_table(tmp_path):
    """`about` from the page answers the product as its files say."""
    # Catches: a command missing from the table, or an answer made up instead of read from the files.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        assert await rig.table.call("about", {}, PAGE_CALLER) == {"ok": True, "result": ANSWER}
    asyncio.run(body())


def test_an_outside_caller_reads_the_same_and_moves_no_view(tmp_path):
    """From the control endpoint: the same answer; the view as it was; the one push is the outside notice."""
    # Catches: `about` refused to outside callers (a person's command), a read that selects or opens something, or a
    # read that skips the window's outside notice every other outside command shows.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # one session
        await rig.sessions.poll_once()                                       # listed
        view = rig.hub.state()["view"]                                       # before
        pushed = []                                                          # every tree pushed from now on
        rig.hub.subscribe(pushed.append)                                     # one more page
        pushed.clear()                                                       # the tree it gets at once
        assert await rig.table.call("about", {}, CALLER) == {"ok": True, "result": ANSWER}
        assert rig.hub.state()["view"] == view                               # nothing moved
        assert len(pushed) == 1 and pushed[0]["driving"]["outside"]["command"] == "about"  # the notice alone
        assert pushed[0]["view"] == view
    asyncio.run(body())


def test_a_file_that_cannot_be_read_is_the_tables_refusal(tmp_path):
    """The handler over a folder with neither file: `ProductFileError` naming the file; through the table, the
    refusal with its text."""
    # Catches: a missing file answered as an empty About, or raised as a bug instead of a refusal said in the panel.
    async def body():
        rig = Rig(tmp_path, [entry("0000000a")])                             # a hub, settings, a clock, a log
        empty = tmp_path / "no-product"                                      # no product files at all
        empty.mkdir()
        deps = SimpleNamespace(product=ProductFiles(empty))                  # the one collaborator `about` reads
        try:
            await see.HANDLERS["about"](deps, {})                            # the handler itself
            raised = None
        except ProductFileError as error:                                    # refused
            raised = str(error)
        assert raised is not None and raised.startswith("product.json: ")    # the file named
        table = Table(rig.hub, rig.settings, rig.clock, rig.log)             # a table of the family alone
        see.register(table, deps)                                            # over the empty folder
        assert await table.call("about", {}, PAGE_CALLER) == {"ok": False, "error": raised}
    asyncio.run(body())

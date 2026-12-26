"""A list of accounts that cannot be read at a start is put aside, and the accounts of it are not in the list: the window
says so, where the app's other files are said, with the name under which the old one is kept."""
import asyncio                                                               # the start is async
import json                                                                  # all that a page is sent

from ade import launcher                                                     # the end
from tests.usecases.accounts_rig import KEPT, rig_of, started                # an account of an earlier start; the start
from tests.usecases.two_rig import A                                         # a row


def test_a_list_of_accounts_that_cannot_be_read_is_said_in_the_window(tmp_path):
    """In the settings, which every page is given."""
    # Catches: an account gone from the list with all its sessions, and no word of it in the window.
    async def case():
        rig = rig_of(tmp_path, A, sources=(KEPT,))
        rig.adapters.added.unreadable = "made-up damage"                     # half a file
        await started(rig)
        said = json.dumps(rig.hub.state()["settings"], ensure_ascii=False)
        await launcher.stop(rig.backend)
        return said
    assert "sources.json.unreadable" in asyncio.run(case())

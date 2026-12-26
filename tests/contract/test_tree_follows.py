"""The tree of Files follows the disk, whatever the system: a name that changes on this machine's disk changes in the
tree, by the watcher's word alone. Everything below the page is the real one (`followed.Followed`): the helper process,
the system's own events, git, the reader."""
import asyncio                                                               # the watcher runs on a loop

import pytest                                                                # one case per way of moving

from tests.contract.followed import MOVES, Followed, checkout                # the rig; the ways
from tests.contract.test_watch_helper import none_left                       # no helper left behind


@pytest.mark.parametrize("move", MOVES)
def test_a_name_that_changes_on_the_disk_changes_in_the_tree(tmp_path, move):
    # Catches: a renamed file that stays under its old name, or whose new name never comes; a folder that is gone and
    # still listed; an editor's own file left in the tree; a name that differs only by the case of its letters or by how
    # its accent is written, taken for the old one.
    folder = checkout(tmp_path.resolve() / "checkout")                       # made up, committed

    async def body():
        async with Followed(folder, "src", "src/deep", "docs") as session:   # three folders open
            assert session.shown() == session.held()                         # as on the disk, before
            MOVES[move](folder)                                              # done as the person or a program does it
            took = await session.settled()                                   # by the watcher alone
            assert took is not None, f"{move}: the tree shows {session.shown()}, the disk holds {session.held()}; " \
                                     f"told: {session.batches}"              # what the system said of it
        assert await none_left() == []                                       # the helper ended

    asyncio.run(body())

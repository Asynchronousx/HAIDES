"""The usual account of a described CLI, in an app that a test puts together without the list of accounts: joined as
`usecases/accounts` joins one that a person added."""
from __future__ import annotations

from ade.model.source_list import AddedSource                                # an account, as it is kept
from ade.usecases.held import Held                                           # the described CLIs
from ade.usecases.sources import Sources                                     # where they join


async def join_usual(held: Held, sources: Sources, *names: str) -> None:
    """One account of each CLI in `names`, under the CLI's own name; the files are read once, first."""
    await held.look()
    for name in names:
        maker = held.maker(name)
        source = maker.source(AddedSource(name, name, maker.label, None), sources.default)
        await held.join(source)                                              # what was kept of its sessions
        sources.add(source)

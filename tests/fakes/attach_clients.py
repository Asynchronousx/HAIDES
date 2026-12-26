"""Who else attaches, made up: no process list is read. A test (or a scene) says which pids attach to which session;
every ask is recorded with what it was given."""
from __future__ import annotations

from ade.adapters.attach_clients import AttachClients                        # the adapter it stands for


class FakeAttachClients:
    """`clients[session_id]` lists the other clients' pids of that session (None: not known); `asked` records each ask
    as (session_id, name, own_pid)."""
    ADAPTER = AttachClients                                                  # checked against it

    def __init__(self):
        """Nobody attaches anywhere else."""
        self.clients: dict[str, list[int] | None] = {}                       # session id → other clients' pids, or None
        self.asked: list[tuple[str, str | None, int | None]] = []            # every ask, in order

    async def others(self, session_id: str, name: str | None, own_pid: int | None) -> list[int] | None:
        """The scripted pids of `session_id`, other than `own_pid`; None when they are not known."""
        self.asked.append((session_id, name, own_pid))                       # recorded
        pids = self.clients.get(session_id, [])                              # as scripted
        return None if pids is None else [pid for pid in pids if pid != own_pid]  # the own one is never another

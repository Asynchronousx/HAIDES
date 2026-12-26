"""who can wake a session that its person stopped, hid, or stopped before HAIDES began. The real server and
the real command table over the fakes; every pty and every line run is kept, so a wake shows as one of them."""
import asyncio
import json

import pytest

from ade.adapters.env import CALLER_VARIABLE
from tests.api.control_served import served_with_control
from tests.api.test_apart_pages import asked
from tests.api.test_shell_socket import recording

LEAD, OTHER, THIRD = "00000001", "00000002", "00000003"
ID = {key: f"00000000-0000-4000-8000-0000{key}" for key in (LEAD, OTHER, THIRD)}


class Rig:
    """One served backend, a page that shows its pane, and what was run."""

    def __init__(self, backend, client, adapters, ptys):
        self.b, self.client, self.a, self.ptys = backend, client, adapters, ptys
        self.base = f"/{backend.access.secret}"

    async def person(self, command, **args):
        return await asked(self.client, self.base, command, **args)

    async def session(self, who, command, **args):
        """A call through the control endpoint by the session `who`; None: a terminal of the person's own."""
        caller = None if who is None else {CALLER_VARIABLE: ID.get(who, who)}
        said = await self.client.post("/control", headers={"Authorization": f"Bearer {self.b.access.token}"},
                                      json={"command": command, "args": args, "caller": caller})
        return await said.json()

    def opened(self):
        """Every line that a pty was opened on."""
        return [list(p.opened.argv if hasattr(p.opened, "argv") else p.opened) for p in self.ptys if getattr(p, "opened", None)]

    def ran(self, *names):
        return [name for name, _ in self.a.cli.calls if name in names]

    def entry(self, key, **more):
        """Its entry in the list is another; None takes a field out."""
        for one in self.a.cli.entries:
            if one["id"] == key:
                for name, value in more.items():
                    one.pop(name, None) if value is None else one.update({name: value})


def case(tmp_path, body):
    """`body(rig)` over a served backend with one page whose pane is 80 by 24 and shown."""
    async def run():
        adapters, ptys = recording(tmp_path)
        async with served_with_control(tmp_path, adapters) as (backend, client):
            await backend.sessions.poll_once()
            rig = Rig(backend, client, adapters, ptys)
            page = await client.ws_connect(f"{rig.base}/term")
            await page.send_str(json.dumps({"type": "resize", "cols": 80, "rows": 24}))
            await page.send_str(json.dumps({"type": "visible", "value": True}))
            await asyncio.sleep(0.05)
            try:
                return await body(rig)
            finally:
                await page.close()
    return asyncio.run(run())


async def stopped_by_its_person(rig, key):
    """The person stops `key` in the window; the list then says so, with no process."""
    said = await rig.person("stop", session=key)
    assert said["ok"], said
    rig.entry(key, state="stopped", pid=None, status=None)
    await rig.b.sessions.poll_once()


async def leads(rig):
    assert (await rig.person("setting", name="control", value="on"))["ok"]
    assert (await rig.person("lead-on", session=LEAD))["ok"]


@pytest.mark.parametrize("who", ["an ordinary session", "the leading one"])
@pytest.mark.parametrize("how", ["open", "now"])
def test_select_wakes_what_the_person_stopped(tmp_path, who, how):
    async def body(rig):
        await leads(rig)
        await stopped_by_its_person(rig, OTHER)
        before = len(rig.opened())
        said = await rig.session(THIRD if who != "the leading one" else LEAD, "select", session=OTHER, **{how: True})
        await asyncio.sleep(0.1)
        return said, rig.opened()[before:], rig.b.lead.stopped
    said, opened, stopped = case(tmp_path, body)
    print(f"\n{who} · select {OTHER} --{how} true → ok={said.get('ok')} {said.get('error', '')} · ptys opened: {opened}")
    assert not [line for line in opened if "attach" in line], opened         # the promise: nobody wakes it


@pytest.mark.parametrize("who", ["an ordinary session", "the leading one"])
def test_restore_wakes_what_the_person_hid(tmp_path, who):
    async def body(rig):
        await leads(rig)
        assert (await rig.person("hide", session=OTHER))["ok"]               # HAIDES stops it, and takes it out
        rig.entry(OTHER, state="stopped", pid=None, status=None)
        await rig.b.sessions.poll_once()
        before = len(rig.opened())
        said = await rig.session(THIRD if who != "the leading one" else LEAD, "restore", session_id=ID[OTHER])
        await asyncio.sleep(0.1)
        return said, rig.opened()[before:]
    said, opened = case(tmp_path, body)
    print(f"\n{who} · restore → ok={said.get('ok')} {said.get('error', '')} · ptys opened: {opened}")
    assert not [line for line in opened if "attach" in line], opened


@pytest.mark.parametrize("stopped", ["in HAIDES, now", "before HAIDES began, or with `claude stop`"])
def test_restart_by_the_leading_one(tmp_path, stopped):
    async def body(rig):
        await leads(rig)
        if stopped.startswith("in"):
            await stopped_by_its_person(rig, OTHER)
        else:                                                                # the list says «stopped», HAIDES did not do it
            rig.entry(OTHER, state="stopped", pid=None, status=None)
            await rig.b.sessions.poll_once()
        row = next(r for r in rig.b.sessions.rows() if r.key == OTHER)
        said = await rig.session(LEAD, "restart", session=OTHER)
        return said, rig.ran("respawn"), row.state
    said, ran, state = case(tmp_path, body)
    print(f"\nstopped {stopped} (list says {state!r}) · restart by the lead → ok={said.get('ok')} {said.get('error', '')} · ran {ran}")
    assert ran == [], said

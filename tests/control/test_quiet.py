"""«During the quiet period (5 s after your last key) nothing from outside changes what the window shows»
(docs/guide.md): each command of a session, and of the leading one, a moment after a key of the person's."""
import asyncio
import json

from tests.control.test_wakes import ID, LEAD, OTHER, THIRD, case, leads
from tests.api.test_both_ways import ARGS

SHOWS = ["centre", "close-file", "collapse", "diff-unfold", "filter", "filter-clis", "filter-folder", "filter-source", "filter-leading",
         "filter-working", "fold", "next-waiting", "open-file", "open-link", "open-window", "redraw", "reveal-file", "reveal-link", "select",
         "show-subagent", "tab", "toggle-branch", "unfold", "wing", "worktree"]
TENDS = ["group", "move", "pin", "rename", "restart", "stop", "hide"]
MORE = {"open-link": {"text": "https://example.invalid/x"}, "reveal-link": {"text": "/home/user/project-1/a.py"}, "filter": {"text": "x"},
        "hide": {"session": OTHER}, "stop": {"session": OTHER}, "restart": {"session": OTHER}, "pin": {"session": OTHER, "pinned": True},
        "rename": {"session": OTHER, "label": "other"}, "move": {"session": THIRD, "before": OTHER}, "group": {"session": THIRD, "with": OTHER}}


def shown(state):
    return {k: v for k, v in state.items() if k not in ("driving", "version", "seq", "lead")}


def test_a_moment_after_a_key(tmp_path):
    out = {}
    for n, name in enumerate(SHOWS + TENDS):
        async def body(rig):
            await leads(rig)
            assert (await rig.person("select", session=OTHER, open=True))["ok"]  # the person's own pane
            page = await rig.client.ws_connect(f"{rig.base}/term")
            await page.send_str(json.dumps({"type": "input", "value": True}))    # a key, just now
            await asyncio.sleep(0.03)
            before, links = json.dumps(shown(rig.b.hub.state()), default=str), len(rig.a.browser.opened)
            said = await rig.session(LEAD if name in TENDS else THIRD, name, **{**ARGS.get(name, {}), **MORE.get(name, {})})
            await asyncio.sleep(0.03)
            after = json.dumps(shown(rig.b.hub.state()), default=str)
            pane = rig.b.hub.state()["terminal"]
            await page.close()
            return said, before != after, len(rig.a.browser.opened) - links, (pane.get("kind"), pane.get("alive"), pane.get("session"))
        (tmp_path / str(n)).mkdir()
        out[name] = case(tmp_path / str(n), body)
    print()
    for name, (said, changed, links, pane) in out.items():
        if said.get("ok") or changed or links:
            print(f"{'lead' if name in TENDS else 'any session'} · {name}: ok={said.get('ok')} · the window's state changed: {changed} · browser opened: {links} · pane now {pane}")
    assert {name for name, (said, *_rest) in out.items() if said.get("ok")} == {"redraw"}
    assert not [name for name, (_said, changed, links, _pane) in out.items() if changed or links]
    print("refused:", {name: said.get("error", "")[:70] for name, (said, *_rest) in out.items() if not said.get("ok")})

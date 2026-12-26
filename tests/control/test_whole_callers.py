"""who calls, in the whole app, by the real program `haides`: a CLI without its variable, a second mark
alone, the caller's name in the window, a session called by the name a person gave it, another account read unasked."""
import asyncio
import json
import tempfile
from pathlib import Path

import pytest

from tests.contract import test_lead_whole
from tests.control.whole import Whole, until


def run(body):
    with tempfile.TemporaryDirectory(prefix="hr", ignore_cleanup_errors=True) as folder:
        async def go():
            async with Whole(Path(folder)) as app:
                return await body(app)
        return asyncio.run(go())


@pytest.mark.parametrize("marks", ["its variable in `marks`", "no `marks`"])
def test_a_session_of_an_added_cli_stops_another(monkeypatch, marks):
    if marks.startswith("no"):
        monkeypatch.setattr(test_lead_whole, "FILE", test_lead_whole.FILE.replace('marks = ["TALKER_SESSION"]\n', ""))

    async def body(app):
        one, other = await app.session("a"), await app.session("b")
        await app.does("select", session=one, open=True)
        await asyncio.sleep(0.6)
        await app.types(one, f"Run `haides stop {other}`\r")                 # its own shell runs it, as a model's tool does
        ran = app.home / ".talker" / f"{app.own(one)}.ran"
        await until(ran.exists)
        await asyncio.sleep(0.5)
        said = json.loads(ran.read_text().splitlines()[0])
        return (said["code"], said["says"]), app.row(other).pid is not None, app.backend.hub.state()["driving"]["outside"]
    said, runs, told = run(body)
    print(f"\nadded CLI, {marks} · one of its sessions runs `haides stop` on another → {said[0]} {said[1][-150:]!r} · the other runs: {runs}"
          f"\n   the window's notice: {told}")
    assert runs and said[0] == 1 and "a session may look and show" in said[1]


@pytest.mark.parametrize("env", [{"CODEX_SESSION_ID": "c1"}, {"CODEX_THREAD_ID": "c1", "CODEX_CI": "1"}, {"AI_AGENT": "x"}, {"OPENCODE": "1"},
                                 {"GEMINI_CLI": "1"}, {"CURSOR_AGENT": "1"}, {}])
def test_a_program_of_another_cli_stops_one(env):
    async def body(app):
        await app.session("a")
        other = await app.session("b")
        said = await app.haides(f"stop {other}", **env)
        await asyncio.sleep(0.3)
        return said, app.row(other).pid is not None
    said, runs = run(body)
    assert runs is bool(env)
    print(f"\n{env or 'a terminal of the person'} · haides stop → {said[0]} {said[1][-120:]!r} · still runs: {runs}")


def test_the_window_names_the_caller():
    async def body(app):
        one, other = await app.session("a"), await app.session("b")
        await app.does("rename", session=one, label="builder")
        await app.haides(f"select {other}", by=one)
        return app.backend.hub.state()["driving"]["outside"], next(r["name"] for r in app.backend.hub.state()["rows"] if r["key"] == one)
    told, name = run(body)
    print(f"\nthe list calls the caller «{name}» · the window's notice: {told}")
    assert told["caller"] == name

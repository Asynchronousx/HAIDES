"""The fakes behave as their adapters are meant to: the other tests stand on them."""
import asyncio                                                               # the fakes' coroutines
import importlib                                                             # adapters and fakes by name
import inspect                                                               # a fake's classes

import pytest                                                                # an expected refusal

from ade.adapters.log import LogFieldError                                   # the refusal
from ade.model.command_line import CommandLine                               # a line to redact
from tests.fakes.browser import FakeBrowser                                  # under test
from tests.fakes.claude_cli import FakeClaudeCli                             # under test
from tests.fakes.clock import FakeClock                                      # under test
from tests.fakes.env import FakeEnv                                          # under test
from tests.fakes.log import FakeLog                                          # under test
from tests.fakes.app import fake_adapters                                    # the fake composition
from tests.fakes.settings_store import FakeSettingsStore                     # under test


def test_clock_runs_due_calls_in_order_at_their_own_instants():
    """`advance` fires a one-off once, a repeating call each interval, each seeing the instant it was due at."""
    clock, seen = FakeClock(wall=100.0, monotonic=10.0), []                  # a made-up start

    async def tick():
        """A coroutine callback, awaited by the clock."""
        seen.append(("tick", clock.monotonic()))                             # the instant it ran at

    clock.every(2.0, tick)                                                   # due at 12, 14, 16
    clock.call_later(3.0, lambda: seen.append(("once", clock.monotonic())))  # due at 13
    cancelled = clock.call_later(1.0, lambda: seen.append(("never", 0.0)))   # withdrawn before it is due
    cancelled.cancel()                                                       # never runs
    asyncio.run(clock.advance(5.0))                                          # to 15
    assert seen == [("tick", 12.0), ("once", 13.0), ("tick", 14.0)]          # in order, each at its instant
    assert (clock.monotonic(), clock.now()) == (15.0, 105.0)                 # both clocks moved by five seconds


def test_cli_replays_the_three_entries_of_the_fixture():
    """The list is the fixture's `data`, as copies, and the call is recorded with its folder."""
    cli = FakeClaudeCli()                                                    # the fixture of run P
    entries = asyncio.run(cli.list_raw("/home/user"))                        # one read of the list
    assert [e["id"] for e in entries] == ["00000001", "00000002", "00000003"]  # the three sessions
    assert [(e["state"], e["status"]) for e in entries] == [("done", "idle"), ("done", "idle"), ("working", "busy")]
    entries[0]["state"] = "changed"                                          # a caller's change…
    assert asyncio.run(cli.list_raw("/home/user"))[0]["state"] == "done"     # …does not reach the fixture
    assert cli.calls == [("list_raw", "/home/user"), ("list_raw", "/home/user")]  # each with its working directory


def test_store_returns_what_was_saved_and_nothing_else():
    """A first start is empty; saved values come back as copies."""
    store = FakeSettingsStore()                                              # nothing stored
    assert (store.load_settings(), store.load_layout(), store.load_keys(), store.list_themes()) == ({}, {}, None, [])
    store.save_layout({"wings": ["bar"]})                                    # as a window would leave it
    store.write_theme("mine", {"name": "mine"})                              # one palette
    assert store.load_layout() == {"wings": ["bar"]} and store.list_themes() == ["mine"]
    assert store.read_theme("mine") == {"name": "mine"}                      # as stored


def test_log_keeps_events_and_refuses_an_unlisted_field():
    """The log's closed list binds the fake as it binds the real log."""
    log = FakeLog()                                                          # empty
    log.event("command", command="select", caller="a script", outcome="ok")  # three listed fields
    assert log.events == [("command", {"command": "select", "caller": "a script", "outcome": "ok"})]
    with pytest.raises(LogFieldError):                                       # `prompt` is not a field
        log.event("launch", prompt="made-up text")


def test_browser_opens_nothing_and_env_stays_in_its_folder(tmp_path):
    """The fake browser only remembers; the fake environment's folders all lie under the test's own folder."""
    told = []                                                                # what the listener heard
    browser = FakeBrowser(on_open=told.append)                               # with a listener
    browser.open_window("http://127.0.0.1:1/code")                           # a made-up address
    assert browser.opened == told == ["http://127.0.0.1:1/code"]             # remembered, and told
    dirs = FakeEnv(tmp_path).app_dirs()                                      # the app's folders
    assert all(tmp_path in p.parents for p in (dirs.config, dirs.data, dirs.runtime, dirs.home))
    assert FakeEnv(tmp_path, "sid-1").caller_session_id() == "sid-1" and FakeEnv(tmp_path).caller_session_id() is None


def test_a_logged_line_never_carries_its_prompt():
    """`CommandLine.redacted()` cuts everything after the bare `--`."""
    line = CommandLine(("claude", "--bg", "--settings", "{}", "--", "made-up prompt"), "/home/user/project-1")
    assert line.redacted() == ("claude", "--bg", "--settings", "{}", "--", "<prompt>")  # the prompt is gone
    assert CommandLine(("claude", "attach", "00000001"), "/x").redacted() == ("claude", "attach", "00000001")


# Every adapter has a fake, and the fake app runs on them alone.

STAGE_2_ADAPTERS = {"clock": "Clock", "env": "Env", "log": "Log", "browser": "Browser", "claude_cli": "ClaudeCli",
                    "pty_bridge": "Pty", "settings_store": "SettingsStore", "transcript_reader": "TranscriptReader",
                    "git_reader": "GitReader", "fs_reader": "FsReader", "fs_watch": "FsWatch",
                    "highlighter": "Highlighter", "font_lister": "FontLister",
                    "terminal_profiles": "TerminalProfiles"}                 # module → its one class, written out
CLAUDES = {"claude_cli": "claude.cli", "transcript_reader": "claude.transcript_reader"}  # behind the port: a fake's
                                                                             # name → its adapter's


@pytest.mark.parametrize("module,name", sorted(STAGE_2_ADAPTERS.items()))
def test_every_adapter_of_stage_2_has_a_fake(module, name):
    """`tests/fakes/<module>.py` holds a class whose `ADAPTER` is the adapter's class (the signature check of
    `tests/test_contracts.py` then covers it). Would catch: a use case with an adapter it cannot fake."""
    adapter = getattr(importlib.import_module(f"ade.adapters.{CLAUDES.get(module, module)}"), name)  # the real class
    fakes = [cls for _, cls in inspect.getmembers(importlib.import_module(f"tests.fakes.{module}"), inspect.isclass)
             if getattr(cls, "ADAPTER", None) is adapter]                    # the classes standing for it
    assert len(fakes) == 1, f"tests/fakes/{module}.py: {fakes}"              # exactly one


def test_the_fake_app_runs_on_fakes_alone(tmp_path):
    """Every adapter in the fake app is a fake (the pty's maker makes fake ptys); only the control
    file and the reader of the TCP tables (which only reads, so that the account check runs for real) are the
    real classes. Would catch: the fake app running git, a pty or a watcher on the real disk."""
    adapters = fake_adapters(tmp_path)                                       # built, nothing started
    built = {field: getattr(adapters, field) for field in adapters.__dataclass_fields__
             if field not in ("port", "window", "parent", "host", "held")}   # adapters; three values aside; no parent
    real = sorted(field for field, value in built.items()
                  if not type(value if field != "new_pty" else value()).__name__.startswith("Fake"))
    assert real == ["control", "peer"]                                       # the control file, the tables' reader
    assert adapters.port == 0                                                # a number, not an adapter: any free port,
                                                                             # never the real app's
    assert adapters.window is True                                           # a run option: a window, unless a scene
                                                                             # says none
    assert adapters.parent is None                                           # no shell's parent unless a scene sets one
    assert adapters.held is None                                             # no CLI is described unless a test does
    assert adapters.host == "linux"                                          # the first system's paths and keys, wherever
                                                                             # the tests run

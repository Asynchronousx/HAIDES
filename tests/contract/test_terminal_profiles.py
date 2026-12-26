"""Contract of `adapters.terminal_profiles`: `dconf` is a stand-in on a PATH of its own that prints the real format
(`tests/fixtures/terminal-profiles.dconf`: made-up colours, names and ids) or fails; only `dump` is ever run."""
import asyncio                                                               # the reader's coroutine

import pytest                                                                # parametrised cases

from ade.adapters import hosted                                              # which system has which
from ade.adapters.terminal_profiles import ProfilesError, TerminalProfiles  # under test
from ade.model.path_form import LINUX, MACOS, WINDOWS                        # the three
from tests.contract.standins import calls, standin                           # stand-in programs
from tests.fakes.terminal_profiles import FIXTURE, FakeTerminalProfiles      # the fixture; the fake

DUMP = FIXTURE.read_text(encoding="utf-8")                                   # the real format


@pytest.fixture
def path_dir(tmp_path, monkeypatch):
    """A folder that is the whole PATH; its record."""
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))                        # only stand-ins can run
    return tmp_path / "bin", tmp_path / "record.jsonl"                       # where they go; what they record


def test_the_dump_comes_back_as_printed_from_dump_only(path_dir):
    """The text as `dconf` printed it, from exactly `dconf dump /org/gnome/terminal/legacy/profiles:/`.
    Would catch: a `dconf write` or `reset`, or a dump reshaped before the model parses it."""
    folder, record = path_dir                                                # the stand-in's place
    standin(folder, "dconf", record=record, stdout=DUMP)                     # the fixture's dump
    assert asyncio.run(TerminalProfiles().dump_raw()) == DUMP                # as printed
    assert [c["argv"] for c in calls(record)] == [["dump", "/org/gnome/terminal/legacy/profiles:/"]]


@pytest.mark.parametrize("printed", ["", "\n  \n"], ids=["nothing", "blank"])
def test_no_dconf_or_no_profiles_is_none(path_dir, printed):
    """No `dconf`, or a dump that prints nothing: None (no profile to import).
    Would catch: an empty string handed to the parser as if it were a dump."""
    folder, record = path_dir                                                # the stand-in's place
    assert asyncio.run(TerminalProfiles().dump_raw()) is None                # missing
    standin(folder, "dconf", record=record, stdout=printed)                  # present, nothing stored
    assert asyncio.run(TerminalProfiles().dump_raw()) is None                # nothing to import


@pytest.mark.parametrize("rule,reason", [({"code": 1, "stderr": "made-up error"}, r"exit code 1\): made-up error"),
                                         ({"stdout_hex": "5b2f5dff0a"}, "not UTF-8")], ids=["fails", "unreadable"])
def test_a_failing_or_unreadable_dump_is_a_typed_error(path_dir, rule, reason):
    """A non-zero exit or an output that is not UTF-8 is `ProfilesError` with the raw output.
    Would catch: a broken `dconf` shown as «no profiles on this machine»."""
    folder, record = path_dir                                                # the stand-in's place
    standin(folder, "dconf", record=record, stdout="[/]\n", **rule)          # fails or garbles
    with pytest.raises(ProfilesError, match=reason) as raised:               # typed
        asyncio.run(TerminalProfiles().dump_raw())
    assert "[/]" in raised.value.raw                                         # the raw output travels


def test_the_fake_answers_like_the_real_one():
    """The fake gives the fixture's dump, None for nothing printed or no `dconf`, and raises when told.
    Would catch: an import test that cannot reach the «not importable» or failure paths."""
    fake = FakeTerminalProfiles()                                            # the fixture's dump
    assert asyncio.run(fake.dump_raw()) == DUMP                              # as printed
    fake.raw = "  \n"                                                        # nothing stored
    assert asyncio.run(fake.dump_raw()) is None                              # as the real one
    fake.error = ProfilesError("made-up failure", "raw")                     # a failing dconf
    with pytest.raises(ProfilesError):                                       # raised
        asyncio.run(fake.dump_raw())


def test_a_system_with_no_such_terminal_says_so_itself():
    """Where GNOME Terminal is, nothing is absent, whatever is stored; on the two others the one sentence.
    Would catch: a start there that says «no dconf» as if something had failed."""
    absent = {host: hosted.profiles(host).absent for host in (LINUX, MACOS, WINDOWS)}  # as each is built
    sentence = "not available on this system: the terminal's own font"       # the one form of a refusal
    assert absent == {LINUX: None, MACOS: sentence, WINDOWS: sentence}

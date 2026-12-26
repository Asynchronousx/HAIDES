"""Contract of `adapters.font_lister`: `fc-list` is a stand-in on a PATH of its own that prints a sample in the real
format (one line per font file, names separated by commas, fontconfig's escapes) or fails."""
import asyncio                                                               # the lister's coroutine

import pytest                                                                # parametrised sides

from ade.adapters import font_lister as font_module                          # its bound, patched once
from ade.adapters.font_lister import FontLister, FontListError               # under test
from tests.contract.standins import calls, gone, standin                     # stand-in programs
from tests.fakes.font_lister import FakeFontLister                           # the same order

SAMPLE = ("Source Code Pro,Source Code Pro Light\nHack Nerd Font Mono\nadwaita Mono\nHack Nerd Font Mono\n"
          "Made\\-Up\\, Mono,Made-Up Mono Bold\n")                            # the real format, made-up names


@pytest.fixture
def path_dir(tmp_path, monkeypatch):
    """A folder that is the whole PATH; its record."""
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))                        # only stand-ins can run
    return tmp_path / "bin", tmp_path / "record.jsonl"                       # where they go; what they record


def test_families_are_each_listed_once_sorted_and_unescaped(path_dir):
    """Every name of every line, each once, sorted as read (case aside), escapes undone; the call is exactly
    `fc-list :spacing=mono family`. Would catch: a style name dropped, a duplicate listed, `\\-` shown."""
    folder, record = path_dir                                                # the stand-in's place
    standin(folder, "fc-list", record=record, stdout=SAMPLE)                 # the sample
    assert asyncio.run(FontLister().monospace_families()) == [
        "adwaita Mono", "Hack Nerd Font Mono", "Made-Up Mono Bold", "Made-Up, Mono", "Source Code Pro",
        "Source Code Pro Light"]
    assert [c["argv"] for c in calls(record)] == [[":spacing=mono", "family"]]  # monospace families only


def test_the_systems_own_monospace_is_listed_once_though_it_has_no_spacing(path_dir):
    """A variable font has no `spacing`: `fc-list` leaves it out and `fc-match` names it. Would catch: the font the system
    names as its monospace missing in Settings, or there twice; a list lost because `fc-match` fails."""
    folder, record = path_dir                                                # the stand-in's place
    standin(folder, "fc-list", record=record, stdout=SAMPLE)                 # without it
    standin(folder, "fc-match", record=record, stdout="Made Variable Mono,Made Variable Mono Light")  # by its first name
    found = asyncio.run(FontLister().monospace_families())
    assert found[2:4] == ["Made Variable Mono", "Made-Up Mono Bold"] and "Made Variable Mono Light" not in found
    assert asyncio.run(FontLister().system_monospace()) == "Made Variable Mono"
    assert ["-f", "%{family}", "monospace"] in [c["argv"] for c in calls(record)]
    standin(folder, "fc-match", record=record, stdout="Hack Nerd Font Mono")  # one that is listed anyway
    assert asyncio.run(FontLister().monospace_families()).count("Hack Nerd Font Mono") == 1
    standin(folder, "fc-match", record=record, stdout="", code=1)            # it fails: the list as it is
    assert len(asyncio.run(FontLister().monospace_families())) == 6
    assert asyncio.run(FontLister().system_monospace()) is None


def test_no_fc_list_is_none_and_an_empty_list_is_empty(path_dir):
    """No `fc-list`: None (the free-text field); an `fc-list` that lists nothing: `[]`.
    Would catch: the two answers swapped, so the panel offers no field on a machine with no fonts listed."""
    folder, record = path_dir                                                # the stand-in's place
    assert asyncio.run(FontLister().monospace_families()) is None            # missing
    standin(folder, "fc-list", record=record, stdout="")                     # present, lists nothing
    assert asyncio.run(FontLister().monospace_families()) == []              # the outside said «none»


@pytest.mark.parametrize("rule,reason", [({"code": 1, "stderr": "made-up failure"}, r"exit code 1\): made-up failure"),
                                         ({"stdout_hex": "48616b65ff0a"}, "not UTF-8")], ids=["fails", "unreadable"])
def test_a_failing_or_unreadable_fc_list_is_a_typed_error(path_dir, rule, reason):
    """A non-zero exit or an output that is not UTF-8 is `FontListError` with the raw output.
    Would catch: a failure shown as «no fonts installed»."""
    folder, record = path_dir                                                # the stand-in's place
    standin(folder, "fc-list", record=record, stdout="partial\n", **rule)    # fails or garbles
    with pytest.raises(FontListError, match=reason) as raised:               # typed
        asyncio.run(FontLister().monospace_families())
    assert "partial" in raised.value.raw                                     # the raw output travels


def test_a_hanging_fc_list_is_killed_and_reported(path_dir, monkeypatch):
    """Past its deadline `fc-list` is killed and reaped, and the error says so.
    Would catch: the settings panel waiting for ever on a font cache rebuild."""
    folder, record = path_dir                                                # the stand-in's place
    standin(folder, "fc-list", record=record, sleep=60)                      # never answers in time
    monkeypatch.setattr(font_module, "_TIMEOUT_S", 0.5)                      # a short deadline
    with pytest.raises(FontListError, match="exit code None"):               # timed out
        asyncio.run(FontLister().monospace_families())
    assert gone(calls(record)[0]["pid"])                                     # reaped


def test_the_fake_sorts_by_the_same_rule_and_plays_the_two_other_answers():
    """The fake orders and dedupes as the real one, answers None for a machine without `fc-list`, raises when
    told. Would catch: a test seeing an order the real panel never shows."""
    fake = FakeFontLister(["b Mono", "A Mono", "b Mono"])                    # made up
    assert asyncio.run(fake.monospace_families()) == ["A Mono", "b Mono"]    # the real order
    fake.families = None                                                     # no fc-list
    assert asyncio.run(fake.monospace_families()) is None                    # the free-text field
    fake.error = FontListError("made-up failure", "raw")                     # a failing fc-list
    with pytest.raises(FontListError):                                       # raised
        asyncio.run(fake.monospace_families())

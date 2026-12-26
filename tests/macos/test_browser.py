"""The second host's browser (`adapters/macos/browser`) on any host: the system's `open` is a stand-in written in a folder
of the test's own and named in its full path's place, so no window can open; each call is recorded."""
import threading                                                             # the reapers
from pathlib import Path                                                     # the record

import pytest                                                                # fixtures, the typed errors

from ade.adapters import spawn                                               # the reapers' name
from ade.adapters.browser import BrowserError                                # the first host's error, kept
from ade.adapters.macos import browser                                       # under test
from tests.contract.standins import calls, standin, wait_until               # stand-in programs

URL = "http://127.0.0.1:1/made-up-code"                                      # a made-up one-time address
CHROME = ["-n", "-a", "Google Chrome", "--args", f"--app={URL}"]             # the first app-mode line
CHROMIUM = ["-n", "-a", "Chromium", "--args", f"--app={URL}"]                # the second


def no_reaper_left() -> bool:
    """True when every reaper thread has ended: each process started apart was waited for."""
    return not any(t.name == spawn.REAPER_NAME and t.is_alive() for t in threading.enumerate())


@pytest.fixture
def opener(tmp_path, monkeypatch):
    """`open`'s stand-in, named in the module's place; `make(rules=…, **default)` writes it, its record returned."""
    folder, record = tmp_path / "bin", tmp_path / "open.jsonl"               # the stand-in and its record
    folder.mkdir()                                                           # nothing else in it
    monkeypatch.setattr(browser, "OPEN", str(folder / "open"))               # restored after the test

    def make(**spec):
        """The stand-in as the test says."""
        standin(folder, "open", record=record, **spec)                       # written
        return record                                                        # its calls
    return make


def argvs(record: Path) -> "list[list[str]]":
    """The arguments of every call recorded, in order."""
    return [c["argv"] for c in calls(record)]                                # as received


def test_the_system_s_opener_is_the_one_asked():
    # Catches: a program called `open` taken from the PATH.
    assert browser.OPEN == "/usr/bin/open"                                   # by its full path


def test_chrome_opens_an_app_window_and_nothing_else_starts(opener):
    # Catches: a tab instead of an app window, the url split or quoted, Chromium or the default browser also asked.
    record = opener()                                                        # `open` finds every application
    browser.MacBrowser().open_window(URL)                                    # returns once `open` answered
    assert argvs(record) == [CHROME] and wait_until(no_reaper_left)          # one line, reaped


def test_chromium_stands_in_for_a_chrome_that_is_not_there(opener, tmp_path):
    # Catches: only one of the two names tried, or the default browser asked beside the window that Chromium opened.
    record = opener()                                                        # to be written over
    script = Path(browser.OPEN)                                              # an `open` that knows one name alone
    script.write_text(f"#!/bin/sh\n[ \"$3\" = Chromium ] && echo it >> '{record}'\n", encoding="utf-8")
    browser.MacBrowser().open_window(URL)                                    # both names, in order
    assert record.read_text(encoding="utf-8") == "it\n" and wait_until(no_reaper_left)  # Chromium, and nobody after it


def test_no_chrome_known_falls_to_the_default_browser(opener):
    # Catches: a silent nothing where the system knows no Chrome (`open -a` answers 1), or the order turned around.
    record = opener(rules={"-n": {"code": 1, "stderr": "Unable to find application"}})  # no such application
    browser.MacBrowser().open_window(URL)                                    # both names, then the default
    assert wait_until(lambda: argvs(record) == [CHROME, CHROMIUM, [URL]]) and wait_until(no_reaper_left)


def test_an_opener_that_does_not_answer_counts_as_started(opener, monkeypatch):
    # Catches: a start of the app that waits for a slow `open` for ever, or one more window of another browser each time.
    monkeypatch.setattr(browser, "WAIT_S", 0.3)                              # a short bound
    record = opener(sleep=1.5)                                               # it answers later
    browser.MacBrowser().open_window(URL)                                    # comes back at the bound
    assert argvs(record) == [CHROME] and wait_until(no_reaper_left)          # nobody else was asked


def test_an_outside_address_opens_in_the_person_s_own_browser(opener):
    # Catches: Chrome taken for every address, whichever browser the person chose for them.
    record = opener()                                                        # `open` answers 0
    browser.open_default("https://example.com/a?b=c&d")                      # an address of the packaged window's
    assert wait_until(lambda: argvs(record) == [["https://example.com/a?b=c&d"]])  # whole, one word


@pytest.mark.parametrize("asked", [browser.open_default, lambda url: browser.MacBrowser().open_window(url)])
def test_what_is_no_address_starts_nothing_and_a_missing_opener_is_said(opener, asked):
    # Catches: a file, a program, an option or an application's own scheme handed to `open`, which would open it (a
    # session prints them all), or a failure that nobody hears of.
    record = opener()                                                        # would record anything started
    for bad in ("file:///Applications/x.app", "/Applications/x.app", "-a", "x-apple.systempreferences:", "https://x/\n",
                f"{URL} --args"):                                            # refused by its text
        with pytest.raises(BrowserError, match="not an http or https address"):  # the first host's refusal
            asked(bad)                                                       # nothing starts
    assert calls(record) == []                                               # no process at all
    Path(browser.OPEN).unlink()                                              # `open` cannot be started
    with pytest.raises(BrowserError, match="no browser could be started: .*/open: No such file"):  # said
        asked(URL)                                                           # nobody to ask

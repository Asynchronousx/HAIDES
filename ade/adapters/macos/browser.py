"""The second host's browser: an app-mode window of the first Chrome the system knows, else the default browser.

The system's `open` starts an application by its name: `open -n -a <name> --args --app=<url>`, first «Google Chrome»,
then «Chromium». `-n` hands the arguments on even while that browser already runs (the running one then opens the
window itself). `open` answers at once whether it found the application: its answer is waited for at most `WAIT_S`,
a name it does not know (an answer other than 0) tries the next one, and an `open` still running at the bound counts
as started. With neither, `open <url>` opens the address in the person's default browser. Every start goes through
`adapters/spawn`, apart from the backend's signals and reaped whenever it ends. The program is named by its full path.
"""
from __future__ import annotations

import subprocess                                                            # the bounded wait for `open`'s answer

from ade.adapters.browser import Browser, _checked, _started                 # the first host's window; its refusal
from ade.adapters.spawn import start                                         # started apart, reaped, handed back

OPENER = "/usr/bin/open"                                                     # the system's opener, never the PATH's
CHROMES = ("Google Chrome", "Chromium")                                      # by the names the system knows them
WAIT_S = 5.0                                                                 # how long `open`'s answer is waited for


class MacBrowser(Browser):
    """`Browser`, over the system's `open`: opens windows, never fetches anything."""

    def open_window(self, url: str) -> None:
        """Open `url` in an app-mode window (`--app=<url>`, one argument) of «Google Chrome», else «Chromium»; in the
        default browser when the system knows neither. Returns once `open` answered (at most `WAIT_S` a name); the
        browser is not waited for. Raises `BrowserError` for an address that is not `http(s)` and when nothing can
        be started."""
        _checked(url)                                                        # before any process
        lines = ([OPENER, "-n", "-a", name, "--args", f"--app={url}"] for name in CHROMES)  # in order
        if not any(_opened(line) for line in lines):                        # the system knows neither
            open_default(url)                                                # the person's default browser


def open_default(url: str) -> None:
    """Open `url` in the person's default browser (`open <url>`), started apart and reaped, never waited for.
    Raises `BrowserError` for an address that is not `http(s)` and when `open` cannot be started."""
    _started([OPENER, _checked(url)])                                        # checked before any process


def _opened(argv: list[str]) -> bool:
    """True when `open` started the application `argv` names (it answered 0, or still runs at the bound); False when
    it could not start or answered that it knows no such application."""
    try:
        proc = start(argv)                                                   # apart and reaped
    except OSError:                                                          # `open` not runnable
        return False                                                         # the next one, then the default
    try:
        return proc.wait(timeout=WAIT_S) == 0                                # found and started
    except subprocess.TimeoutExpired:                                        # still running at the bound
        return True                                                          # counted as started

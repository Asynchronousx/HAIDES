"""A newer version, announced on this machine alone: the place where a release's window looks (`packaging/native.py
--feed`), what it is asked there, and what a person sees of it: one line in the page, whose control says «download», and
the release's own page in the browser. The packages that a person is given are built with no feed: of these the window must
ask nothing."""
from __future__ import annotations

import base64                                                                # a checksum's form
import http.server                                                           # the place
import json                                                                  # words in a page's expression
import threading                                                             # it answers beside the story

from tests.e2e.person import AutoPerson                                      # who looks at the page
from tests.e2e.test_window import until                                      # a page's condition
from tests.native.steps import menu_shown, pressed                           # the foot of the window; a press

NEWER = "99.0.0"                                                             # no release will ever have it
LINE = """(() => { const l = document.querySelector('.update-line'), c = l && l.querySelector('.update-install');
  return l && [l.querySelector('.update-words').textContent, c && c.textContent].join(' • '); })()"""  # as a person reads it
CONTROL = ".update-line .update-install"                                     # the one thing to press
OFFERED = f"{NEWER} is available • download"                                 # the app installs nothing itself on this system
OPENED = f"{NEWER} is available: its page was opened in the browser • download"  # and again, for whoever lost it
PAGE = "/releases/latest"                                                    # how the address of that page ends
ID = "x-user-staging-id"                                                     # the updater's own number for an installation


class Feed:
    """The place itself, on a port of the loopback that is taken before the app is built: it knows one file, `name`,
    the one that this system's window asks for."""

    def __init__(self, name: str):
        """It answers from now on, for as long as the story lasts."""
        self.name = name                                                     # `latest-mac.yml`, `latest.yml`
        self.asked: "list[tuple[str, dict[str, str]]]" = []                  # each request: its path, what it carries
        feed = self                                                          # within the class below

        class Answer(http.server.BaseHTTPRequestHandler):
            """One request."""

            def do_GET(self) -> None:
                """The one file; anything else is not there."""
                feed.asked.append((self.path, {key.lower(): value for key, value in self.headers.items()}))  # kept
                there = self.path.partition("?")[0] == f"/{feed.name}"       # what follows the mark is new at each request
                said = feed.text().encode("utf-8") if there else b""         # as a release has it
                self.send_response(200 if there else 404)                    # or: no such file
                self.send_header("Content-Length", str(len(said))), self.end_headers()  # its size
                self.wfile.write(said)                                       # whole

            def log_message(self, *_words) -> None:
                """Nothing is printed: the story says what was asked."""

        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Answer)  # any free port, held from here
        threading.Thread(target=self.server.serve_forever, daemon=True).start()  # beside the story

    @property
    def address(self) -> str:
        """What the app is built with."""
        return f"http://127.0.0.1:{self.server.server_port}/"                # the one form of a test's feed

    def text(self) -> str:
        """A newer version, as the builder announces one."""
        name, sum_ = f"HAIDES-{NEWER}.zip", base64.b64encode(bytes(64)).decode()  # a file that nobody has
        return f"version: {NEWER}\nfiles:\n  - url: {name}\n    sha512: {sum_}\npath: {name}\nsha512: {sum_}\n"


async def looked_for(person: AutoPerson, feed: "Feed | None", release: bool) -> "list":
    """What a page that is new asks about a newer version. Without a feed nothing, and it says so at once; a `release`
    asks the real one, whose answer is not this test's; with the test's `feed` the one file of its system, with no number
    of this installation, and its line is there. What was asked of the test's own until now."""
    if feed is None:                                                         # a package that a person is given
        said = await person.page.eval("window.adeHost.checkForUpdates(() => {})")  # as the page asks at its first state
        if (said == {"state": "off"}) is release:                            # a release that asks nobody, or another that does
            raise AssertionError(f"the window looks for updates, or a release's does not: {said}")  # what it answered
        return []                                                            # nobody of ours was asked
    await line_says(person, OFFERED)                                         # drawn
    wrong = [path for path, carried in feed.asked if path.partition("?")[0] != f"/{feed.name}" or ID in carried]  # else
    if wrong or not feed.asked:                                              # another file, a number, or nobody asked
        raise AssertionError(f"the feed was asked otherwise: {feed.asked}")  # as it was
    return feed.asked                                                        # to be read


async def line_says(person: AutoPerson, words: str) -> None:
    """The page's line about the newer version, its control with it, reads so."""
    await until(person.page, f"{LINE} === {json.dumps(words)}", 40.0)        # a check has 30 seconds


async def page_opened(person: AutoPerson, feed: Feed) -> None:
    """«download» pressed: the line says that the release's page was opened, and nothing was fetched from the feed."""
    before = len(feed.asked)                                                 # the checks of the pages until now
    await menu_shown(person), await pressed(person, CONTROL)                 # as a person does
    await line_says(person, OPENED)                                          # where the rest is done
    if len(feed.asked) != before:                                            # a package, a map of its blocks
        raise AssertionError(f"something was fetched: {feed.asked[before:]}")  # what

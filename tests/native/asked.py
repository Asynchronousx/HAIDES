"""A page on this machine that notes who asks for it: how a check knows that an address reached a browser."""
from __future__ import annotations

import http.server                                                           # one small page
import threading                                                             # served beside the check
import time                                                                  # a bound


class Asked:
    """A server on the loopback address, for as long as the block lasts; `came`: (path, the browser's own name) each."""

    def __init__(self):
        """Nothing is served yet."""
        self.came: "list[tuple[str, str]]" = []                              # in their order

    def __enter__(self) -> "Asked":
        """Served from now on, at a port the system gives."""
        came = self.came                                                     # for the class below

        class Page(http.server.BaseHTTPRequestHandler):
            """One answer for every path."""

            def do_GET(self):                                                # noqa: N802 the library's own name
                """The visit noted, a word answered."""
                came.append((self.path, self.headers.get("User-Agent", "")))  # who came
                self.send_response(200), self.end_headers(), self.wfile.write(b"made up")  # a page

            def log_message(self, *_said):
                """Nothing is printed."""
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Page)  # this machine alone
        threading.Thread(target=self.server.serve_forever, daemon=True).start()  # beside the check
        self.address = f"http://127.0.0.1:{self.server.server_port}/"        # to be opened
        return self                                                          # to be asked

    def __exit__(self, *_why) -> None:
        """Served no more."""
        self.server.shutdown(), self.server.server_close()                   # its port given back

    def wait(self, bound_s: float) -> "list[tuple[str, str]]":
        """Who came, as soon as somebody did, or nobody at the bound."""
        end = time.monotonic() + bound_s                                     # bounded
        while not self.came and time.monotonic() < end:                      # nobody yet
            time.sleep(0.2)                                                  # a pause
        return list(self.came)                                               # in their order

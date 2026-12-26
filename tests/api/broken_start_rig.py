"""A person's computer with stand-in CLIs and the real app on it: a home, a PATH and the app's folders of the test's own,
the backend a process as `haides --no-window` starts it, asked by its own control route. Nothing real is run or read.
"""
import json                                                                  # what the app keeps, and answers
import shutil                                                                # its own copy of the stand-in
import subprocess                                                            # the app, as typed
import sys                                                                   # this interpreter
import time                                                                  # how long a person waits
import urllib.request                                                        # a window's page
from collections.abc import Callable                                         # what sends from it
from pathlib import Path                                                     # the files

from ade.adapters.control_file import ControlFile                            # where the backend is, as the client reads it
from ade.adapters.env import Env                                             # over the test's folders
from ade.cli import ade as client                                            # the control route
from tests.desktop_rig import REPO                                           # the app under test

SID = "11111111-aaaa-4aaa-8aaa-111111111111"                                 # a conversation the person had
FAKE = REPO / "tests/windows/fake_claude.py"                                 # a Claude Code that works


class Computer:
    """One person's: their programs, their files, the app running or not."""

    def __init__(self, base: Path, claude: str | None = None):
        """`claude`: the body of its script; "": there is none; None: one that works."""
        self.home, self.bin, run = base / "home", base / "bin", base / "run"
        for each in (self.home / "work", self.bin, run):
            each.mkdir(parents=True)
        run.chmod(0o700)                                                     # as the system makes it
        self.config, self.data = self.home / ".config/haides", self.home / ".local/share/haides"
        for each in (self.config, self.data):
            each.mkdir(parents=True, mode=0o700)
        self.environ = {"HOME": str(self.home), "PATH": f"{self.bin}:/usr/bin:/bin", "SHELL": "/bin/sh", "LANG": "C.UTF-8",
                        "XDG_RUNTIME_DIR": str(run), "PYTHONPATH": str(REPO), "PYTHONDONTWRITEBYTECODE": "1"}
        self.program("flatpak", "exit 1")                                    # nothing opens on a screen
        self._opened = base / "opened.txt"                                   # what a browser was given
        for name in ("google-chrome", "chromium", "xdg-open"):
            self.program(name, f'printf "%s\\n" "$*" >> "{self._opened}"')
        if claude != "":
            here = shutil.copy(FAKE, base / FAKE.name)                       # what it knows it writes beside itself
            self.program("claude", claude or f'exec "{sys.executable}" "{here}" "$@"')

    def program(self, name: str, body: str) -> Path:
        """A stand-in on the PATH; a `body` that begins with `#!` is a whole file."""
        path = self.bin / name
        path.write_text(body if body.startswith("#!") else f"#!/bin/sh\n{body}\n", encoding="utf-8")
        path.chmod(0o755)
        return path

    def had(self, label: str) -> str:
        """The person's list before this start: one session they named. The file's text."""
        entry = {"id": None, "pid": None, "kind": "interactive", "name": None, "label": label, "cwd": str(self.home / "work"),
                 "first_started_at": 1, "last_listed": time.time(), "state": "open", "hidden_at": None}
        text = json.dumps({"version": 2, "folder": str(self.home / ".claude"), "entries": {SID: entry}, "pending": [],
                           "bring_over": False})
        (self.data / "record.json").write_text(text, encoding="utf-8")
        return text

    def typed(self, *words: str) -> subprocess.CompletedProcess:
        """`haides <words>`, waited for."""
        return subprocess.run([sys.executable, "-m", "ade", *words], cwd=self.home, env=self.environ, text=True,
                              stdin=subprocess.DEVNULL, capture_output=True, timeout=60)

    def timed(self, *words: str) -> "tuple[float, subprocess.CompletedProcess]":
        """`typed`, and how long it took."""
        began = time.monotonic()
        said = self.typed(*words)
        return time.monotonic() - began, said

    def ask(self, command: str, **args: object) -> object:
        """One command of the running backend, as a terminal sends it: its result."""
        info = client.find_backend(ControlFile(Env(self.environ)))
        answer = client.send(info, command, args, {})
        assert answer["ok"], answer                                          # refused: the message says why
        return answer["result"]

    def address(self) -> str:
        """The address of a new window, as `haides` gives it to the browser: good for one."""
        had = self._given()
        self.typed()                                                         # its browser is a stand-in
        end = time.monotonic() + 10
        while len(self._given()) == len(had) and time.monotonic() < end:     # started apart
            time.sleep(0.05)
        return self._given()[-1].split()[-1].split("--app=")[-1]

    def _given(self) -> list[str]:
        """What the browser was started with, a line each time."""
        return self._opened.read_text(encoding="utf-8").splitlines() if self._opened.exists() else []

    def window(self) -> Callable[..., object]:
        """A window opened: what sends a command of the person's own from it, and gives the answer."""
        with urllib.request.urlopen(self.address(), timeout=10) as page:     # one code, one window
            base = page.geturl()

        def send(command: str, **args: object) -> object:
            body = json.dumps({"name": command, "args": args}).encode()
            request = urllib.request.Request(base + "command", data=body, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=90) as answer:
                return json.loads(answer.read())
        return send

    def says(self, part, seconds: float) -> object:
        """What `part(state)` gives once it is true, asked again for `seconds`; else the state itself, for the message."""
        end = time.monotonic() + seconds
        while True:
            state = self.ask("state")
            if part(state):
                return part(state)
            if time.monotonic() >= end:
                return {name: state[name] for name in ("rows", "rows_problem", "terminal", "settings")}
            time.sleep(0.05)

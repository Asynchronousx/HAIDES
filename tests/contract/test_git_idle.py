"""The settings on the list of `model.git_settings` that name a program, or a way to another computer, for an occasion
that never comes here. Each is seen to be followed when its occasion comes (a commit, a server that asks who one is), so
that there is something to see, and not to be, however the app looks at the checkout: an ordinary one, and one that lacks
an object and says who has it. The whole backend with the real git (`tests/contract/real_rig.py`); the program writes one
word in the test's own folder (`made_repos.Trap`), and the other computer is this one (`Door`)."""
import asyncio                                                               # the use cases are async
import os                                                                    # a file's time
import threading                                                             # the server beside the test
from http.server import BaseHTTPRequestHandler, HTTPServer                   # a server of the test's own

import pytest                                                                # parametrised cases

from ade.adapters import git_reader                                          # its variables, changed per test
from tests.contract import made_repos as made                                # the made-up repositories
from tests.contract.made_repos import form                                   # a path as the app has it
from tests.contract.real_rig import RealRig                                  # the backend over them

AWAY = "made-up.example"                                                     # a computer that is nowhere (RFC 2606)


class Door:
    """A server on this computer that asks whoever comes for a name, and says whether somebody came."""

    def __init__(self):
        """Open, at a port the system chose."""
        came = self._came = []                                               # one entry each time

        class Asks(BaseHTTPRequestHandler):
            """What it answers: who are you."""

            def do_GET(self):                                                # noqa: N802, the library's name for it
                """Any address."""
                came.append(self.path)                                       # somebody was here
                self.send_response(401)                                      # not without a name
                self.send_header("WWW-Authenticate", 'Basic realm="made-up"'), self.send_header("Content-Length", "0")
                self.end_headers()                                           # and nothing else

            def log_message(self, *_words):
                """Nothing is printed."""

        self.server = HTTPServer(("127.0.0.1", 0), Asks)                     # nobody else's computer
        self.address = f"http://127.0.0.1:{self.server.server_port}"         # where it is
        threading.Thread(target=self.server.serve_forever, daemon=True).start()  # beside the test

    def sprung(self) -> bool:
        """Whether somebody came since the last time this was asked."""
        there = bool(self._came)                                             # once, or more
        self._came.clear()                                                   # set again
        return there                                                         # seen once

    def close(self) -> None:
        """Not open any more."""
        self.server.shutdown(), self.server.server_close()                   # its thread ends


def hooks(folder, trap, _door):
    """Hooks among the checkout's own files, as a tool keeps them for everybody who works there."""
    for name in ("post-index-change", "pre-commit", "reference-transaction"):  # any that a look may meet
        trap.script(folder / ".husky" / "_" / name)                          # as files
    made.put(folder / ".husky" / "_" / ".gitignore", "*\n")                  # no change of the checkout
    return {"core.hooksPath": ".husky/_"}, ("commit", "-q", "--allow-empty", "-m", "made-up")  # and when they run


def monitor(_folder, trap, _door):
    """A program that is asked which files changed."""
    return {"core.fsmonitor": f"{trap.line} #"}, ("status",)                 # by every look


def housekeeping(_folder, trap, _door):
    """A program that is asked which old objects are still needed."""
    return {"gc.recentObjectsHook": trap.word}, ("prune", "--expire=now")  # when some are thrown away


def tunnel(_folder, trap, _door):
    """The program that reaches a server."""
    return {"core.sshCommand": f"{trap.word} #"}, ("ls-remote", f"ssh://{AWAY}/x")  # when one is asked


def name_for(address):
    """The program that knows who one is for a server; `address`: the one it is for, or None for any."""
    def helper(_folder, trap, door):
        """Asked for a name when a server wants one."""
        stem = "credential" if address is None else f"credential.{door.address}"  # any server; this one
        return {f"{stem}.helper": f"!{trap.word} #"}, ("ls-remote", f"{door.address}/x")  # it wants one
    helper.__name__ = "helper" if address is None else "helper_of_one"       # as the test names it
    return helper                                                            # one of the two


def proxy(_folder, _trap, door):
    """Another computer that every way to a server goes through."""
    return {"http.proxy": door.address}, ("ls-remote", f"http://{AWAY}/x")   # when one is asked


def updating(folder, trap, _door):
    """What is done with a submodule that is behind."""
    made.held(folder, made.plain(folder.parent / "source"))                  # there is one
    return {"submodule.libs/one.update": f"!{trap.word} #"}, ("submodule", "update", "--force")  # when it is brought up


NAMED = [hooks, monitor, *([housekeeping] if made.version() >= (2, 42) else []), tunnel, name_for(None), name_for("one"),
         proxy, updating]                                                    # a program, or a place, since git knows it
SERVER = {tunnel: f"ssh://{AWAY}/x", proxy: f"http://{AWAY}/x"}              # who has what is lacking, by the way tried
LOST = {None: {"status", "diff"}, "HEAD:a.txt": {"status", "diff"}, "HEAD^{tree}": {"status"}}  # what the checkout
                                                                             # lacks, more each time → what is asked


@pytest.fixture
def base(tmp_path, monkeypatch):
    """The test's folder, its links followed, with the session's own repository in it; no person's settings, and nobody
    is asked for a name."""
    made.alone(monkeypatch, tmp_path)                                        # two empty files instead
    monkeypatch.setenv("GIT_TERMINAL_PROMPT", "0"), monkeypatch.setenv("GIT_ASKPASS", "")  # no question on the screen
    monkeypatch.delenv("SSH_ASKPASS", raising=False)                         # git asks by it where the one above is empty
    monkeypatch.setenv("NO_PROXY", "127.0.0.1"), monkeypatch.delenv("http_proxy", raising=False)  # straight to the door
    made.plain(tmp_path.resolve() / "home")                                  # where the session runs
    return tmp_path.resolve()                                                # as git prints paths


@pytest.fixture
def door():
    """The server, for the time of the test."""
    opened = Door()                                                          # at a port of its own
    yield opened                                                             # to be named
    opened.close()                                                           # nothing goes on after it


@pytest.mark.parametrize("named", NAMED, ids=lambda one: one.__name__)
def test_what_a_setting_names_for_another_occasion_is_never_started_here(named, base, door, monkeypatch):
    """A checkout beside the session's own, with that one setting: it is open, and git is run in it. What the setting
    names starts on its occasion, and by nothing that the app does with the checkout: whole, short of a file's text, short
    of what every look needs; for a git that knows both of the reader's variables, and for one from before the first."""
    # Catches: a setting on the list that a look at the changes follows; one that is only kept in check by an option or a
    # variable of the reader's which somebody takes away.
    async def body():
        trap, folder = made.Trap(base), made.plain(base / "it")              # a program; an ordinary repository
        settings, occasion = named(folder, trap, door)                       # what is named, and for when
        for key, value in settings.items():                                  # each
            made.git(folder, "config", key, value)                           # in the repository's own settings
        trap.sprung(), door.sprung()                                         # whatever that started
        made.tried(folder, *occasion)                                        # its occasion, by hand
        assert trap.sprung() | door.sprung(), "nothing to see"               # it is followed then
        rig = RealRig(monkeypatch, base, base / "home")                      # the backend
        rig.read(folder / "a.txt")                                           # the session read there
        await rig.start()                                                    # selected
        assert (await rig.rows())[1:] == [form(folder)]                      # listed
        older = {name: value for name, value in git_reader.ALONE.items() if name != "GIT_NO_LAZY_FETCH"}  # than 2.45
        for lost, asked in LOST.items():                                     # one thing less each time
            if lost is not None:                                             # not the first
                made.promised(folder, lost, SERVER.get(named, f"{door.address}/x"))  # a server is said to have it
            for given in (git_reader.ALONE, older)[:1 if lost is None else 2]:  # as it is; as the older one takes it
                with monkeypatch.context() as known:                         # for this look
                    known.setattr(git_reader, "ALONE", given)                # on every call
                    os.utime(folder / "c.txt", (len(given), len(LOST)))      # one that git noted the time of: anew
                    diff = await rig.looked_at(form(folder))                 # picked, and read every way
                assert not trap.sprung() and not door.sprung(), (lost, given)  # nothing was started, nobody asked
                assert asked <= {*rig.asked_in(folder)}                      # and git was run there
                rig.ran.clear()                                              # seen
                names = [entry["path"] for entry in (*diff["first"], *diff["second"])]  # its changes
                assert lost or (sorted(names) == ["a.txt", "b.txt"] and diff["notes"] == [])  # as ever, when it is whole
    asyncio.run(body())


@pytest.mark.parametrize("named", [tunnel, name_for(None), name_for("one"), proxy], ids=lambda one: one.__name__)
def test_a_server_would_be_asked_by_the_apps_own_lines(named, base, door, monkeypatch):
    """The same checkout short of something, looked at with neither of the reader's two variables: what the setting names
    is followed. So it is they that keep git from it, and the test above has something to see."""
    # Catches: a checkout that git gives up on before it asks anybody.
    async def body():
        trap, folder = made.Trap(base), made.plain(base / "it")              # a program; an ordinary repository
        for key, value in named(folder, trap, door)[0].items():              # what is named
            made.git(folder, "config", key, value)                           # in the repository's own settings
        made.promised(folder, "HEAD^{tree}", SERVER.get(named, f"{door.address}/x"))  # what every look needs
        rig = RealRig(monkeypatch, base, base / "home")                      # the backend
        rig.read(folder / "a.txt")                                           # the session read there
        await rig.start(), await rig.rows()                                  # selected; listed
        trap.sprung(), door.sprung()                                         # nothing yet
        monkeypatch.setattr(git_reader, "ALONE", {})                         # neither
        await rig.looked_at(form(folder))                                    # picked, and read every way
        assert trap.sprung() | door.sprung()                                 # followed
    asyncio.run(body())

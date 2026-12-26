"""CLIs that npm installed, on the real system: the packages of Codex, OpenCode and Pi at the versions that `ade/clis`
names, put by this machine's own npm into a folder of this check (`npm install --global --prefix`). Nobody is signed in
and no model is asked: each one's version is read, an argument it refuses is said back by it, its window is opened and
closed. It needs Node.js, the network and a minute or two. Without `tests/conftest.py`, whose stand-ins for the CLIs are
programs that are found before any script.

    python -m pytest --noconftest -p tests.windows.bound -q -s tests/windows/real_npm.py
"""
import asyncio                                                               # the runs, and the pty's loop
import os                                                                    # this process's own environment
import re                                                                    # what is only drawn
import subprocess                                                            # npm
import time                                                                  # how long it took

import pytest                                                                # one case per CLI

from ade.adapters.windows import npm_script, run                             # under test
from ade.adapters.windows.pty_bridge import WinPty                           # and in a terminal
from tests.windows.processes import running                                  # who is left
from tests.windows.real_pty_bridge import Seen                               # what a pty handed on

PACKAGES = {"codex": ("@openai/codex", "0.179.0"),                           # its script starts Node.js with a file
            "opencode": ("@opencode/cli", "2.6.6"),                          # and this one's a program
            "pi": ("@earendil-works/pi-coding-agent", "1.11.0")}             # as Codex's
WORDS = 'a b "c  d" & echo %PATH% ^ | > é \\" end\\'                         # what a batch file would read as commands
REFUSED = {"codex": f"--sandbox={WORDS}", "opencode": f"--log-level={WORDS}",
           "pi": f"--{WORDS}"}                                               # each names what it does not know
ALONE = {"codex": (), "opencode": ("--standalone",), "pi": ("--offline",)}   # no server that outlives this check
DRAWN = re.compile(r"\x1b(?:\][^\x07\x1b]*(?:\x07|\x1b\\)|\[[0-9;?<>=]*[ -/]*[@-~]|[@-Z\\-_])")  # all but the text


@pytest.fixture(scope="module")
def environ(tmp_path_factory):
    """What the three are started with: the folder npm put them in first on the PATH, and folders of their own for what
    they write."""
    here = tmp_path_factory.mktemp("npm")                                    # nobody else's
    names = [f"{package}@{version}" for package, version in PACKAGES.values()]  # fixed
    begun = time.monotonic()                                                 # the network is most of it
    line = ["cmd", "/c", "npm", "install", "--global", "--prefix", str(here), "--no-fund", "--no-audit", *names]
    made = subprocess.run(line, capture_output=True, text=True, timeout=600)  # npm's own script: with fixed words
    print(f"\nnpm install took {time.monotonic() - begun:.0f} s: {made.stdout.strip()} {made.stderr.strip()[-600:]}")
    assert made.returncode == 0                                              # all are there
    for name in PACKAGES:                                                    # the shape this is all about
        print(f"{name}.cmd: {(here / f'{name}.cmd').read_bytes()!r}")
    own = {"CODEX_HOME": here / "codex-home", "PI_CODING_AGENT_DIR": here / "pi-home",
           **{f"XDG_{one}_HOME": here / one for one in ("CONFIG", "DATA", "STATE")}}
    for folder in own.values():                                              # Codex wants its own to be there
        folder.mkdir()
    return {**os.environ, **{name: str(folder) for name, folder in own.items()},
            "PATH": f"{here}{os.pathsep}{os.environ['PATH']}"}


def said(environ, *argv):
    """How one line ended, and all it printed."""
    got = asyncio.run(run.run(argv, environ["CODEX_HOME"], environ, 60.0, 1 << 16))  # as the app runs one
    return got.code, (got.stdout + got.stderr).decode("utf-8", "replace")    # both streams


@pytest.mark.parametrize("name", PACKAGES)
def test_a_cli_from_npm_is_found_and_its_version_read(environ, name):
    # Catches: «not on the PATH» for a CLI that is, or its script run by the command processor.
    found = run.installed(name, environ, False)                              # as the app asks
    assert found.lower().endswith(f"{name}.cmd") and npm_script.behind(found) is not None  # npm's script stands for it
    whole = run.line((found, "--version"), environ)                          # what is started
    print(f"{name}: {whole}")
    assert whole[0].lower().endswith(".exe") and not any(part.lower().endswith(run.SCRIPTS) for part in whole)
    for argv in ((name, "--version"), (found, "--version")):                 # by its name; by the path that was found
        code, text = said(environ, *argv)
        print(f"{argv}: {code} {text.strip()!r}")
        assert code == 0 and PACKAGES[name][1] in text                       # the version npm installed


@pytest.mark.parametrize("name", PACKAGES)
def test_an_argument_arrives_whole(environ, name):
    # Catches: a prompt cut at a quote, its `%PATH%` filled in, or what follows `&` run as a command.
    code, text = said(environ, run.installed(name, environ, False), REFUSED[name])  # an argument it does not take
    print(f"{name}: {code} {text.strip()[-400:]!r}")
    assert code not in (0, None) and WORDS in text                           # it says it back as it was given


@pytest.mark.parametrize("name", PACKAGES)
def test_its_window_opens_and_nobody_is_left_when_it_is_closed(environ, name, tmp_path):
    # Catches: a session that stays black, or one that goes on with no window after it was closed.
    before = set(running())                                                  # who runs already

    async def body():
        """(what it drew, how it ended)."""
        pty = WinPty()                                                       # one terminal
        seen = Seen(pty)                                                     # its answers to the console's question
        await pty.open((run.installed(name, environ, False), *ALONE[name]), str(tmp_path), environ, 100, 30)
        text = ""                                                            # nothing yet
        while len(text.split()) < 5 and seen.at() < 40 and not seen.code:    # some words on its screen
            await asyncio.sleep(0.25)                                        # it takes a moment to start
            text = DRAWN.sub(" ", seen.output.decode("utf-8", "replace"))    # what a person reads
        came, ended = seen.at(), list(seen.code)                             # when; it is still there
        return text, came, ended, await pty.close()                          # the hangup
    text, came, ended, code = asyncio.run(body())
    print(f"{name}: drew {' '.join(text.split())[:300]!r} after {came:.1f} s; closed: {code}")
    assert len(text.split()) >= 5 and ended == []                            # it drew, and stayed
    left = {}                                                                # who is still there
    for _ in range(40):                                                      # each goes in its own time, bounded
        left = {pid: one for pid, one in running().items() if pid not in before
                and one[1].lower() in ("node.exe", "codex.exe", "opencode.exe")}
        if not left:
            break
        time.sleep(0.25)
    assert not left                                                          # Node.js and what it started are gone

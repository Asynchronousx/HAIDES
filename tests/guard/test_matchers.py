"""Each matcher of the guard bites: a planted violation in a temporary tree makes its rule fail.

A guard that is green on an empty tree proves nothing; here every rule is fed the thing it exists to refuse.
"""
import subprocess                                                            # a throwaway git repository
from pathlib import Path                                                     # the temporary tree

import pytest                                                                # parametrised cases

from tests.guard import rules_outside, rules_page, rules_py                  # the rules under test
from tests.guard import rules_claude                                         # the rules on Claude Code's own names
from tests.guard import rules_clis                                           # the rule on the CLIs a file describes
from tests.guard import rules_sheets                                         # the rules on the look's values
from tests.guard import rules_git                                            # the rule on where git is asked
from tests.guard import rules_tags                                           # the rule on build tags

LONG = "\n".join(f"    x{i} = {i}" for i in range(51))                       # 51 statements: a function too long
ADDRESS = ("function extensionAddress(module) {\n  if (!" + rules_page.ADDRESS_FORM + ".test(module)) throw new "
           "TypeError('no');\n  return module;\n}")                          # js/main's one test, as the rule wants it
JS_LONG = "\n".join(f"  const x{i} = {i};" for i in range(51))               # the same in JavaScript
CASES = [                                                                    # (rule, path, planted text, fragment of the message)
    (rules_py.py_sizes, "ade/model/big.py", "x = 1\n" * 501, "501 lines"),
    (rules_py.py_sizes, "ade/model/long.py", f"def f():\n{LONG}\n", "::f: 52 lines"),
    (rules_py.hidden_functions, "tests/native/story.py", "def said():\n    pass\n\n\nasync def used():\n    said = 1\n"
     "    await said()\n", "::used: said hides"),                             # as it stood in the story of one system
    (rules_py.defined_twice, "ade/usecases/x.py", "class Life:\n    def begins(self, folder):\n        pass\n\n"
     "    def begins(self):\n        pass\n", "Life.begins takes the place of the one in line 2"),  # its caller got the other
    (rules_py.defined_twice, "tests/unit/test_x.py", "def test_a():\n    pass\n\n\ndef test_a():\n    pass\n",
     "test_a takes the place"),                                              # one of the two never ran
    (rules_py.layers, "ade/model/up.py", "from ade.adapters import clock\n", "imports point one way"),
    (rules_py.layers, "ade/usecases/up.py", "import ade.api.server\n", "imports point one way"),
    (rules_py.layers, "ade/api/side.py", "from ade.cli import ade\n", "imports point one way"),
    (rules_py.layers, "ade/adapters/up.py", "from ..usecases import view\n", "imports point one way"),
    (rules_py.layers, "ade/model/io.py", "import os\n", "no I/O in model"),
    (rules_py.layers, "ade/model/io.py", "from pathlib import Path\n", "no I/O in model"),
    (rules_py.layers, "ade/model/io.py", "def f(p):\n    return open(p).read()\n", "no I/O in model"),
    (rules_py.pty_only_in_bridge, "ade/usecases/x.py", "import os\nos.write(3, b'x')\n", "calls os.write"),
    (rules_py.pty_only_in_bridge, "ade/adapters/x.py", "from os import write\nwrite(3, b'x')\n", "calls os.write"),
    (rules_py.pty_only_in_bridge, "ade/adapters/x.py", "import pty\n", "imports pty"),
    (rules_py.pty_only_in_bridge, "ade/adapters/x.py", "import os\nos.openpty()\n", "calls os.openpty"),
    (rules_py.pty_only_in_bridge, "ade/adapters/posix/tty.py", "import os\nos.write(3, b'x')\n", "calls os.write"),  # makes
    (rules_py.pty_only_in_bridge, "ade/adapters/windows/pty_bridge.py", "import os\nos.write(3, b'x')\n", "calls os.write"),
    (rules_py.pty_only_in_bridge, "ade/adapters/pty_bridge.py", "import pty\n", "imports pty"),  # one; writes to one
    (rules_py.call_sites, "ade/usecases/sessions.py", "def f(p):\n    p.feed_pty(b'x')\n", "feed_pty is called at"),
    (rules_py.call_sites, "ade/usecases/view.py", "def f(t):\n    t.send_input(1, b'x')\n", "send_input is called at"),
    (rules_py.named_executables, "ade/usecases/x.py", "ARGV = ['claude', 'agents']\n", "'claude' belongs to"),
    (rules_py.named_executables, "ade/usecases/x.py", "ARGV = ['git', 'status']\n", "'git' belongs to"),
    (rules_py.named_executables, "ade/adapters/x.py", "ARGV = ['fc-list']\n", "'fc-list' belongs to"),
    (rules_py.named_executables, "ade/adapters/x.py", "ARGV = ['dconf', 'dump']\n", "'dconf' belongs to"),
    (rules_py.named_executables, "ade/adapters/x.py", "ARGV = ['systemd-run', 'x']\n", "'systemd-run' belongs to"),
    (rules_py.git_allow_list, "ade/adapters/git_reader.py", "ALLOWED = ('status', 'push')\n", "'push' is not in"),
    (rules_py.git_allow_list, "ade/adapters/git_reader.py", "OTHER = ()\n", "ALLOWED is not assigned"),
    (rules_git.git_asked, "ade/usecases/x.py", "from ade.adapters.git_reader import GitReader as G\n", "imports the git reader"),
    (rules_git.git_asked, "ade/usecases/x.py", "async def f(self):\n    await self._git.run('/x', 'status')\n", "uses the git"),
    (rules_git.git_asked, "ade/usecases/changes.py", "async def f(git):\n    await git.run_at('/x', '/', 'diff')\n", "uses the git"),
    (rules_git.git_asked, "ade/usecases/changes.py", "def f(git):\n    reader = git\n", "uses the git reader as git"),
    (rules_git.git_asked, "ade/usecases/worktree.py", "def f(self, g):\n    self._git = Locator(g)\n", "keeps the git reader"),
    (rules_git.git_asked, "ade/launcher.py", "def f(a):\n    return Branches(a.git)\n", "uses the git reader as a.git"),
    (rules_git.git_asked, "ade/usecases/changes.py", "async def f(self):\n    await self._locator._asked.own('/x', 'diff')\n",
     "asks git with no look"),
    (rules_git.git_asked, "ade/usecases/_checkout.py", "class Locator:\n    async def pick(self):\n        await "
     "self._asked.own('/x', 'diff')\n", "with no look at the folder in Locator.pick"),
    (rules_git.git_asked, "ade/usecases/links.py", "from ade.usecases._checkout import Checkout\nX = Checkout('/', '/', '/.git')\n",
     "makes a Checkout"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "import subprocess\n", "processes start only under"),
    (rules_outside.outside_calls, "ade/api/x.py", "import asyncio\nasyncio.create_subprocess_exec('x')\n", "processes start"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "import os\nos.system('x')\n", "processes start only under"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "import os\nos.execv('x', [])\n", "processes start only under"),
    (rules_outside.outside_calls, "ade/adapters/clock.py", "import os\nX = os.environ['HOME']\n", "reads the environment"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "from os import getenv\nX = getenv('HOME')\n", "reads the environment"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "import time\n", "reads a clock"),
    (rules_outside.outside_calls, "ade/model/x.py", "from datetime import datetime\nX = datetime.now()\n", "reads a clock"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "def f(p):\n    open(p, 'w')\n", "opens a file for writing"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "def f(p, m):\n    open(p, mode=m)\n", "opens a file for writing"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "def f(p):\n    p.open('a')\n", "opens a file for writing"),
    (rules_outside.outside_calls, "ade/api/x.py", "def f(p):\n    p.mkdir()\n", "calls p.mkdir"),
    (rules_outside.outside_calls, "ade/api/x.py", "def f(p):\n    p.write_text('x')\n", "calls p.write_text"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "def f(self):\n    self._path.touch()\n", "calls self._path.touch"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "from pathlib import Path\nPath('x').touch()\n", "calls ?.touch"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "from ade.api.server import WEB_DIR\nWEB_DIR.write_text('x')\n",
     "calls ade.api.server.WEB_DIR.write_text"),                             # a path imported from the app
    (rules_outside.outside_calls, "ade/usecases/x.py", "from ade.api.server import WEB_DIR\nWEB_DIR.mkdir()\n",
     "calls ade.api.server.WEB_DIR.mkdir"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "from ade.adapters.log import LOG_FILE\nLOG_FILE.unlink()\n",
     "calls ade.adapters.log.LOG_FILE.unlink"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "from ade.adapters import settings_store\nsettings_store.os.unlink('/x')\n",
     "calls ade.adapters.settings_store.os.unlink"),                         # a writer reached through another module
    (rules_outside.outside_calls, "ade/usecases/x.py", "import ade.adapters.settings_store as s\ns.os.replace('a', 'b')\n",
     "calls ade.adapters.settings_store.os.replace"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "import ade.adapters.log as L\nL.SOME_PATH.touch()\n",
     "calls ade.adapters.log.SOME_PATH.touch"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "from ade.model import driving\ndriving.touch(d, 1.0, True)\n",
     "calls ade.model.driving.touch"),                                       # through an attribute: judged here
    (rules_outside.outside_calls, "ade/usecases/x.py", "async def f(pty, a):\n    await pty.open(argv=a, cols=1)\n",
     "opens a file for writing"),                                            # the keyword form dodged the rule
    (rules_outside.outside_calls, "ade/usecases/x.py", "class T:\n    def f(self):\n        self._hub.touch(True)\n",
     "calls self._hub.touch"),                                               # the pinned call, elsewhere
    (rules_outside.outside_calls, "ade/usecases/terminal.py",
     "class Terminal:\n    def other(self):\n        self._hub.touch(True)\n", "calls self._hub.touch"),  # another scope
    (rules_outside.outside_calls, "ade/usecases/terminal.py",
     "class Terminal:\n    async def _open(self, pty, m):\n        await pty.open(m)\n        await pty.open(m)\n"
     "    async def other(self, pty, m):\n        await pty.open(m)\n", "opens a file for writing"),  # outside its pinned site
    (rules_outside.outside_calls, "ade/adapters/git_reader.py", "import os\nos.replace('a', 'b')\n", "calls os.replace"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "import shutil\n", "imports shutil"),
    (rules_outside.dependencies, "ade/usecases/x.py", "import aiohttp\n", "imports aiohttp"),
    (rules_outside.dependencies, "ade/adapters/x.py", "from watchfiles import awatch\n", "imports watchfiles"),
    (rules_outside.dependencies, "ade/usecases/x.py", "import pygments.lexers\n", "imports pygments.lexers"),
    (rules_outside.dependencies, "ade/adapters/windows/pty_bridge.py", "import winpty\n", "imports winpty"),
    (rules_outside.dependencies, "ade/usecases/x.py", "import socket\n", "no network import"),
    (rules_outside.dependencies, "ade/adapters/x.py", "from urllib.request import urlopen\n", "no network import"),
    (rules_outside.dependencies, "ade/adapters/x.py", "import http.client\n", "no network import"),
    (rules_py.layer_package, "ade/usecases/x.py", "import ade_layer\n", "never imported statically"),
    (rules_py.layer_package, "ade/usecases/x.py", "from ade_layer.web import y\n", "never imported statically"),
    (rules_py.layer_package, "ade/usecases/x.py", "M = importlib.import_module('ade_layer')\n", "names the optional"),
    (rules_py.layer_package, "ade/web/js/x.js", "const m = 'ade_layer';\n", "names the optional package"),
    (rules_py.layer_package, "ade/launcher.py", 'LAYER_PACKAGE = "ade_layer"\nOTHER = "ade_layer"\n', "names the optional"),
    (rules_outside.no_skips, "tests/test_x.py", "import pytest\ndef test_a():\n    pytest.skip('later')\n", "never skipped"),
    (rules_outside.no_skips, "tests/test_x.py", "import pytest\n@pytest.mark.xfail\ndef test_a():\n    pass\n", "never skipped"),
    (rules_outside.no_skips, "tests/test_x.py", "from pytest import mark\n@mark.skipif(True, reason='x')\ndef test_a():\n    pass\n", "never skipped"),
    (rules_page.page_sizes, "ade/web/js/big.js", "const x = 1;\n" * 501, "501 lines"),
    (rules_page.page_sizes, "ade/web/js/long.js", f"export function f() {{\n{JS_LONG}\n}}\n", "::f: 53 lines"),
    (rules_page.page_network, "ade/web/js/sessions.js", "const r = await fetch('command');\n", "fetch"),
    (rules_page.page_network, "ade/web/js/main.js", "const s = new WebSocket(u);\n", "WebSocket"),
    (rules_page.page_network, "ade/web/js/api.js", "navigator.sendBeacon(u);\n", "sendBeacon"),
    (rules_page.page_radius, "ade/web/js/theme.js", "el.style.borderRadius = '4px';\n", "borderRadius"),
    (rules_page.page_radius, "ade/web/js/theme.js", "el.style.setProperty('border-radius', v);\n", "border-radius"),
    (rules_page.page_radius, "ade/web/style.css", ".box { border-radius: 4px; }\n", "border-radius: 4px"),
    (rules_page.page_radius, "ade/web/style.css", ".box { width: calc(var(--radius) * 2); }\n", "width"),
    (rules_page.page_radius, "ade/web/index.html", "<div style=\"border-radius: 2px\"></div>\n", "the shell sets no radius"),
    (rules_sheets.sheet_values, "ade/web/bar.css", ".row { transition: color var(--answers), opacity 90ms; }\n", "a raw time"),
    (rules_sheets.sheet_values, "ade/web/bar.css", ".row { animation: come var(--late) ease-out; }\n", "a raw curve"),
    (rules_sheets.sheet_values, "ade/web/bar.css", ".row { color: #3aa8a8; }\n", "a raw colour"),
    (rules_sheets.sheet_values, "ade/web/bar.css", ".row { background: rgba(0, 0, 0, .4) }\n", "a raw colour"),
    (rules_sheets.sheet_values, "ade/web/bar.css", ".row { padding: 0 11px; }\n", "a raw size"),
    (rules_sheets.sheet_values, "ade/web/style.css", ":root { --s8: 8px; }\n.row { height: 24px; }\n", "height: 24px: a raw size"),
    (rules_sheets.sheet_capitals, "ade/web/bar.css", ".icon { translate: 0 var(--caps-shift, 0px); }\n", "never by translate"),
    (rules_sheets.sheet_capitals, "ade/web/bar.css", ".icon { transform: translateY(var(--caps-shift)); }\n", "by transform"),
    (rules_page.page_extension_import, "ade/web/js/main.js", "import(state.module).then((m) => m.mount());\n",
     "takes extensionAddress"),                                              # the state's address imported as it is
    (rules_page.page_extension_import, "ade/web/js/main.js", "function extensionAddress(m) { return m; }\n"
     "import(extensionAddress(m));\n", "one function extensionAddress tests"),  # a function that tests nothing
    (rules_page.page_extension_import, "ade/web/js/main.js", f"{ADDRESS}\nimport(extensionAddress(a));\n"
     "import(extensionAddress(b));\n", "2 dynamic import()"),                # a second way in
    (rules_page.page_imports, "ade/web/js/main.js", "import { h } from 'https://cdn.example/h.js';\n", "import from"),
    (rules_page.page_imports, "ade/web/js/main.js", "import { h } from 'preact';\n", "import from"),
    (rules_page.page_imports, "ade/web/js/sessions.js", "const m = await import('./x.js');\n", "a dynamic import()"),
    (rules_outside.host_names, "ade/adapters/x.py", "import platform\n", "imports platform"),
    (rules_outside.host_names, "ade/usecases/x.py", "from platform import system\n", "imports platform.system"),
    (rules_outside.host_names, "ade/adapters/x.py", "from sys import platform\n", "imports sys.platform"),
    (rules_outside.host_names, "ade/adapters/env.py", "import sys\nX = getattr(sys, 'platform')\n",
     "reads getattr(sys, 'platform')"),                                      # the idiom: no `sys.platform` name in it
    (rules_outside.host_names, "ade/adapters/x.py", "import sys as s\nX = s.platform\n", "reads sys.platform"),
    (rules_outside.host_names, "ade/api/x.py", "import os\nX = os.name\n", "reads os.name"),
    (rules_outside.host_names, "ade/adapters/x.py", "import os\nX = os.uname().sysname\n", "reads os.uname"),
    (rules_outside.host_names, "ade/adapters/x.py", "import sysconfig\nX = sysconfig.get_platform()\n",
     "reads sysconfig.get_platform"),
    (rules_outside.host_names, "ade/launcher.py", "from ade.adapters import host\n", "only ade/adapters/hosted.py asks"),
    (rules_outside.host_names, "ade/adapters/env.py", "from ade.adapters.host import named\n", "only ade/adapters/hosted"),
]
CASES += [                                                                   # Claude Code named past its port
    (rules_claude.claude_behind_its_port, "ade/usecases/x.py", "from ade.adapters.claude.cli import ClaudeCli\n",
     "x.py:1: imports Claude Code's own modules"),
    (rules_claude.claude_behind_its_port, "ade/api/x.py", "from ade.adapters import claude\n", "x.py:1: imports"),
    (rules_claude.claude_behind_its_port, "ade/cli/x.py", "import json\nimport ade.adapters.claude.cli\n", "x.py:2: "),
    (rules_claude.claude_behind_its_port, "ade/usecases/y.py", "def f():\n    from ..model.claude import trust\n",
     "y.py:2: imports"),                                                     # inside a function, by relative dots
    (rules_claude.claude_behind_its_port, "ade/model/x.py", "from ade.model.claude.trust import REFUSAL\n", "x.py:1: "),
    (rules_claude.claude_behind_its_port, "ade/adapters/x.py", "from ade.model.claude import entry\n", "x.py:1: "),
    (rules_claude.claude_behind_its_port, "ade/launcher.py", "import ade.model.claude\n", "launcher.py:1: imports"),
]
CASES += [                                                                   # what only Claude Code writes, elsewhere
    (rules_claude.claude_fields, "ade/usecases/x.py", "X = entry['waitingFor']\n", "'waitingFor' is Claude Code's own"),
    (rules_claude.claude_fields, "ade/model/x.py", "X = {'sessionId': 1}\n", "'sessionId' is Claude Code's own"),
    (rules_claude.claude_fields, "ade/adapters/x.py", "F = 'forkParentSessionId'\n", "'forkParentSessionId' is"),
    (rules_claude.claude_fields, "ade/adapters/x.py", "def f(i):\n    return f'{i}.jsonl'\n", "'.jsonl' is"),
]
CLEAN = [                                                                    # (rule, path, text): the allowed form passes
    (rules_py.defined_twice, "ade/usecases/x.py", "class Life:\n    @property\n    def on(self):\n        return 1\n\n"
     "    @on.setter\n    def on(self, value):\n        pass\n"),              # a property and its setter
    (rules_claude.claude_fields, "ade/model/claude/entry.py", "X = entry['waitingFor']\n"),
    (rules_claude.claude_fields, "ade/adapters/claude/x.py", "F = 'a.jsonl', 'sessionId'\n"),
    (rules_claude.claude_fields, "ade/usecases/x.py", '"""Reads `sessionId`."""\nX = "session_id"  # sessionId\n'),
    (rules_claude.claude_behind_its_port, "ade/launcher.py", "from ade.adapters.claude.cli import ClaudeCli\n"),
    (rules_claude.claude_behind_its_port, "ade/adapters/sources.py", "from ade.adapters.claude.source import ClaudeSource"),
    (rules_claude.claude_behind_its_port, "ade/adapters/claude/source.py", "from ade.model.claude import entry\n"),
    (rules_claude.claude_behind_its_port, "ade/model/claude/x.py", "from ade.model.claude.transcript import digest\n"),
    (rules_claude.claude_behind_its_port, "ade/usecases/x.py", "import ade.adapters.claude_other, ade.model.claudes\n"),
    (rules_py.layers, "ade/model/ok.py", "from pathlib import PurePosixPath\nfrom ade.model import view\n"),
    (rules_py.layers, "ade/launcher.py", "from ade.usecases import layer_seam\nfrom ade.api import server\n"),
    (rules_py.layer_package, "ade/launcher.py", 'LAYER_PACKAGE = "ade_layer"                # the one home\n'),
    (rules_git.git_asked, "ade/launcher.py", "from ade.adapters.git_reader import GitReader\nclass A:\n    git: GitReader\n"
     "git = GitReader(run)\nX = Adapters(git=git), Changes(a.git, a.fs), Worktrees(a.git)\n"),
    (rules_git.git_asked, "ade/usecases/changes.py", "def f(self, git, fs):\n    self._locator = Locator(git, fs)\n"),
    (rules_git.git_asked, "ade/usecases/_checkout.py", "class Locator:\n    async def ask(self):\n        await "
     "self._asked.own('/x', 'diff')\n"),
    (rules_page.page_extension_import, "ade/web/js/main.js", f"{ADDRESS}\nimport(extensionAddress(e.module));\n"),
    (rules_outside.outside_calls, "ade/usecases/x.py", "def f(p):\n    return open(p, 'rb').read() + p.open().read()\n"),
    (rules_outside.outside_calls, "ade/adapters/log.py", "def f(p):\n    p.mkdir()\n    open(p, 'a')\n"),
    (rules_outside.dependencies, "ade/api/server.py", "from aiohttp import web\nfrom urllib.parse import urlsplit\n"),
    (rules_outside.host_names, "ade/adapters/host.py", "import platform\nimport sys\nX = sys.platform, getattr(sys, 'platform')\n"),
    (rules_outside.host_names, "ade/adapters/hosted.py", "from ade.adapters import host as hosts\nX = hosts.host()\n"),
    (rules_outside.host_names, "ade/adapters/peer.py", "import os\nimport sys\nX = sys.byteorder, os.getpid(), p.name\n"),
    (rules_outside.dependencies, "ade/cli/ade.py", "import urllib.request\n"),
    (rules_py.named_executables, "tools/record_fixtures.py", "ARGV = ['claude', 'agents']\n"),
    (rules_sheets.sheet_values, "ade/web/style.css", ":root { --late: 300ms; --red: #e07070; --s8: 8px; }\n"
     ".a { transition: color var(--late); border: 1px solid transparent; animation: x 0s; outline: 3px solid currentColor; }\n"),
    (rules_sheets.sheet_capitals, "ade/web/bar.css", ".icon { position: relative; top: var(--caps-shift, 0px); }\n"),
    (rules_page.page_radius, "ade/web/js/theme.js", "root.style.setProperty('--radius', value);  // the radius\n"),
    (rules_page.page_radius, "ade/web/style.css", ":root { --radius: 0px; }\n/* radius */\n.box { border-radius: var(--radius); }\n"),
    (rules_page.page_network, "ade/web/js/api.js", "const r = await fetch('command'); const s = new WebSocket(u);\n"),
    (rules_page.page_imports, "ade/web/js/main.js", "import { a } from './api.js';\nimport { T } from '../vendor/xterm.mjs';\nawait import(m);\n"),
]


def plant(root: Path, rel: str, text: str) -> Path:
    """Write one file of a made-up tree and return the tree's root."""
    path = root / rel                                                        # where the rule will look
    path.parent.mkdir(parents=True, exist_ok=True)                           # its folders
    path.write_text(text, encoding="utf-8")                                  # the planted source
    return root                                                              # what a rule is given


@pytest.mark.parametrize("rule, rel, text, fragment", CASES, ids=[f"{c[0].__name__}:{c[3]}" for c in CASES])
def test_matcher_bites(tmp_path, rule, rel, text, fragment):
    """The planted violation is reported, by a message that names it."""
    violations = rule(plant(tmp_path, rel, text))                            # the rule on the made-up tree
    assert any(fragment in v for v in violations), violations                # it bit, and said what on


@pytest.mark.parametrize("rule, rel, text", CLEAN, ids=[f"{c[0].__name__}:{c[1]}" for c in CLEAN])
def test_allowed_form_passes(tmp_path, rule, rel, text):
    """The form the rule allows is not reported: the matcher is not simply failing on everything."""
    assert rule(plant(tmp_path, rel, text)) == []                            # no violation


def test_send_command_needs_a_table_name(tmp_path):
    """`sendCommand` takes a string literal that is a name of the table; `js/keys` alone may pass a variable."""
    names = frozenset({"select", "tab"})                                     # a made-up table
    plant(tmp_path, "ade/web/js/sessions.js", "sendCommand('select', {});\napi.sendCommand('nope');\nsendCommand(name);\n")
    plant(tmp_path, "ade/web/js/keys.js", "sendCommand(fromKeyMap, {});\n")  # the stated exception
    violations = rules_page.page_commands(tmp_path, names)                   # the rule on the made-up page
    assert len(violations) == 2 and all("sessions.js" in v for v in violations), violations  # the two bad calls only
    assert "no such command" in violations[0] and "string literal" in violations[1]  # each named for what it is


def test_a_name_imported_from_a_module_that_has_none_is_found(tmp_path):
    """The helper that a browser test took from another one was gone, and the file was loaded by no run of a day. What is
    set under an `if` or a `try`, handed on by an import, or is a module of the package itself is there."""
    plant(tmp_path, "tests/e2e/rows.py", "import os\ntry:\n    import tomllib as toml\nexcept ImportError:\n    toml = None\n"
          "if os.name == 'nt':\n    LIT, DIM = 1, 2\n\n\nasync def onto(page):\n    over = page\n    return over\n")
    plant(tmp_path, "tests/e2e/test_ok.py", "from tests.e2e import rows\nfrom tests.e2e.rows import DIM, onto, os, toml\n"
          "from os import nothing\nfrom .rows import LIT\n")
    assert rules_py.names_not_there(tmp_path) == []
    plant(tmp_path, "tests/e2e/test_x.py", "from tests.e2e.rows import LIT, over\nfrom .rows import under\n")
    assert rules_py.names_not_there(tmp_path) == ["tests/e2e/test_x.py:1: tests.e2e.rows has no over",
                                                  "tests/e2e/test_x.py:2: tests.e2e.rows has no under"]


def test_pinned_call_sites(tmp_path):
    """A pinned call site is present exactly once, or listed as pending; never both, never twice."""
    assert len(rules_py.call_sites(tmp_path, pending={})) == 11               # nothing built, nothing listed: eleven gaps
                                                                             # (three of the shells, four of a view that
                                                                             # the backend holds)
    plant(tmp_path, "ade/usecases/terminal.py", "class Terminal:\n    def send_input(self, page, data):\n"
          "        self._pty.feed_pty(data)\n        self._pty.feed_pty(data)\n")  # the right place, twice
    twice = rules_py.call_sites(tmp_path, pending={"feed_pty@ade/usecases/terminal.py::Terminal.send_input": "stage 3"})
    assert any("called 2 times" in v for v in twice) and any("still listed as pending" in v for v in twice), twice


def test_the_apps_own_function_and_the_pinned_sites_pass(tmp_path):
    """A bare name bound by `from ade.… import <function>`, where that module defines the function, is judged in its
    own module (the press `ade.model.driving.touch`); the two sites pinned in `exceptions.py` pass where they
    are pinned; the same names that are not functions, or not pinned, are caught."""
    plant(tmp_path, "ade/model/driving.py", "def touch(d, now, in_terminal):\n    return d\nWRITER = None\n")
    plant(tmp_path, "ade/usecases/x.py", "from ade.model.driving import touch\nX = touch(d, 1.0, True)\n")
    plant(tmp_path, "ade/usecases/terminal.py", "class Terminal:\n    def report(self):\n        self._hub.touch(True)\n"
          "    async def _open(self, pty, line):\n        await pty.open(line.argv, line.cwd, {}, 1, 2)\n")
    assert rules_outside.outside_calls(tmp_path) == []                       # the function and the two pinned sites
    plant(tmp_path, "ade/usecases/y.py", "from ade.model.driving import WRITER\nWRITER.touch()\n")  # not a function
    plant(tmp_path, "ade/usecases/z.py", "from ade.model.driving import nothing\nX = nothing.touch()\n")  # undefined
    assert [v.split(": ")[1] for v in rules_outside.outside_calls(tmp_path)] == [
        "calls ade.model.driving.WRITER.touch", "calls ade.model.driving.nothing.touch"]


def test_a_described_cli_is_named_nowhere_in_the_code(tmp_path):
    """Each of a described CLI's three names is caught in a text of the app and of the page, in any case, as a word of
    its own; its file, a comment, a docstring and a longer word that holds it are not."""
    # Catches: a branch on one CLI by its name, where the difference belongs in the file that describes it.
    plant(tmp_path, "ade/clis/madeup.toml", 'name = "madeup"\nlabel = "Made Up"\nprogram = "mup"\n')  # three names
    plant(tmp_path, "ade/usecases/x.py", '"""Like madeup."""\nA = "mup"  # madeup\nB = "a mupple, a catmup"\nC = "the MADEUP one"\n')
    plant(tmp_path, "ade/web/js/x.js", "// madeup\nconst a = 'Made Up', b = `is ${a} mup`, c = 'mupple';\n")
    assert [v.split(": ")[0] for v in rules_clis.cli_names(tmp_path)] == [
        "ade/usecases/x.py:2", "ade/usecases/x.py:4", "ade/web/js/x.js:2", "ade/web/js/x.js:2"]
    assert rules_clis.cli_names(tmp_path / "ade/web") == []                  # with no file there is no name


def test_the_retired_word_is_found_in_tracked_files_outside_docs_only(tmp_path):
    """The word that left with the optional layer, in any case, in a file git tracks outside `docs/`, is named by
    file and line; a file of `docs/`, a file git does not track and the exempt line of a file are not (the files are
    listed as `tools/check_private.py` lists them, through git)."""
    # Catches: the word left in a public file, a rule that walks the tree (it would read an untracked file), or an
    # exemption that covers a whole file instead of its one line.
    word = rules_outside.RETIRED_WORD                                        # never written whole in this file
    files = {"README.md": f"one\nthe {word.title()} framework\n", "docs/diary/old.md": f"the {word}\n",
             "ade/model/settings.py": f'RETIRED = ("{word}",)\nX = "{word.upper()}"\n'}  # tracked
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)  # an empty repository
    for rel, text in files.items():                                          # each made-up file
        plant(tmp_path, rel, text)                                           # written
    subprocess.run(["git", "-C", str(tmp_path), "add", "--", *files], check=True, capture_output=True)  # tracked
    plant(tmp_path, "untracked.txt", f"{word}\n")                            # on disk, never tracked
    found = rules_outside.retired_word(tmp_path)                             # the rule on the made-up repository
    assert [v.split(": ")[0] for v in found] == ["README.md:2", "ade/model/settings.py:2"], found  # these two only


# The rule on build tags: one made-up repository holds a line of each form in each kind of prose the rule reads,
# and the things that only look like a tag; the rule runs on it once and each case looks for its own file.
FORMS = {                                                                    # form → a made-up line of prose holding it
    "task id": "the drawer, for the pointer (a1b2c3)",
    "design pointer": "the press, as D§9.1 says",
    "review finding": "the socket can close first (review H9)",
    "build stage": "the thin path of stage 7b",
    "letter-named part": "the rows that worker Q added",
    "build date": "chosen on 2031-04-30",
    "build file": "the table of docs/gates.md",
}
KINDS = {                                                                    # kind → (suffix, text around the line, its line)
    "python comment": (".py", "X = 1  # {}\n", 1),
    "docstring": (".py", 'def f():\n    """One line.\n\n    {}\n    """\n', 4),
    "javascript line comment": (".js", "const x = 1;  // {}\n", 1),
    "javascript block comment": (".mjs", "/*\n * {}\n */\nconst y = 2;\n", 2),
    "style sheet comment": (".css", ".a {{ color: var(--fg); }}\n/* {} */\n", 2),
    "page comment": (".html", "<div></div>\n<!-- {} -->\n", 2),
    "configuration comment": (".toml", '[tool]\nname = "x"  # {}\n', 2),
    "markdown line": (".md", "# Title\n\n{}\n", 3),
}
PLANTED = {f"found/{i}_{j}{suffix}": text.format(line)                       # every form in every kind
           for i, line in enumerate(FORMS.values()) for j, (suffix, text, _) in enumerate(KINDS.values())}
NOT_TAGS = {                                                                 # name → (path, text): nothing to report
    "a colour": ("clean/colour.css", ".a { color: var(--fg); }\n/* the accent, #a1b2c3, and #C0FFEE */\n"),
    "a colour in a comment": ("clean/colour.py", "X = 1  # the default ground, #c0ffee\n"),
    "a hexadecimal value in code": ("clean/mask.py", "MASK = 0xa1b2c3  # the low bits\nNAME = 'a1b2c3'  # a name\n"),
    "a made-up id in data": ("clean/rows.json", '{"session": "a1b2c3", "stage": "stage 4"}\n'),
    "an id in a row of data": ("clean/rows.py", "ROWS = [{'id': 'a1b2c3'}]  # one made-up row\n"),
    "a version": ("clean/version.md", "pinned at 6.0.0, with Python 3.14 and a 1.2.3 widget\n"),
    "a measured date": ("clean/measured.py", "X = 41  # measured on 2031-04-30: the slowest of ten\n"),
    "a probe's date": ("clean/probe.js", "const x = 1;  // the probe of 2031-04-30 read 12 rows\n"),
    "a tag in a string": ("clean/string.py", "HELP = 'see stage 4 (review H3, D§5.1)'  # the help text\n"),
    "a tag in a javascript string": ("clean/string.js", "const u = 'http://x/stage 4/a1b2c3';  // the address\n"),
    "a tag in a regular expression": ("clean/regex.js", "const r = /\\/\\* stage 4 a1b2c3/;  // the pattern\n"),
    "a label that is no tag": ("clean/words.py", "X = 1  # MIT/X11; T0 is the start; the `fetch` stage\n"),
    "a decision in the product's sense": ("clean/decided.py", "X = 1  # nothing is decided here; one task at a time\n"),
    "a section of an outside specification": ("clean/spec.py", "X = 1  # the Desktop Entry specification, §6\n"),
    "a listed folder": ("docs/diary/old.md", "stage 4 (review H3, 2031-04-30, a1b2c3)\n"),
    "a listed vendor file": ("ade/web/vendor/x.mjs", "// stage 4, a1b2c3\nexport const x = 1;\n"),
}


@pytest.fixture(scope="module")
def found(tmp_path_factory) -> "list[str]":
    """The rule's violations on the made-up repository, every planted file tracked."""
    root = tmp_path_factory.mktemp("tags")                                   # the repository's root
    files = {**PLANTED, **dict(NOT_TAGS.values())}                           # path → text
    for rel, text in files.items():                                          # each made-up file
        (root / rel).parent.mkdir(parents=True, exist_ok=True)               # its folders
        (root / rel).write_text(text, encoding="utf-8")                      # written
    (root / "untracked.md").write_text("stage 4, a1b2c3\n", encoding="utf-8")  # on disk, never tracked
    subprocess.run(["git", "init", "-q", str(root)], check=True, capture_output=True)  # an empty repository
    subprocess.run(["git", "-C", str(root), "add", "--", *files], check=True, capture_output=True)  # tracked
    return rules_tags.build_tags(root)                                       # the rule, run once


@pytest.mark.parametrize("i, form", list(enumerate(FORMS)))
@pytest.mark.parametrize("j, kind", list(enumerate(KINDS)))
def test_each_form_is_found_in_each_kind(found, i, form, j, kind):
    """The planted line is reported once, on its own line, under its own form and no other."""
    # Catches: a reader that misses a kind of comment, a line counted from the wrong place, a pattern that misses
    # its form or that a second pattern doubles.
    suffix, _, line = KINDS[kind]                                            # where the planted line stands
    rel = f"found/{i}_{j}{suffix}"                                           # its file
    mine = [v for v in found if v.startswith(f"{rel}:")]                     # what the rule said of it
    assert len(mine) == 1 and mine[0].startswith(f"{rel}:{line}: {form} "), mine


@pytest.mark.parametrize("name", sorted(NOT_TAGS))
def test_what_is_not_a_tag_passes(found, name):
    """A colour, a value or a string of code, data, a version, a measured date, a listed file: nothing reported."""
    # Catches: a pattern that reads code or data, or that takes an ordinary word for a tag.
    rel = NOT_TAGS[name][0]                                                  # the planted file
    assert [v for v in found if v.startswith(f"{rel}:")] == []               # no violation in it


def test_an_untracked_file_is_not_read(found):
    """Only files git tracks are read, as the private-details check lists them."""
    # Catches: a rule that walks the folder and would read the build's output or a virtual environment.
    assert not any(v.startswith("untracked.md:") for v in found), found      # never listed, never read


@pytest.mark.parametrize("line, form", [
    ("(17d4ab)", "task id"), ("task 3ead6f", "task id"), ("task 123456", "task id"),
    ("D§5.11", "design pointer"), ("plan §5", "design pointer"), ("the plan's §1", "design pointer"),
    ("the design's 5.6", "design pointer"), ("design 5.4", "design pointer"), ("Q-017", "design pointer"),
    ("the design of 2031-04-30", "design pointer"), ("§5.9 of the design", "design pointer"),
    ("review H1", "review finding"), ("the review's M3", "review finding"), ("H4 of the review", "review finding"),
    ("finding 19", "review finding"), ("as B-M4 said", "review finding"),
    ("stage 4", "build stage"), ("stage 4b", "build stage"), ("Phase 0", "build stage"), ("stages 1 to 3", "build stage"),
    ("task C", "letter-named part"), ("worker F", "letter-named part"), ("decision C3", "letter-named part"),
    ("remark C2", "letter-named part"), ("defects A2 and A3", "letter-named part"),
    ("decided 2031-04-30", "build date"), ("docs/decisions.md", "build file"), ("docs/diary/look.md", "build file"),
    ("Task/ade-build/x.md", "build file"), ("live_a1b2c3.md", "build file"), ("session_a1b2c3.md", "build file"),
    ("corrections_a1b2c3.md", "build file"), ("review_x9.md", "build file"), ("review_a1b2c3_v2.md", "build file"),
])
def test_each_written_form_is_told(line, form):
    """Each written form of a tag is told by its own pattern."""
    # Catches: a form that one of its spellings escapes.
    assert form in [f for f, _ in rules_tags.tags_in(line)], rules_tags.tags_in(line)


@pytest.mark.parametrize("line", ["#a1b2c3", "facade and decade", "0x1a2b3c", "MIT/X11", "T0 and 8a", "version 1.2.3",
                                  "measured on 2031-04-30", "the `fetch` stage", "a task I start", "the design",
                                  "nothing is decided here", "Task", "tasks/x", "a staged file", "the live report",
                                  "a session_id field", "the review_notes.py helper"])
def test_ordinary_words_pass(line):
    """Words that only look like a tag are not one."""
    # Catches: a pattern loose enough to fire on ordinary prose.
    assert rules_tags.tags_in(line) == []                                    # nothing found


def test_a_file_added_with_intent_to_add_is_read(tmp_path):
    """A file added with `git add -N` is in the index with no content yet; the rule reads it as it reads the others."""
    # Catches: a listing that reads the index's content only, so that a new file marked with `git add -N` holds a
    # build tag the guard never sees.
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True, capture_output=True)  # an empty repository
    plant(tmp_path, "kept.md", "a plain line\n")                             # in the index
    subprocess.run(["git", "-C", str(tmp_path), "add", "--", "kept.md"], check=True, capture_output=True)
    plant(tmp_path, "intended.md", "plain\nwritten at stage 4\n")            # a new file with a tag
    subprocess.run(["git", "-C", str(tmp_path), "add", "-N", "--", "intended.md"], check=True, capture_output=True)
    found = rules_tags.build_tags(tmp_path)                                  # the rule on the made-up repository
    assert [v.split(": ")[0] for v in found] == ["intended.md:2"], found     # named at its line, once

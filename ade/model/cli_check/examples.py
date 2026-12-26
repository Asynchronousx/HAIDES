"""A right value for each key of a file that describes a coding CLI (`model/cli_description`), for who wrote another.
Pure. A test reads them all with the app's own reader, each key it knows among them, as the three whole files they make:
of a CLI that lists its sessions itself, of one whose ids are found in a list, of one that tells them.
"""
from __future__ import annotations

from difflib import get_close_matches                                        # a slip in a key's name
from typing import Mapping                                                   # key → its line

from ade.model.cli_description import JSON_LINES, LABEL_MAX                  # a file's ending; characters of a name for
                                                                             # people

NAME_MAX = 32                                                                # characters of a file's name
EXAMPLES: Mapping[str, str] = {                                              # as each stands in the file; a key of a
    # table is named behind it, with a dot
    "name": 'name = "madeup"',
    "label": 'label = "Made up"',
    "program": 'program = "madeup"',
    "versions": 'versions = ["1.0"]',
    "history": "history = false",
    "waits": "waits = true",
    "marks": 'marks = ["MADEUP_SESSION_ID"]',
    "title": 'title = "{name} | {folder}"',
    "sign": 'sign = "M3 11V3l4 5 4-5v8"',
    "place": "place = 9",
    "systems": 'systems = ["linux", "macos", "windows"]',
    "install.page": 'page = "https://madeup.example/install"',
    "install.unix": 'unix = "curl -fsSL https://madeup.example/install.sh | sh"',
    "install.windows": 'windows = "irm https://madeup.example/install.ps1 | iex"',
    "lines.start": "start = []",
    "lines.prompt": 'prompt = ["--prompt={prompt}"]',
    "lines.resume": 'resume = ["--session", "{id}"]',
    "lines.overview": 'overview = ["overview"]',
    "lines.interrupt": 'interrupt = ["\\u001b"]',
    "lines.end_commands": 'end_commands = "/stop"',
    "lines.worktree": 'worktree = ["--worktree"]',
    "id.from": 'from = "list"',
    "id.shape": 'shape = "{hex:8}"',
    "id.list": 'list = ["list"]',
    "id.at": 'at = "sessions"',
    "id.id": 'id = "id"',
    "id.name": 'name = "title"',
    "id.told": 'told = "{hex:8}"',
    "id.folders": 'folders = ["--home"]',
    "id.file.path": f'path = "sessions.{JSON_LINES}"',
    "id.file.id": 'id = "id"',
    "id.file.name": 'name = "title"',
    "server.start": 'start = ["server", "start"]',
    "server.check": 'check = ["server", "status"]',
    "server.running": 'running = "is running"',
    "server.needed": "needed = true",
    "sessions.list": 'list = ["sessions"]',
    "sessions.attach": 'attach = ["attach", "{id}"]',
    "sessions.start": 'start = ["start"]',
    "sessions.prompt": 'prompt = ["start", "--", "{prompt}"]',
    "sessions.stop": 'stop = ["stop", "{id}"]',
    "sessions.delete": 'delete = ["delete", "{id}"]',
    "sessions.output": 'output = ["output", "{id}"]',
    "sessions.at": 'at = "sessions"',
    "sessions.id": 'id = "id"',
    "sessions.state": 'state = "doing.now"',
    "sessions.folder": 'folder = "folder"',
    "sessions.reason": 'reason = "doing.for"',
    "sessions.name": 'name = "title"',
    "sessions.started": 'started = "began"',
    "sessions.updated": 'updated = "changed"',
    "sessions.process": 'process = "pid"',
    "sessions.states": 'states = { busy = "working", waiting = "blocked", finished = "done", ready = "idle" }',
    "sessions.reasons": 'reasons = { approval = "permission", choice = "question", login = "auth" }',
    "answer.file": f'file = "sessions/*/{{id}}.{JSON_LINES}"',
    "answer.list": 'list = ["messages", "{id}", "--last={count}"]',
    "answer.at": 'at = "messages"',
    "answer.entry": 'entry = "id"',
    "answer.began": 'began = { type = "started" }',
    "answer.prompt": 'prompt = { type = "message", "message.role" = "user" }',
    "answer.prompt_text": 'prompt_text = "message.content.text"',
    "answer.words": 'words = { type = "message", "message.role" = "assistant" }',
    "answer.words_text": 'words_text = "message.content.text"',
    "answer.ended": 'ended = { type = ["ended", "finished"], question = false }',
    "answer.ended_text": 'ended_text = "last"',
    "answer.cut": 'cut = { type = "stopped" }',
    "answer.failed": 'failed = { type = "failed" }',
    "answer.part": 'part = "text"',
    "answer.mode": 'mode = "mode"',
    "answer.plain": 'plain = ["default"]',
    "answer.freedom": 'freedom = "approvals"',
    "answer.unasked": 'unasked = ["never"]',
    "answer.approvals": "approvals = true",
    "answer.untold": 'untold = ["plugins/*"]',
    "answer.untold_here": 'untold_here = [".tool/plugins/*"]',
    "models.list": 'list = ["models", "--json"]',
    "models.read": 'read = "json"',
    "models.at": 'at = "models"',
    "models.id": 'id = "slug"',
    "models.name": 'name = "title"',
    "models.efforts": 'efforts = "efforts"',
    "models.only": "only = { hidden = false }",
    "models.model": 'model = ["--model", "{model}"]',
    "models.effort": 'effort = ["--effort", "{effort}"]',
    "models.group": 'group = "provider"',
    "models.thinks": 'thinks = { thinking = "yes" }',
    "models.forgets": "forgets = true",
    "models.before": 'before = ["open", "{id}", "--model", "{model}"]',
    "models.before_effort": 'before_effort = ["open", "{id}", "--model", "{model}", "--effort", "{effort}"]',
    "models.ready": 'ready = ["models", "--json", "{folder}"]',
    "models.variables": 'variables = { MADEUP_WATCH = "0" }',
    "models.setup": 'setup = "madeup login, or models.json in its folder"',
    "models.set.list": 'list = ["config", "--json", "{folder}"]',
    "models.set.file": 'file = "settings.json"',
    "models.set.here": 'here = ".madeup/settings.json"',
    "models.set.model": 'model = "default.model"',
    "models.set.provider": 'provider = "default.provider"',
    "models.set.effort": 'effort = "default.effort"',
    "models.set.agent.agents": 'agents = "agents"',
    "models.set.agent.usual": 'usual = "build"',
    "models.set.agent.default": 'default = "default.agent"',
    "models.set.agent.model": 'model = "model"',
    "models.set.agent.provider": 'provider = "provider"',
    "models.set.agent.effort": 'effort = "effort"',
    "account.variable": 'variable = "MADEUP_HOME"',
    "account.folder": 'folder = ".madeup"',
    "account.login": 'login = ["login"]',
    "account.status": 'status = ["login", "status"]',
    "account.logout": 'logout = ["logout"]',
    "account.logout_asks": "logout_asks = true",
    "account.login_adds": "login_adds = true",
    "account.choose": 'choose = ["logins", "choose"]',
    "carry.file": f'file = "sessions/{{id}}.{JSON_LINES}"',
    "carry.line": 'line = ["--fork", "{file}"]',
}
SHORT: Mapping[str, str] = {                                                 # the least that a table can hold
    "lines": "start = []",
    "id": 'from = "report"',
    "id.file": f'path = "sessions.{JSON_LINES}"\nid = "id"\nname = "title"',
    "server": 'start = ["server", "start"]\ncheck = ["server", "status"]\nrunning = "is running"',
    "sessions": 'list = ["sessions"]\nattach = ["attach", "{id}"]\nid = "id"\nstate = "state"\nfolder = "folder"',
    "answer": f'file = "{{id}}.{JSON_LINES}"\nprompt = {{ type = "user" }}\nprompt_text = "text"\n'
              'ended = { type = "ended" }\nended_text = "last"',
    "models": 'list = ["models"]\nread = "lines"\nmodel = ["--model", "{model}"]',
    "models.set": 'file = "settings.json"\nmodel = "model"',
    "models.set.agent": 'agents = "agents"\nusual = "build"\nmodel = "model"',
    "install": 'page = "https://madeup.example/install"',
    "account": 'login = ["login"]\nstatus = ["login", "status"]',
    "carry": f'file = "sessions/{{id}}.{JSON_LINES}"\nline = ["--fork", "{{file}}"]',
}
WITH: Mapping[str, str] = {                                                  # what a key is worth nothing without
    "lines.resume": f"\n[id]\n{SHORT['id']}",
    "lines.end_commands": "\n".join((EXAMPLES["lines.interrupt"], EXAMPLES["lines.resume"], f"\n[id]\n{SHORT['id']}")),
    "sessions.reasons": EXAMPLES["sessions.reason"],
    "answer.words": EXAMPLES["answer.words_text"],
    "answer.plain": EXAMPLES["answer.mode"],
    "answer.unasked": EXAMPLES["answer.freedom"],
    "id.at": "\n".join((EXAMPLES["id.id"], EXAMPLES["id.name"])),
    "id.id": EXAMPLES["id.name"],
    "id.name": EXAMPLES["id.id"],
    "models.effort": EXAMPLES["models.efforts"],
    "models.thinks": 'read = "table"\nefforts = ["low", "high"]',
    "models.before": '\n[id]\nfrom = "ours"\nshape = "{hex:8}"',
    "models.forgets": EXAMPLES["models.model"],
    "models.before_effort": EXAMPLES["models.before"],
    "models.ready": EXAMPLES["models.before"],
    "models.set.here": EXAMPLES["models.set.file"],
}


def right(key: str) -> str:
    """How the key is written right, with its table's name above it, for the key of a `DescriptionError`: of a key that
    no file has, the one that was probably meant; of no key at all, the smallest file there is."""
    known = key if not key or key in EXAMPLES or key in SHORT else meant(key)
    if not known:                                                            # the text is no TOML at all
        return smallest("madeup")
    if known in SHORT:                                                       # a table that is missing, or is none
        return f"[{known}]\n{SHORT[known]}"
    table = known.rpartition(".")[0]                                         # none for a key at the top
    return "\n".join(filter(None, (table and f"[{table}]", EXAMPLES[known], WITH.get(known))))


def meant(key: str) -> str:
    """The key a wrong one was probably meant to be: the nearest of its own table, else of the whole file; the table
    itself, or `lines`, when none is near."""
    table, _, name = key.rpartition(".")
    for among in ([one for one in (*SHORT, *EXAMPLES) if one.rpartition(".")[0] == table], (*SHORT, *EXAMPLES)):
        ends = {one.rpartition(".")[2]: one for one in reversed(among)}      # by their own name; the first of two stays
        near = get_close_matches(name, ends, 1)
        if near:
            return ends[near[0]]
    return table if table in SHORT else "lines"                              # nothing like it is in the file


def inline(table: str) -> str:
    """The least that a table can hold, in one line of a sentence."""
    return f"[{table}] " + ", ".join(SHORT[table].splitlines())


def smallest(program: str) -> str:
    """The smallest file that describes a program: HAIDES then starts it, and shows it as open."""
    return (f'name = "{named(program)}"\nlabel = "{program[:LABEL_MAX]}"\nprogram = "{program}"\nversions = []\n\n'
            f'[lines]\nstart = []')


def named(program: str) -> str:
    """The name of a program's file, without its suffix, and so the name in it."""
    kept = "".join(one if one.isascii() and one.isalnum() else "-" for one in program.lower())
    return kept.strip("-")[:NAME_MAX].rstrip("-") or "cli"                   # small letters, digits and dashes alone

#!/usr/bin/env python3
"""A made-up coding CLI: for the tests, which run it as a program in a real terminal, and for whoever makes a CLI, as an
example of all that HAIDES can show of one (`docs/your-cli.md`). Two files beside it describe it: `madeup.toml` as one
that says in its terminal what it does, `madeup-lists.toml` as one that lists its sessions itself. It keeps them in a
server of its own. There is no model behind it: what is typed in it decides what happens, so a test leads each step.

    madeup [--tells] [--names] [--window] [--model ID] [--session ID] [--prompt=TEXT]     a view
    madeup overview [--tells] [--names] [--window]                     a view of no session, until one is picked
    madeup server start|status|stop                                    its server; `status` always exits with 0
    madeup list                                                        `<id>  <state>  <title>` of each session
    madeup sessions                                                    all it knows of each session, as one JSON answer
    madeup start [--model ID] [-- TEXT]                                one that works without a view; prints its id
    madeup attach|output|stop|delete ID                                a view; its last words; it ends; and is forgotten
    madeup models                                                      `<id>  <name>` of each model
    madeup login [status]                                              signs in; whether somebody is: exits with 0 or 1
    madeup report ID                                                   tells its terminal how to resume that session

With `--tells` it tells its terminal how to resume, with `--names` its session's id beside its state, with `--window`
its session's name in the title of the window. From its first answer on a session has a line in its `sessions.jsonl`.

A line typed in it: `work [seconds]`, `steps`, `permission`, `question`, `auth` (it waits: `y` lets it go on; with
seconds it works so long before), `idle`, `error`, `bg` (a program that runs on), `silent` (it takes back all it said),
`new` and `go ID` (this view goes on to another session), `runs ID` (a command of its own, which signs a report of that
session with the token it was handed), `exit`; any other text is answered at once. `MADEUP_HOME` is its folder
(`~/.madeup`), `MADEUP_LOG` a file that gets a JSON line for each thing that happened to it, `MADEUP_LAG_S` how long the
list goes without a title, `MADEUP_LINGERS_S` how long a view lives on after its window was closed, `MADEUP_SHARES` that
its views in one folder open one file as they start, `MADEUP_FAILS` the code it fails with, `MADEUP_LACKS` what it does
not do: `states`, `screen` (drawn again when the size changes), `server` (which ends with the window that is closed),
`attach` (one that was stopped). Without a server a session lives in the view and ends with it, and does not say so.

Escape cuts its turn short, also while it waits; with `MADEUP_PRESSES` it takes that many, each in a write of its own,
and with 0 there is no such key. `command SECONDS FILE` is a turn whose command makes that file at its end: cut short,
it ends the command too; one that is started as `leaves SECONDS FILE` goes on, until `/stop` is typed at rest. `then
LINE`, typed while it works, is its next turn as soon as this one is cut short.
"""
import asyncio                                                               # the server, the view
import base64                                                                # the free texts of the protocols
import hashlib                                                               # the checksum of a resume report
import json                                                                  # between view and server; the log
import os                                                                    # its folder, its terminal
import re                                                                    # the answers it waits for
import signal                                                                # the size changed
import subprocess                                                            # its server, a program that runs on
import sys                                                                   # its words
import time                                                                  # the instant of a report
import tty                                                                   # keys as they come
from pathlib import Path                                                     # its folder

HOME = Path(os.environ.get("MADEUP_HOME") or Path.home() / ".madeup")        # an account's
SOCKET, PID = HOME / "madeup.sock", HOME / "madeup.pid"                      # its server's
SIGNED = HOME / "signed-in"                                                  # there: somebody is
WAIT_S = float(os.environ.get("MADEUP_WAIT_S", "0.25"))                      # for the answers, as Codex waits
ANSWERS = re.compile(rb"(?P<status>\x1b\]7501;\?:[^\x07\x1b]*(?:\x07|\x1b\\))|(?P<device>\x1b\[\?62;22c)")
MODES = b"\x1b[?1049h\x1b[?2004h\x1b[?1003h\x1b[?1006h"                      # its screen, the paste, the mouse
WAITS = ("permission", "question", "auth")                                   # what it can wait for
PRESSES = int(os.environ.get("MADEUP_PRESSES", "1"))                         # of Escape, to cut a turn short
LAG_S = float(os.environ.get("MADEUP_LAG_S", "0"))                           # the list has a title so much later
LINGERS_S = float(os.environ.get("MADEUP_LINGERS_S", "0"))                   # a view outlives its window so long
SHARED = Path(".madeup-open") if os.environ.get("MADEUP_SHARES") else None   # one view at a time may open it
LACKS = os.environ.get("MADEUP_LACKS", "").split()                           # what a test has switched off
MODELS = (("small", "Small, and quick"), ("large", "Large"))                 # made up as well
WORDS = {"working": "busy", "blocked": "waiting", "permission": "approval", "question": "choice", "auth": "login"}


def note(**facts) -> None:
    """One thing that happened, for the test."""
    if os.environ.get("MADEUP_LOG"):                                         # asked for
        with open(os.environ["MADEUP_LOG"], "a", encoding="utf-8") as log:   # each line whole
            log.write(json.dumps({"pid": os.getpid(), "at": time.monotonic(), **facts}) + "\n")


def b64(text: str) -> str:
    """A free text as the protocols carry it."""
    return base64.b64encode(text.encode()).decode()


def resumes(id: str) -> bytes:
    """How a session is resumed, as a terminal is told, signed with its token; empty for one that gave none."""
    token = os.environ.get("OSC7577_TOKEN")
    if not token:
        return b""
    argv = ",".join(b64(one) for one in (sys.argv[0], "--tells", "--session", id))
    body = f"pid={os.getpid()}:time={int(time.time())}:argv={argv}:cwd={b64(os.getcwd())}"
    return f"\x1b]7577;{body}:mac={hashlib.sha256(f'{body}:{token}'.encode()).hexdigest()}\x1b\\".encode()


class Session:
    """One session: what it does, what was said, who shows it."""

    def __init__(self, id: str, folder: str):
        """New, at rest."""
        self.id, self.state, self.kind, self.title, self.said = id, "idle", None, "", []
        self.folder, self.began, self.changed = folder, int(time.time()), int(time.time())  # its state, when last
        self.titled, self.kept = 0.0, False                                  # when it got its title; it is in the file
        self.turn: "asyncio.Task | None" = None                              # what is going on
        self.next: "list[str]" = []                                          # lines for when it is cut short
        self.commands: "dict[subprocess.Popen, bool]" = {}                   # → whether it goes on without its turn
        self.views: "set[asyncio.StreamWriter]" = set()                      # each is told of every change

    def put(self, state: str, kind: "str | None" = None) -> None:
        """Another state, told to every view."""
        self.changed = self.changed if state == self.state else int(time.time())
        self.state, self.kind = state, kind
        if self.title and not self.kept and state in ("blocked", "done"):    # its first answer is there
            self.kept = True
            with open(HOME / "sessions.jsonl", "a", encoding="utf-8") as file:
                file.write(json.dumps({"id": self.id, "called": self.title}) + "\n")
        for view in list(self.views):                                        # those that are there
            view.write(json.dumps({"id": self.id, "state": state, "kind": kind, "title": self.title,
                                   "said": self.said[-5:]}).encode() + b"\n")

    async def told(self, text: str) -> None:
        """A line a person typed: what it says is what happens."""
        if not self.title:                                                   # as the real ones name a session
            self.title, self.titled = text, time.monotonic()
        verb, _, rest = text.partition(" ")
        if verb == "work":                                                   # busy for so long
            self.put("working")
            await asyncio.sleep(float(rest or 0.2))
            self.said.append("worked")
            self.put("done")
        elif verb == "steps":                                                # at rest for an instant in the middle
            for state, seconds in (("working", 0.1), ("idle", 0.1), ("working", 0.1), ("done", 0)):
                self.put(state)
                await asyncio.sleep(seconds)
        elif verb in ("command", "leaves"):                                  # a program that has something to do
            seconds, _, file = rest.partition(" ")
            child = subprocess.Popen(["sh", "-c", f"sleep {seconds}; echo made > '{file}'"], start_new_session=True)
            self.commands[child] = verb == "leaves"
            note(command=child.pid)
            self.put("working")
            while child.poll() is None:                                      # to its end
                await asyncio.sleep(0.01)
            self.put("done")
        elif verb == "bg":                                                   # a program that runs on in the server
            note(background=subprocess.Popen(["sleep", "300"], stdin=-3, stdout=-3, stderr=-3).pid)
            self.put("done")
        elif verb in WAITS:                                                  # it needs the person
            if rest:                                                         # after it has worked for so long
                self.put("working")
                await asyncio.sleep(float(rest))
            self.put("blocked", verb)
        elif verb in ("idle", "error", "clear"):                             # as asked
            self.put(verb)
        else:                                                                # an answer at once
            self.said.append(f"you said {text}")
            self.put("done")

    def cut(self) -> None:
        """Its turn ends here, at work or while it waits; a line that was kept for this begins the next one."""
        note(cut=self.state, session=self.id)
        if self.state not in ("working", "blocked"):                         # at rest: nothing to end
            return
        if self.turn is not None:
            self.turn.cancel()
        self.end([one for one, goes_on in self.commands.items() if not goes_on])
        self.put("working")                                                  # as one of the real ones says it
        self.put("idle")
        if self.next:
            self.begin(self.told(self.next.pop(0)))

    def end(self, commands: "list[subprocess.Popen]") -> None:
        """These programs end, with what they have started."""
        for child in commands:
            if child.poll() is None:                                         # its group is its own
                os.killpg(child.pid, signal.SIGKILL)
            child.wait()
            del self.commands[child]

    def begin(self, act) -> None:
        """This goes on by itself, whatever is typed meanwhile."""
        self.turn = asyncio.ensure_future(act)

    def leave(self) -> None:
        """It is stopped: its turn ends, and each view of it."""
        _ = self.turn and self.turn.cancel()
        self.end(list(self.commands))
        self.put("stopped")
        for view in self.views:                                              # it ends when nothing more comes
            view.close()

    def entry(self, words: "dict[str, str]") -> dict:
        """All that is known of it, for a list in these words; its process is the server, until it is stopped."""
        now = "idle" if "states" in LACKS else self.state
        return {"id": self.id, "title": self.title if time.monotonic() - self.titled >= LAG_S else "",
                "doing": {"now": words.get(now, now), "for": words.get(self.kind)}, "folder": self.folder,
                "began": self.began, "changed": self.changed, "pid": None if self.state == "stopped" else os.getpid()}

    async def key(self, key: str) -> None:
        """A key while it waits: `y` lets it go on, anything else does not."""
        note(answered=key, session=self.id)
        if self.state == "blocked":
            self.said.append("allowed" if key == "y" else "refused")
            self.put("working")
            await asyncio.sleep(0.05)
            self.put("done")


def answered(sessions: "dict[str, Session]", ask: str, id: str = "", folder: str = "", text: str = "") -> object:
    """What a line without a view is told; None where there is no such session."""
    if ask in ("list", "sessions"):                                          # the second has words of its own
        return [one.entry(WORDS if ask == "sessions" else {}) for one in sessions.values()]
    if ask == "start":                                                       # it works, whoever looks at it
        one = sessions.setdefault(id := os.urandom(4).hex(), Session(id, folder))
        return id if not text else one.begin(one.told(text)) or id
    one = sessions.get(id)
    if one is None or ask in LACKS and one.state == "stopped":
        return None
    if ask in ("stop", "delete"):                                            # both end it
        (sessions.pop if ask == "delete" else sessions.get)(id).leave()
    return "\n".join((one.title, *one.said))                                 # its first prompt, and the last it said


async def serve(path: Path) -> asyncio.Server:
    """The sessions, behind a socket: each view is told of its session, and types into it."""
    sessions: "dict[str, Session]" = {}                                      # they end with this process

    async def view(reader, writer):
        """One view, or one question of a line."""
        session = None
        while line := await reader.readline():                               # until it goes
            asked = json.loads(line)
            if "ask" in asked:                                               # one of its lines, and it goes
                writer.write(json.dumps(answered(sessions, **asked)).encode() + b"\n")
            elif "open" in asked:                                            # one of them, or a new one
                if session is not None:                                      # it was in another one
                    session.views.discard(writer)
                id = asked["open"] or os.urandom(4).hex()                    # its own, when none is given
                session = sessions.setdefault(id, Session(id, asked["folder"]))
                session.views.add(writer)
                session.put("idle" if session.state == "stopped" else session.state, session.kind)  # as it is now
            elif "cut" in asked:                                             # Escape, as often as it takes
                session.cut()
            elif asked.get("prompt") == "/stop":                             # a word of its own, at rest
                session.end(list(session.commands))
                note(stopped=session.id)
            elif asked.get("prompt", "").startswith("then "):                # kept for later
                session.next.append(asked["prompt"][5:])
            else:                                                            # typed: it goes on by itself
                session.begin(session.told(asked["prompt"]) if "prompt" in asked else session.key(asked["key"]))
        if session is not None:                                              # the view went, the session stays
            session.views.discard(writer)
            if "server" in LACKS:                                            # as one that belongs to its window
                os._exit(0)
        writer.close()
    return await asyncio.start_unix_server(view, path)


class View:
    """The view of one session in a terminal."""

    def __init__(self, id: "str | None", prompt: "str | None", words: "list[str]", model: str = ""):
        """Not drawn yet. An id of None: no session until one is picked. `words`: its own line."""
        self.id, self.prompt, self.model = id, prompt, model                 # what it shows, and sends first
        self.tells, self.names, self.window = (one in words for one in ("--tells", "--names", "--window"))
        self.now, self.line, self.pasting = None, "", False                  # its session, what is typed in it
        self.drawn = None                                                    # the size it drew last
        self.speaks, self.told_id = False, None                              # its terminal takes reports; whose it told
        self.holds = SHARED is not None                                      # the file that others wait for
        self.presses = 0                                                     # of Escape, since the last turn it cut
        self.early, self.got = asyncio.Event(), b""                          # the wait for the answers

    def out(self, data: bytes) -> None:
        """Written at once, whole."""
        os.write(1, data)

    async def run(self) -> None:
        """Ask, wait, draw, then do as it is told until it is closed."""
        tty.setraw(0)
        loop = asyncio.get_running_loop()
        loop.add_reader(0, self.typed)
        began = time.monotonic()
        self.out(b"\x1b]7501;")                                              # its two questions, cut in the middle
        await asyncio.sleep(0.02)
        self.out(b"?\x07\x1b[c")
        await asyncio.wait([asyncio.ensure_future(self.early.wait())], timeout=WAIT_S)  # both, or the time is over
        found = [one.lastgroup for one in ANSWERS.finditer(self.got)]        # in the order they came
        self.speaks, self.early = found[:1] == ["status"] and "states" not in LACKS, None  # from here all is typed
        note(answers=found, ms=round((time.monotonic() - began) * 1000), rest=ANSWERS.sub(b"", self.got).decode())
        self.out(MODES)
        if "screen" not in LACKS:                                            # a page that comes back sees this one
            loop.add_signal_handler(signal.SIGWINCH, self.draw)
        if LINGERS_S:                                                        # it is told that its window is closed
            loop.add_signal_handler(signal.SIGHUP, self.lingers)
        await self.follow()

    async def follow(self) -> None:
        """Its session's news, from the server or from itself."""
        path = SOCKET
        try:
            reader, self.to = await asyncio.open_unix_connection(path)
        except OSError:                                                      # none runs: a session of its own
            note(alone=True)
            path = Path(f"/tmp/madeup-{os.getpid()}.sock")
            self.own = await serve(path)
            reader, self.to = await asyncio.open_unix_connection(path)
            path.unlink()
        if self.id is None:                                                  # an overview says only that it rests
            self.out(b"\x1b]7501;state=idle:app=madeup\x1b\\" if self.speaks else b"")
            self.draw()
        else:
            self.send(open=self.id, folder=os.getcwd())
        while line := await reader.readline():                               # until the server goes
            self.now = json.loads(line)
            self.told()
            self.draw()
            if self.prompt is not None:                                      # its first prompt, once it is there
                self.send(prompt=self.prompt)
                self.prompt = None
        note(server="gone")

    def send(self, **what) -> None:
        """To the server."""
        self.to.write(json.dumps(what).encode() + b"\n")

    def told(self) -> None:
        """What it says to its terminal: what it does, and once how to resume it."""
        if self.holds:                                                       # it has read the shared file
            self.holds = SHARED.rmdir()
        if self.window and self.now["title"]:                                # before what it does, as the real ones
            self.out(f"\x1b]2;{self.now['title']} | {Path.cwd().name}\x07".encode())
        if self.speaks:                                                      # the terminal asked for it
            kind = f":kind={self.now['kind']}" if self.now["kind"] else ""
            title = f":title={b64(self.now['title'])}" if self.now["title"] else ""
            said = f"state={self.now['state']}{kind}:app=madeup{title}"
            self.out(f"\x1b]7501;{said if self.now['state'] != 'clear' else 'state=clear'}\x1b\\".encode())
            if self.names:                                                   # once more, by its name, while it works
                busy = self.now["state"] in ("working", "blocked")
                self.out(f"\x1b]7501;id={self.now['id']}:{said if busy else 'state=clear'}\x1b\\".encode())
        if self.tells and self.now["title"] and self.told_id != self.now["id"]:  # from its first message on
            self.told_id = self.now["id"]
            self.out(resumes(self.now["id"]))

    def draw(self) -> None:
        """Its screen: whole when the size is another than it drew last, else only the lines that can change."""
        size = os.get_terminal_size(1)
        whole = size != self.drawn
        note(size=list(size), whole=whole)
        lines = [f"madeup {size.columns}x{size.lines} {self.model}"] if whole else [None]  # only drawn with the rest
        lines += [f"state {self.now['state']}", f"> {self.line}", f"# {self.now['title']}", *self.now["said"]] \
            if self.now else [f"> {self.line}", "`new` opens a session, `go ID` one that is there"]
        self.out(b"\x1b[?2026h" + (b"\x1b[2J" if whole else b"") + b"".join(
            f"\x1b[{row};1H\x1b[K{text}".encode() for row, text in enumerate(lines, 1) if text is not None)
            + b"\x1b[?2026l")
        self.drawn = size

    def lingers(self) -> None:
        """Its window is closed: it has something to put in order first."""
        loop = asyncio.get_running_loop()
        loop.remove_reader(0)                                                # nobody types any more
        self.out = lambda data: None                                         # and nobody looks
        loop.call_later(LINGERS_S, self.leaves)

    @staticmethod
    def leaves() -> None:
        """It has done, and ends by itself."""
        try:
            note(left=True)
        finally:                                                             # also when its folder is gone
            os._exit(0)

    def typed(self) -> None:
        """Keys: the answers first, while it waits for them; then the line, or the answer to its question."""
        try:
            data = os.read(0, 65536)
        except OSError:                                                      # its window is closed: the signal follows
            return
        if not data:                                                         # it is gone, and no signal came (`nohup`)
            return asyncio.get_running_loop().remove_reader(0)               # read again and again otherwise, for ever
        if self.early is not None:                                           # still waiting
            self.got += data
            if ANSWERS.search(self.got) and b"\x1b[?62" in self.got:         # the device came last
                self.early.set()
            return
        note(typed=data.decode("utf-8", "replace"))
        for part in re.split(r"(\x1b\[20[01]~|\r|\x1b\[[0-9;<?]*[A-Za-z])", data.decode("utf-8", "replace")):
            if part in ("\x1b[200~", "\x1b[201~"):                           # the edges of a pasted text
                self.pasting = part == "\x1b[200~"
            elif part == "\r" and not self.pasting:                          # Enter
                self.enter()
            elif part == "\x1b":                                             # Escape, and nothing with it
                self.presses += 1
                if self.presses == PRESSES:
                    self.presses = 0
                    self.send(cut=1)
            elif not part or part.startswith("\x1b"):                        # nothing, or a key it does not know: an
                continue                                                     # arrow, two of Escape in one write
            elif self.now and self.now["state"] == "blocked":                # an answer
                self.send(key=part)
            else:                                                            # text, a pasted line's end too
                self.line += part.replace("\r", "⏎")
        self.draw()

    def enter(self) -> None:
        """The line is sent, or the question answered with nothing."""
        if self.now and self.now["state"] == "blocked":
            return self.send(key="")
        text, self.line = self.line, ""
        note(sent=text)
        if text == "exit":                                                   # it ends by itself
            os._exit(0)
        if text.startswith("runs "):                                         # a command, in a group of its own, told
            own = {**os.environ, "MADEUP_SESSION": self.now["id"]}           # which session it is of
            return note(ran=subprocess.Popen([sys.argv[0], "report", text[5:]], start_new_session=True, env=own).pid)
        if text == "new" or text.startswith("go "):                          # on to another session
            return self.send(open=text[3:], folder=os.getcwd())              # without an id, a new one
        self.send(prompt="clear" if text == "silent" else text)


def server(verb: str) -> "int | str":
    """Its server started, asked or stopped, as `main` answers. A second start says that one runs."""
    try:
        pid = int(PID.read_text())
        os.kill(pid, 0)                                                      # whether it is there
    except (OSError, ValueError):
        pid = 0
    if verb == "status":
        print("server is running" if pid else "server is stopped")           # exit 0 both times, as the real ones
    elif verb == "stop" and pid:
        os.kill(pid, signal.SIGTERM)
    elif verb == "start" and not pid:
        SOCKET.unlink(missing_ok=True)
        child = subprocess.Popen([sys.executable, "-I", __file__, "server", "run"], stdin=-3, stdout=-3, stderr=-3,
                                 start_new_session=True)                     # apart from whoever asked
        while child.poll() is None:                                          # until it answers, or has ended
            if SOCKET.exists():
                return print("started") or 0
            time.sleep(0.02)
        return "the server did not start"                                    # its folder's name is too long, perhaps
    return 0


async def run_server() -> None:
    """The server itself."""
    async with await serve(SOCKET) as running:
        PID.write_text(str(os.getpid()), encoding="utf-8")
        note(server="runs", names=sorted(os.environ))
        await running.serve_forever()


async def ask(what: str, **more: str) -> object:
    """One question to its server, and the answer; None when none runs."""
    try:
        reader, writer = await asyncio.open_unix_connection(SOCKET)
    except OSError:
        return None
    writer.write(json.dumps({"ask": what, "folder": os.getcwd(), **more}).encode() + b"\n")
    return json.loads(await reader.readline())


def login(words: "list[str]") -> int:
    """Somebody signed in, with nothing but a mark in its folder; or, with `status`, whether somebody is."""
    if words != ["status"]:
        SIGNED.touch()
    print("signed in" if SIGNED.exists() else "nobody is signed in")
    return 0 if SIGNED.exists() else 1                                       # what a status line answers with


def main(words: "list[str]") -> "int | str | None":
    """What it was started as: its code, or what went wrong."""
    HOME.mkdir(parents=True, exist_ok=True)                                  # it is there from its first line on
    if os.environ.get("MADEUP_FAILS") and words[:2] != ["server", "status"]:  # as one that nobody has signed in to
        return print("nobody is signed in; run `madeup login`", file=sys.stderr) or int(os.environ["MADEUP_FAILS"])
    if words[:1] in (["attach"], ["stop"], ["delete"], ["output"]):          # on one that is there
        last = asyncio.run(ask(words[0], id=words[1]))
        if last is None:
            return f"there is no session {words[1]}"                         # an error, and the code 1
        if words[0] != "attach":
            return print(last)                                               # done: the code 0
        words = ["--session", words[1]]                                      # a view, from here on
    if words[:1] == ["server"]:                                              # `run` is its own, for its start
        return asyncio.run(run_server()) if words[1] == "run" else server(words[1])
    elif words[:1] == ["list"]:
        for one in asyncio.run(ask("list")):
            print(f"{one['id']}  {one['doing']['now']:<8}  {one['title'] or '(untitled)'}")
    elif words[:1] == ["sessions"]:                                          # none, while no server runs
        print(json.dumps({"sessions": asyncio.run(ask("sessions")) or []}))
    elif words[:1] == ["start"]:                                             # its prompt follows a `--`
        return server("start") or print(asyncio.run(ask("start", text=" ".join(words).partition("-- ")[2])))
    elif words[:1] == ["models"]:                                            # a line each, its name in a column
        print(*(f"{id}  {name}" for id, name in MODELS), sep="\n")
    elif words[:1] == ["login"]:
        return login(words[1:])
    elif words[:1] == ["report"]:
        os.write(1, resumes(words[1]))                                       # on the terminal it was started from
        note(reported=words[1])
        time.sleep(1)                                                        # it is there while its word is read
    else:
        try:
            _ = SHARED and SHARED.mkdir()                                    # as a database that one may open
        except FileExistsError:
            return "database is locked"
        prompt = next((word.partition("=")[2] for word in words if word.startswith("--prompt=")), None)
        id = words[words.index("--session") + 1] if "--session" in words else None if "overview" in words else ""
        model = words[words.index("--model") + 1] if "--model" in words else ""
        note(view=id, names=sorted(os.environ), argv=words)
        asyncio.run(View(id, prompt, words, model).run())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

"""A made-up Claude Code for a real machine, run as `claude.exe` (`programs.program`) or by a line of shell: the few
commands the app uses, with the words, the codes and the order that were seen on a real PC on 21 and 22 December 2026.
Its sessions stand in one file beside this script, or in the folder of `CLAUDE_CONFIG_DIR`; what was said in one stands
in that account's `projects/<folder>/<id>.jsonl`, and by its id a conversation is found there alone. Its background
service is a process of its own that leaves when no session runs. A line typed in a session and ended with Enter is
answered, and stays; so is a pasted text. Where one types, and that a turn is over, stands there as the real one of
24 December 2026 has it (`ade/model/claude/input_line.py`, `turns.py`): an order of a session that leads is typed by both.

It proves how the app deals with these answers, never what Claude Code does.
"""
import json                                                                  # its list
import os                                                                    # where it runs; the file's lock
import re                                                                    # the marks around a pasted text
import subprocess                                                            # its service
import sys                                                                   # its words
import threading                                                             # keys are read beside the drawing
import time                                                                  # everything here is a matter of time
from pathlib import Path                                                     # the one file

ACCOUNT = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")  # whose conversations it finds
HERE = ACCOUNT if "CLAUDE_CONFIG_DIR" in os.environ else Path(__file__).resolve().parent  # its sessions: one folder per check
FILE, LOCK = HERE / "sessions.json", HERE / "sessions.lock"                  # all it knows; one writer at a time
REST = "-3a23-4b60-9079-4a85a5041cf6"                                        # of a conversation's id, after its session's
UNTRUSTED = "Workspace not trusted. Run `claude` in {folder} once and accept the trust prompt, then retry."  # its words
PASTES = re.compile("\x1b\\[20[01]~")                                       # before a pasted text, and after it
KICKED = "Session opened in another window"                                  # what an attach says that was pushed out
if os.name == "nt":                                                          # the third system
    import msvcrt                                                            # its locks
    APART = {"creationflags": 0x08000000 | 0x00000200}                       # a service has no window, and no Ctrl+C
    LOCKED = lambda file: msvcrt.locking(file, msvcrt.LK_NBLCK, 1)           # mine, or an `OSError`
    FREE = lambda file: msvcrt.locking(file, msvcrt.LK_UNLCK, 1)             # the next one's
else:                                                                        # the other two
    import fcntl                                                             # theirs
    import tty                                                               # a terminal's keys, one by one
    APART = {"start_new_session": True}                                      # a service has no terminal
    LOCKED = lambda file: fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)   # mine, or an `OSError`
    FREE = lambda file: fcntl.flock(file, fcntl.LOCK_UN)                     # the next one's


class Known:
    """What it knows, held by one process at a time: `with Known() as known:` reads, then writes it back. An attach is
    ended at any moment, also in here: the lock is the system's, which lets go of it then, and the file is never half
    written."""

    def __enter__(self) -> dict:
        """The sessions by id, and the service's pid."""
        self.lock = os.open(LOCK, os.O_CREAT | os.O_RDWR)                    # nobody's yet
        while True:                                                          # until it is this one's turn
            try:
                LOCKED(self.lock)                                            # mine, as long as this process is
                break                                                        # go on
            except OSError:                                                  # another one's
                time.sleep(0.01)                                             # a little later
        empty = {"service": 0, "rows": {}, "newest": {}}                     # nothing known yet
        self.known = json.loads(FILE.read_text("utf-8")) if FILE.exists() else empty  # as it was left
        return self.known                                                    # to be read or changed

    def __exit__(self, *_) -> None:
        """Written back, and the next one's turn."""
        new = FILE.with_suffix(".new")                                       # beside it
        new.write_text(json.dumps(self.known), "utf-8"), moved(new)          # whole, or as it was
        FREE(self.lock), os.close(self.lock)                                 # free


def moved(new: Path) -> None:
    """`new` over the file; a little later when a guard of the machine looks at it."""
    for _ in range(100):                                                     # a second
        try:
            return os.replace(new, FILE)                                     # done
        except PermissionError:                                              # held for a moment
            time.sleep(0.01)                                                 # it will be let go
    os.replace(new, FILE)                                                    # or its error is the answer


def say(text: str) -> None:
    """Write `text` at once, as it is."""
    sys.stdout.buffer.write(text.encode()), sys.stdout.buffer.flush()        # no line end is added


def serving(known: dict) -> bool:
    """Whether the service runs; started when it does not. True when it had to be started."""
    if known["service"]:                                                     # it says in the file when it leaves
        return False                                                         # there
    line = [sys.executable, "-X", "utf8", __file__, "service"]               # this file again
    known["service"] = subprocess.Popen(line, cwd=HERE, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                        stderr=subprocess.DEVNULL, **APART).pid  # nobody waits for it
    return True                                                              # just now


def service() -> int:
    """The service: a session's first answer takes half a second; it leaves when no session runs."""
    while True:                                                              # until then
        time.sleep(0.5)                                                      # its turn
        with Known() as known:                                               # everything
            for row in known["rows"].values():                               # each session
                if row.get("pid") and row["state"] == "working":             # it was asked something
                    row.update(state="done", status="idle", name="Hello")    # it answered
            if not any(row.get("pid") for row in known["rows"].values()):    # none runs
                known["service"] = 0                                         # said
                return 0                                                     # gone


def background(words: "list[str]") -> int:
    """`claude --bg … [--] <prompt>`: a new session in this folder."""
    if words[:1] == ["--resume"]:                                            # one that there is
        return goes_on(words[1], words[2:])
    folder = os.getcwd()                                                     # where it was started
    if "untrusted" in folder:                                                # the person never said yes to it
        print(UNTRUSTED.format(folder=folder), file=sys.stderr)              # there alone
        return 1                                                             # nothing was started
    with Known() as known:                                                   # everything
        if serving(known):                                                   # it had to be started
            print("Starting background service\u2026", file=sys.stderr)      # said there too
        name = f"{int(time.time() * 1000) & 0xFFFFFFFF:08x}"                 # eight characters
        known["rows"][name] = {"id": name, "cwd": folder, "kind": "background", "startedAt": int(time.time() * 1000),
                               "sessionId": f"{name}{REST}", "name": words[-1] if words else "",
                               "state": "working", "pid": known["service"], "status": "busy"}  # as the real list has it
    if words:
        added(f"{name}{REST}", words[-1], "hello")                           # its first answer
    kept(name, words[:-2] if words[-2:-1] == ["--"] else words[:-1])         # what it is woken with
    print(f"backgrounded \u00b7 {name}")                                     # what the app reads
    return 0                                                                 # it goes on without this program


def goes_on(talk: str, options: "list[str]") -> int:
    """`claude --bg --resume <id>`: the conversation itself, in a new row or in the one that rests; the real one starts a
    copy for a row that runs, or for an option beside one that rests: this one says so and starts nothing."""
    if text(talk) is None:
        print(f"No conversation found with session ID: {talk}", file=sys.stderr)  # its words
        return 1
    with Known() as known:
        row = known["rows"].get(name := talk[:8])                            # of it here, or none
        if row and (row.get("pid") or options):
            print("the real one would start a copy", file=sys.stderr)
            return 1
        serving(known)                                                       # there, or started
        row or kept(name, options)                                           # a new row, with these
        row = known["rows"].setdefault(name, {"id": name, "cwd": os.getcwd(), "kind": "background", "sessionId": talk,
                                              "startedAt": int(time.time() * 1000), "name": "Hello"})
        row.update(state="done", status="idle", pid=known["service"])        # at rest, and running
    print(f"backgrounded \u00b7 {name} (idle \u2014 send a prompt to start)")
    return 0


def kept(name: str, options: "list[str]") -> None:
    """The options of a session, in the file where the real one keeps them."""
    file, talk = ACCOUNT / "jobs" / name / "state.json", f"{name}{REST}"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(json.dumps({"respawnFlags": options, "resumeSessionId": talk, "linkScanPath": f"{talk}.jsonl"}), "utf-8")


def text(talk: str) -> "Path | None":
    """Where this account has a conversation, under whichever folder's name."""
    return next(iter(ACCOUNT.glob(f"projects/*/{talk}.jsonl")), None)


def added(talk: str, line: str, answer: str) -> None:
    """A line and its answer at the end of a conversation, whose file begins with the first."""
    folder = "".join(one if one.isalnum() else "-" for one in os.getcwd())   # as the real one names it
    file = text(talk) or ACCOUNT / "projects" / folder / f"{talk}.jsonl"
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file, "a", encoding="utf-8", newline="\n") as out:
        for who, said, more, stop in (("user", line, {"origin": {"kind": "human"}}, {}),  # as it writes them
                                      ("assistant", [{"type": "text", "text": answer}], {}, {"stop_reason": "end_turn"})):
            out.write(json.dumps({"type": who, "sessionId": talk, **more, "message": {"role": who, "content": said, **stop}}) + "\n")


def attach(name: str) -> int:
    """`claude attach <id>`: the session drawn here until a key ends it or another one attaches."""
    own = f"{os.getpid()} {time.time()}"                                     # nobody else's mark
    with Known() as known:                                                   # everything
        if name not in known["rows"]:                                        # it was removed
            print(f"No session {name}", file=sys.stderr)                     # said
            return 1                                                         # nothing to show
        begun, row = serving(known), known["rows"][name]                     # the service, there or started
        asleep, row["pid"] = not row.get("pid"), known["service"]            # it is woken
        row.setdefault("status", "idle"), known["newest"].update({name: own})  # the one before leaves
    say("Starting background service\u2026" if begun else "Attaching\u2026"), say("\r\nWaking session\u2026" * asleep)
    time.sleep(0.2)                                                          # the first text is not the chat
    keys: "list[bytes]" = []                                                 # as they come
    raw()                                                                    # a key is read when it is typed
    threading.Thread(target=reads, args=(keys,), daemon=True).start()        # beside the drawing
    say("\x1b]7501;?\x07\x1b[c")                                             # its question, then the terminal's
    heard = answered(keys)                                                   # what was answered before the second one
    say(picture(name))                                                       # the first picture
    if heard:                                                                # the app reads states
        say("\x1b]7501;state=clear\x07\x1b]7501;state=done:app=claude-code\x07")  # as an attach begins
    return shown(name, own, keys)                                            # until it is left


def picture(name: str) -> str:
    """The whole picture of a session, drawn at once: each line said, its answer, the place where one types."""
    with Known() as known:
        talk = known["rows"].get(name, {}).get("sessionId", "")              # none: it was removed
    lines = text(talk).read_text("utf-8").splitlines() if text(talk) else []
    turns = [json.loads(one)["message"]["content"] for one in lines if '"message"' in one]  # a line, its answer, a line
    said = [(line, answer[0]["text"]) for line, answer in zip(turns[::2], turns[1::2])]
    chat = "".join(f"you: {line}\nclaude: {answer}\n" for line, answer in said).replace("\n", "\r\n")
    rule = "\x1b[38;5;244m" + "\u2500" * min(40, os.get_terminal_size().columns - 1) + "\x1b[0m"  # under the line where one types
    return f"\x1b[?2004h\x1b[2J\x1b[H{chat}\u276f\u00a0\r\n{rule}\x1b[A\x1b[3G"  # the cursor back on it; a paste is marked


def told(name: str, line: str) -> None:
    """`line` said in the session `name`: its answer kept beside it, the session at work until the service has it done."""
    with Known() as known:                                                   # everything
        if row := known["rows"].get(name):                                   # still listed
            added(row["sessionId"], line, f"a made-up answer to \u00ab{line}\u00bb")  # kept
            row.update(state="working", status="busy")                       # as the real list has it


def raw() -> None:
    """Every key as it is typed, a sequence of keys as one, nothing drawn by the console."""
    if os.name != "nt":                                                      # the other two systems
        tty.setraw(0)                                                        # one call for all of it
        return                                                               # done
    import ctypes                                                            # that system's calls
    calls = ctypes.windll.kernel32                                           # its console
    calls.SetConsoleMode(calls.GetStdHandle(-10), 0x0200)                    # `ENABLE_VIRTUAL_TERMINAL_INPUT` alone


def reads(keys: "list[bytes]") -> None:
    """All that is typed, until the console is gone; letters as the console has them, not by its old code page."""
    while piece := sys.stdin.buffer.raw.read(4096):                          # waits; UTF-8, whatever the page is
        keys.append(piece)                                                   # for the other thread


def answered(keys: "list[bytes]") -> bool:
    """Whether the first question was answered before the terminal's own was; both waited for at most two seconds."""
    for _ in range(200):                                                     # so long
        typed = b"".join(keys)                                               # so far
        if b"\x1b[?" in typed and typed.rstrip().endswith(b"c"):             # the terminal said what it is
            return b"]7501;?:" in typed.split(b"\x1b[?")[0]                  # and the app had spoken before
        time.sleep(0.01)                                                     # a little later
    return False                                                             # nobody answers


def shown(name: str, own: str, keys: "list[bytes]") -> int:
    """The chat stays, drawn anew at another size, and each key is drawn, a line with its answer; until another attach
    comes, the session is stopped, or Ctrl+C."""
    drawn, size, line = len(keys), os.get_terminal_size(), ""                # what was typed before is no text
    while True:                                                              # until then
        time.sleep(0.05)                                                     # its turn
        if (now := os.get_terminal_size()) != size:                          # the window was made larger or smaller
            size = now                                                       # known
            say(picture(name) + line)                                        # as every program that fills a window does
        for piece in keys[drawn:]:                                           # typed since
            if b"\x03" in piece:                                             # the person leaves
                return 0                                                     # the session goes on
            typed, ends, _rest = PASTES.sub("", piece.decode("utf-8", "replace")).partition("\r")  # a line's end, or not yet
            drawn, line = drawn + 1, line + typed                            # once
            say(typed)                                                       # drawn
            if ends and line.strip():                                        # the person sent it
                told(name, line.strip()), say(picture(name))                 # answered, drawn whole
                line = ""                                                    # the next one
        with Known() as known:                                               # everything
            newest, row = known["newest"].get(name), known["rows"].get(name, {})  # who is here; the session
        if newest != own:                                                    # another one came
            say(f"\x1b]7501;state=clear\x07\x1b[2J\x1b[H{KICKED}\r\n")       # its last words
            return 0                                                         # no failure
        if not row.get("pid"):                                               # it was stopped
            say("\r\nSession stopped\r\n")                                   # said
            return 0                                                         # nothing to show any more


def changed(name: str, how: str) -> int:
    """`claude stop <id>` and `claude rm <id>`."""
    with Known() as known:                                                   # everything
        row = known["rows"].get(name)                                        # that session
        if row is None:                                                      # none
            print(f"No session {name}", file=sys.stderr)                     # said
            return 1                                                         # nothing changed
        row.pop("pid", None), row.pop("status", None)                        # it does not run
        if how == "rm":                                                      # and is not listed any more
            del known["rows"][name]                                          # gone
    return 0                                                                 # done


def main(words: "list[str]") -> int:
    """One command, by its first word."""
    first = words[0] if words else ""                                        # which one
    if first == "--version":                                                 # what the app reads
        print("2.1.354 (Claude Code)")                                       # the version these answers are of
    elif first == "auth":                                                    # `auth status --json`
        print(json.dumps({"loggedIn": True, "configDirectory": str(ACCOUNT)}))  # nobody's name
    elif first == "agents":                                                  # `agents --json --all`
        with Known() as known:                                               # everything
            print(json.dumps(list(known["rows"].values())))                  # as they are
    elif first == "daemon":                                                  # `daemon status`
        with Known() as known:                                               # everything
            print("running" if known["service"] else "not running")          # one of the two
    elif first in ("stop", "rm"):                                            # of one session
        return changed(words[1], first)                                      # its own answer
    elif first == "service":                                                 # its own, never the app's
        return service()                                                     # until no session runs
    elif first == "respawn":                                                 # one that rests, as it was
        with Known() as known:
            talk = known["rows"][words[1]]["sessionId"]                      # let go of before it is asked for again
        return goes_on(talk, [])
    elif first in ("--bg", "attach"):                                        # a new session; one that is there
        return background(words[1:]) if first == "--bg" else attach(words[1])  # its own answer
    else:                                                                    # nothing the app asks for
        print(f"unknown: {first}", file=sys.stderr)                          # said
        return 2                                                             # refused
    return 0                                                                 # answered


if __name__ == "__main__":                                                   # run as `claude.exe`
    sys.exit(main(sys.argv[1:]))                                             # its words

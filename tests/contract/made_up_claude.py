"""A made-up `claude` that keeps one account per folder, for the tests of several accounts: a small Python program of
that name, in a temporary folder that a test puts on the PATH alone, so the real program cannot run.

It reads its account from the folder of `CLAUDE_CONFIG_DIR` (with none set, `.claude` in the home), where `made-up.json`
says all there is: `signed_in`, `who`, `entries` (what `agents` lists), `reads` (another folder it says it reads),
`code` and `sleep` of a list, `version`, `untrusted` (a conversation of another account is refused with no terminal, and
the folder is asked about in one). The lines the app runs do what they do for a person: `--bg` lists one more
session, and with `--fork-session` one that stands in the mode and the effort its line names, else in this account's own
(`stands`: auto, medium), as the real one; `--bg --resume <id>` goes on with the conversation of that id when a text
of it stands in the account's folder: as a new session named by its first eight, or in the row that rests, whose
options stay; a row that runs, or an option for one that rests, makes a copy (2.1.358). Each session has a job file,
as the real one's; `stop`, `respawn` and `rm` change one, `auth login` signs in, `auth logout` out, `attach` prints
its session's id and waits. One that `--fork-session` began has no file of its own (`unsent`) until a test writes one:
once its process has ended, `attach` shows an empty session. A credential in the environment signs in to `the
credential's account` whatever the folder, as the real one's outranks a login. Each run appends a line to its record:
what it was asked, where, and the variables of an account.
"""
import json                                                                  # an account's state; the record
import sys                                                                   # this interpreter, for the first line
from pathlib import Path                                                     # files

from tests.contract.standins import calls                                    # what each run was given

FOLDER = "CLAUDE_CONFIG_DIR"                                                 # whose account a run is
# Each decides before the login of a folder, in this order (https://code.claude.com/docs/en/authentication).
CREDENTIALS = ("CLAUDE_CODE_USE_BEDROCK", "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY", "ANTHROPIC_AUTH_TOKEN",
               "ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_PROFILE")  # providers, tokens, a profile
STATE = "made-up.json"                                                       # an account, in its folder
PROGRAM = """#!{python} -I
import glob, json, os, sys, time
args, env = sys.argv[1:], os.environ
folder = env.get("CLAUDE_CONFIG_DIR") or os.path.join(env["HOME"], ".claude")
place = os.path.join(folder, "made-up.json")
names = ("CLAUDE_CONFIG_DIR", *{credentials!r})
run = {{"argv": args, "cwd": os.getcwd(), "pid": os.getpid(), "env": {{n: env.get(n) for n in names}}}}
with open({record!r}, "a", encoding="utf-8") as f: f.write(json.dumps(run) + "\\n")
state = {{"signed_in": False, "who": None, "entries": []}}
if os.path.exists(place):
    with open(place, encoding="utf-8") as f: state.update(json.load(f))
def keep():
    os.makedirs(folder, exist_ok=True)
    with open(place + ".new", "w", encoding="utf-8") as f: json.dump(state, f)
    os.replace(place + ".new", place)
def job(id, sid, flags):
    place = os.path.join(folder, "jobs", id); os.makedirs(place, exist_ok=True)
    with open(os.path.join(place, "state.json"), "w", encoding="utf-8") as f:
        json.dump({{"resumeSessionId": sid, "linkScanPath": "/projects/-p/" + sid + ".jsonl", "respawnFlags": flags}},
                  f)
def texts(sid): return glob.glob(os.path.join(folder, "projects", "*", sid + ".jsonl"))
def options():
    return [w for n in ("--permission-mode", "--model", "--effort") if n in args for w in (n, args[args.index(n) + 1])]
def mine(id): return next((e for e in state["entries"] if e.get("id") == id), None)
if args == ["--version"]:
    print(state.get("version", "2.1.332 (Claude Code)"))
elif args == ["auth", "status", "--json"]:
    key = next((n for n in {credentials!r} if env.get(n)), None)
    named = state["who"] or "made-up@example.invalid"
    who = "the credential's account" if key else named if state["signed_in"] else None
    said = {{"loggedIn": bool(who), "authMethod": "claude.ai" if who else "none", "apiProvider": "firstParty",
            "configDirectory": state.get("reads", folder)}}
    print(json.dumps({{**said, "email": who}} if who else said)); sys.exit(0 if who else 1)
elif args == ["auth", "login"]:
    state.update(signed_in=True); keep(); print("signed in")
elif args == ["auth", "logout"]:
    state.update(signed_in=False); keep(); print("signed out")
elif args == ["agents", "--json", "--all"]:
    time.sleep(state.get("sleep", 0))
    if state.get("code"): print("the made-up list failed", file=sys.stderr); sys.exit(state["code"])
    print(json.dumps(state["entries"]))
elif "--resume" in args and "--bg" in args and state.get("untrusted") and not sys.stdin.isatty():
    print("Workspace not trusted. Run `claude` in " + os.getcwd() + " once and accept the trust prompt, then retry.",
          file=sys.stderr); sys.exit(1)
elif args[:2] == ["--bg", "--resume"] and "--fork-session" not in args:
    if state.pop("untrusted", False): print("Do you trust this folder?", flush=True); sys.stdin.readline()
    sid = args[2]
    if not texts(sid): print("No conversation found with session ID: " + sid, file=sys.stderr); sys.exit(1)
    rows = [e for e in state["entries"] if e["sessionId"] == sid and e["kind"] == "background" and e["id"] == sid[:8]]
    if rows and (rows[0].get("pid") or len(args) > 3):
        state["copies"] = state.get("copies", 0) + 1; sid = "0000c0%02x" % state["copies"] + sid[8:]; rows = []
    if not rows:
        name = args[args.index("--name") + 1] if "--name" in args else "made-up " + sid[:8]
        rows = [{{"id": sid[:8], "cwd": os.getcwd(), "kind": "background", "startedAt": int(time.time() * 1000),
                 "sessionId": sid, "name": name}}]
        state["entries"] += rows; job(sid[:8], sid, options())
    rows[0].update(pid=os.getpid(), state="blocked", status="idle")
    keep(); print("backgrounded · " + sid[:8])
elif args[:1] == ["--bg"] or args[:1] == ["--resume"]:
    n = state["started"] = state.get("started", 0) + 1
    id = state.get("next", "%08x" % (0xa0 + n))
    sid = args[1] if args[0] == "--resume" else "00000000-0000-4000-8000-0000" + id
    entry = {{"id": id, "pid": os.getpid(), "cwd": os.getcwd(), "kind": "background", "startedAt": 1794970000000 + n,
             "state": "working", "status": "busy", "sessionId": sid, "name": "made-up " + id}}
    if "--fork-session" in args:
        if state.pop("untrusted", False): print("Do you trust this folder?", flush=True); sys.stdin.readline()
        if not os.path.isabs(args[2]) or not os.path.exists(args[2]): print("No conversation found"); sys.exit(1)
        state.setdefault("unsent", []).append(id)
        entry.update(state="blocked", status="idle", startedAt=int(time.time() * 1000),
                     name=args[args.index("--name") + 1])
        given = {{n: args[args.index(n) + 1] for n in ("--permission-mode", "--effort") if n in args}}
        state.setdefault("stands", {{}})[id] = [given.get("--permission-mode", "auto"), given.get("--effort", "medium")]
    state["entries"].append(entry)
    keep(); print("started " + id)
elif args[:1] == ["attach"]:
    entry = mine(args[1])
    empty = entry is not None and not entry.get("pid") and args[1] in state.get("unsent", [])
    print(("an empty session " if empty else "attached to ") + args[1] + " in " + folder, flush=True); sys.stdin.read()
elif args[:1] in (["stop"], ["respawn"], ["rm"], ["logs"]):
    entry = mine(args[1])
    if entry is None: print("no session " + args[1] + " here", file=sys.stderr); sys.exit(1)
    if args[0] == "rm": state["entries"].remove(entry)
    elif args[0] == "stop": entry.pop("pid", None); entry.update(state="done", status="idle")
    elif args[0] == "respawn": entry.update(pid=os.getpid(), state="working", status="busy")
    if args[0] == "rm" and os.path.exists(os.path.join(folder, "jobs", args[1], "state.json")):
        os.unlink(os.path.join(folder, "jobs", args[1], "state.json"))
    keep(); print(args[0] + " " + args[1])
else:
    print("not a line this made-up program knows: " + repr(args), file=sys.stderr); sys.exit(2)
"""


class MadeUpClaude:
    """The program in `<root>/bin`, its record, and the accounts it finds under `<root>`."""

    def __init__(self, root: Path):
        """Written at once, and named as the real one."""
        self.root, self.bin, self.record = root, root / "bin", root / "claude-runs.jsonl"  # all under a test's own
        self.home = root / "home"                                            # the person's
        self.home.mkdir(parents=True, exist_ok=True); self.bin.mkdir(exist_ok=True)  # both there
        path = self.bin / "claude"                                           # found on the PATH
        path.write_text(PROGRAM.format(python=sys.executable, record=str(self.record), credentials=CREDENTIALS),
                        encoding="utf-8")                                    # the script
        path.chmod(0o755)                                                    # found and run by a PATH lookup

    def environment(self, **more: str) -> dict[str, str]:
        """A made-up environment that finds this program and no other: no variable of an account unless `more` sets
        one."""
        return {"PATH": str(self.bin), "HOME": str(self.home), "LANG": "C.UTF-8", **more}  # nothing of this process

    def account(self, folder: Path, **state: object) -> Path:
        """`folder` made and given a state (`signed_in`, `who`, `entries`…), or its state changed; the folder."""
        folder.mkdir(parents=True, exist_ok=True)                            # as a person's own
        now = {**self.state(folder), **state}                                # what is not named stays
        (folder / STATE).write_text(json.dumps(now), encoding="utf-8")       # read at the next run
        for one in state.get("entries", ()):                                 # what each was started with: nothing
            job = folder / "jobs" / str(one.get("id")) / "state.json"
            if one.get("kind") == "background" and not job.exists():         # as the real one keeps it
                job.parent.mkdir(parents=True, exist_ok=True)
                job.write_text(json.dumps({"respawnFlags": [], "resumeSessionId": one["sessionId"],
                                           "linkScanPath": f"/projects/-p/{one['sessionId']}.jsonl"}), encoding="utf-8")
        return folder                                                        # for the test

    def state(self, folder: Path) -> dict:
        """What the program finds in `folder` now; {} when nothing was written there."""
        place = folder / STATE                                               # its one file
        return json.loads(place.read_text(encoding="utf-8")) if place.exists() else {}  # as it stands

    def runs(self, *first: str) -> list[dict]:
        """Every run so far, in order: `argv`, `cwd`, `env`; with `first`, those whose line begins with these words."""
        return [run for run in calls(self.record) if tuple(run["argv"][:len(first)]) == first]  # as recorded

    def whose(self, *first: str) -> list[str | None]:
        """The folder each of those runs was given; None: none was set."""
        return [run["env"][FOLDER] for run in self.runs(*first)]             # one a run


def session(id: str, cwd: str, started: int = 1, **more: object) -> dict:
    """An entry of a list: a background session that is at work, with a process that no system has, and whatever `more`
    changes."""
    return {"id": id, "pid": 900_000_000 + started, "cwd": cwd, "kind": "background",
            "startedAt": 1794970000000 + started, "state": "working", "status": "busy", "sessionId": f"00000000-0000-4000-8000-0000{id}",
            "name": f"made-up {id}", **more}                                 # as Claude Code writes one

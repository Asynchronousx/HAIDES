"""Stand-ins for outside programs (`claude`, `git`, `flatpak`, `xdg-open`, `fc-list`, `dconf`): small Python scripts
named as the program, in a temporary folder that a test puts on the PATH alone, so the real program cannot run.

Each stand-in appends one JSON line per call to its record (argv, working directory, pid, chosen variables), then
behaves as its rule says: sleep, print, fail with a code. A rule is chosen by the first argument, else the default.
"""
import json                                                                  # the spec and the record
import os                                                                    # whether a process is still there
import sys                                                                   # this interpreter, for the shebang
import time                                                                  # bounded waits
from pathlib import Path                                                     # files

SCRIPT = """#!{python} -I
import json, os, sys, time
SPEC = json.loads({spec!r})
args = sys.argv[1:]
rule = SPEC["rules"].get(args[0] if args else "", SPEC["default"])
if SPEC["record"]:
    with open(SPEC["record"], "a", encoding="utf-8") as f:
        f.write(json.dumps({{"argv": args, "cwd": os.getcwd(), "pid": os.getpid(),
                            "env": {{n: os.environ.get(n) for n in SPEC["env_names"]}}}}) + "\\n")
if rule.get("start_mark"):
    with open(rule["start_mark"], "a", encoding="utf-8") as f:
        f.write("start %d %f\\n" % (os.getpid(), time.monotonic()))
if rule.get("holder_pid_file"):
    import subprocess
    holder = subprocess.Popen([sys.executable, "-I", "-c", "import time; time.sleep(60)"], start_new_session=True)
    with open(rule["holder_pid_file"], "w", encoding="utf-8") as f:
        f.write(str(holder.pid))
time.sleep(rule.get("sleep", 0))
if rule.get("start_mark"):
    with open(rule["start_mark"], "a", encoding="utf-8") as f:
        f.write("end %d %f\\n" % (os.getpid(), time.monotonic()))
sys.stdout.buffer.write(bytes.fromhex(rule.get("stdout_hex", ""))); sys.stdout.flush()
sys.stdout.write(rule.get("stdout", "")); sys.stdout.flush()
sys.stderr.write(rule.get("stderr", "")); sys.stderr.flush()
sys.exit(rule.get("code", 0))
"""


def standin(folder: Path, name: str, *, record: Path | None = None, rules: dict | None = None,
            env_names: tuple[str, ...] = (), **default) -> Path:
    """Write the stand-in `folder/name`. `default` and each rule may hold `stdout`, `stdout_hex` (raw bytes),
    `stderr`, `code`, `sleep`, `start_mark` (a file that gets a `start`/`end` line with the instant, to measure
    overlap) and `holder_pid_file` (a background child in a session of its own that keeps the output pipes open for a
    minute; its pid is written there, for the test to end it)."""
    folder.mkdir(parents=True, exist_ok=True)                                # the PATH's one folder
    spec = {"record": str(record) if record else "", "rules": rules or {}, "default": default,
            "env_names": list(env_names)}                                    # everything the script needs
    path = folder / name                                                     # named as the real program
    path.write_text(SCRIPT.format(python=sys.executable, spec=json.dumps(spec)), encoding="utf-8")
    path.chmod(0o755)                                                        # found and run by a PATH lookup
    return path                                                              # for tests that want it


def calls(record: Path) -> list[dict]:
    """Every call the stand-ins writing to `record` received, in order; [] when none."""
    if not record.exists():                                                  # never called
        return []                                                            # nothing recorded
    return [json.loads(line) for line in record.read_text(encoding="utf-8").splitlines() if line]


def wait_until(condition, timeout_s: float = 10.0) -> bool:
    """Poll `condition` until it holds or the generous bound passes; its last value. Asserts nothing about speed."""
    deadline = time.monotonic() + timeout_s                                  # generous on purpose
    while time.monotonic() < deadline:                                       # until the bound
        if condition():                                                      # done
            return True                                                      # held
        time.sleep(0.02)                                                     # a short pause
    return bool(condition())                                                 # one last look


def gone(pid: int) -> bool:
    """True when no process has `pid` any more (it ended and was reaped). Asked by signal 0, which sends nothing and
    which every POSIX system answers for a process that has ended and is not reaped yet too."""
    try:
        os.kill(pid, 0)                                                      # reaches a process, or a zombie
    except ProcessLookupError:                                               # no such process
        return True                                                          # gone
    except PermissionError:                                                  # another account's process has the number
        return False                                                         # there
    return False                                                             # still there, perhaps a zombie

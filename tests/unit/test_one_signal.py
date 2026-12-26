"""The one signal the app sends to another program's process is one the program can refuse («never with a
signal that cannot be refused»). The guard has no rule on signals
(`tests/guard/rules_outside.py` lists what starts a process): these two tests are the mechanical pin.

`os.kill` and the stronger names appear elsewhere in `ade/` for the app's own children (`launcher.py`,
`adapters/pty_bridge.py`, `adapters/_process.py`, `adapters/_watch_helper.py`): those are not scanned here, except
for `os.kill` itself, which the app calls in four places only, and a pidfd's signal, in one (`ade
--stop` ends the app's own backend with a SIGTERM, after its two proofs, `adapters/backend_end.py`).
"""
import re                                                                    # the names, as written
from pathlib import Path                                                     # the tree

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
BRING = ("ade/adapters/process_end.py", "ade/usecases/wake.py")              # the modules of a bring
STRONG = re.compile(r"SIGKILL|SIGTERM|killpg|\.terminate\(|\.kill\(")        # what may never be in them
OS_KILL = re.compile(r"\bos\.kill\(")                                        # the call itself (`os.killpg(` is not it)
PIDFD_SIGNAL = re.compile(r"\bpidfd_send_signal\(")                          # a signal through a pidfd
END = "ade/adapters/backend_end.py"                                          # `ade --stop`'s one adapter


def code_lines(path: Path) -> list[tuple[int, str]]:
    """Each line of a module with its comment cut off (a comment may name a signal to say it is never sent)."""
    out = []                                                                 # (number, code)
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):  # every line
        code = line.split("#", 1)[0]                                         # the code before a comment
        out.append((n, code))                                                # kept
    return out                                                               # in order


def test_the_bring_modules_send_a_hang_up_and_nothing_stronger():
    # Catches: a kill, a terminate or a group signal added to the bring (one that cannot be refused, or one that
    # reaches more than the one process), or a second `os.kill` beside `hang_up`'s.
    for rel in BRING:                                                        # each module of the bring
        lines = code_lines(REPO / rel)                                       # its code
        strong = [(n, c.strip()) for n, c in lines if STRONG.search(c.replace("os.kill(", ""))]  # stronger names
        assert strong == [], f"{rel}: {strong}"                              # none
        kills = [c for _, c in lines if OS_KILL.search(c)]                   # the calls of `os.kill`
        assert len(kills) == (1 if rel.endswith("process_end.py") else 0), f"{rel}: {kills}"  # `hang_up`'s alone
        assert all("SIGHUP" in c for c in kills), kills                      # and it sends the hang-up


def calls(pattern: "re.Pattern[str]") -> "list[tuple[str, str]]":
    """Every line of the app's code that calls `pattern`, as (file, code), in file order."""
    found = []                                                               # (file, code)
    for path in sorted((REPO / "ade").rglob("*.py")):                        # every module of the app
        for _, code in code_lines(path):                                     # its code
            if pattern.search(code):                                         # a call of it
                found.append((path.relative_to(REPO).as_posix(), code.strip()))  # where, and what
    return found                                                             # read by the test


def test_os_kill_is_called_in_four_places_of_the_app_only():
    # Catches: a new `os.kill` anywhere in the app, outside the one adapter that may hang up another program's
    # process, the client's look at whether the backend still runs (signal 0, which sends nothing), `--stop`'s end of
    # the app's own backend on a system with no pidfd, and the end of what a line of the app's own had started for its
    # answer, once that line had to be ended itself (`_process._gone`; `test_cli_lines` holds whom it reaches).
    found = calls(OS_KILL)                                                   # every `os.kill`
    assert [f for f, _ in found] == ["ade/adapters/_process.py", END, "ade/adapters/liveness.py",
                                     "ade/adapters/process_end.py"], found   # the four
    assert found[2][1] == "os.kill(pid, 0)", found                           # the probe: signal 0, nothing sent


def test_the_backends_end_sends_one_sigterm_and_only_from_its_own_adapter():
    # Catches: a SIGTERM sent from anywhere but `ade --stop`'s adapter (whose two proofs come first), a pidfd's
    # signal used to route around this pin, or `--stop` sending anything stronger than a SIGTERM.
    kills = [code for f, code in calls(OS_KILL) if f == END]                 # its `os.kill`, without a pidfd
    pidfd = calls(PIDFD_SIGNAL)                                              # every signal through a pidfd
    assert [f for f, _ in pidfd] == [END], pidfd                             # in that adapter alone
    assert len(kills) == 1 and all("signal.SIGTERM" in c for c in [*kills, pidfd[0][1]]), (kills, pidfd)  # a TERM
    strong = [(n, c.strip()) for n, c in code_lines(REPO / END)              # its code, `os.kill(` itself aside
              if re.search(r"SIGKILL|killpg|\.terminate\(|\.kill\(", c.replace("os.kill(", ""))]
    assert strong == [], strong                                              # nothing stronger, no group

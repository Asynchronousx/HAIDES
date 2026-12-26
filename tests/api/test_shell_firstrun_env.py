"""The sign-in read of the first-run words (`Readiness`) runs with the login shell's environment of the shell's
mode, proven live through `python -m ade --shell`.

A person's Claude Code may keep its folder elsewhere than `~/.claude`, named by `CLAUDE_CONFIG_DIR`, a name an
interactive login shell sets and the desktop's launcher does not hand on. A sign-in read that did not get it would ask
`claude auth status` of an empty default folder and say «not signed in» to a person who is logged in. Here a stand-in
`claude`, written in the test's folder, answers «signed in» only when it is run with the one folder the stand-in shell
exports, and leaves a file that says which answer it gave; the same start with a shell that exports no folder is the
differential. The stand-ins are the only shell and the only `claude` run; every folder is the test's own, made up.
"""
import asyncio                                                               # the process
import json                                                                  # the stand-in's answers, the log's lines
from pathlib import Path                                                     # the stand-ins, the log

import pytest                                                                # the autouse folders

from ade.adapters.claude.cli import SIGNED_OUT                               # the one signed-out answer
from ade.model.claude import supported                                       # the version the app was checked on
from tests.desktop_rig import BOUND_S, app_dirs, appears, never_left, own_folders  # the test's own folders, the bounds
from tests.shell_rig import ended_by_eof, next_address, shell_env, stand_in_shell, started

SYSTEM_PATH = "/usr/bin:/bin"                                                # no `claude` in either (checked below)
SIGNED_IN = {"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty"}  # `auth status`, exit 0
CLAUDE = """#!/bin/sh
case "$1" in
  --version) echo "%(version)s (Claude Code)" ;;
  auth)
    if [ "${CLAUDE_CONFIG_DIR:-}" = "%(folder)s" ]; then
      : > "%(seen)s/with"; echo '%(signed_in)s'
    else
      : > "%(seen)s/without"; echo '%(signed_out)s'; exit 1
    fi ;;
  *) echo '[]' ;;
esac
"""                                                                          # its version, its sign-in, an empty list


@pytest.fixture(autouse=True)
def own(tmp_path, monkeypatch):
    """HOME and the XDG folders under the test's own folder."""
    return own_folders(monkeypatch, tmp_path)                                # never the person's


def stand_ins(tmp_path: Path, exports_folder: bool) -> "tuple[Path, Path]":
    """The stand-in `claude` and the stand-in shell whose block puts it first on the PATH and, when `exports_folder`,
    names the one folder it answers «signed in» for; the shell's path and the folder of the files `claude` leaves."""
    programs, seen, folder = tmp_path / "bin", tmp_path / "seen", tmp_path / "claude-folder"  # all the test's own
    for made in (programs, seen, folder):                                    # each of them
        made.mkdir()                                                         # there before anything runs
    text = CLAUDE % {"version": supported.shown(supported.TESTED_UP_TO), "folder": folder, "seen": seen,
                     "signed_in": json.dumps(SIGNED_IN), "signed_out": json.dumps(SIGNED_OUT)}  # no brace of a format
    (programs / "claude").write_text(text, encoding="utf-8")                 # the only `claude` on the merged PATH
    (programs / "claude").chmod(0o755)                                       # run by name
    exported = f"export CLAUDE_CONFIG_DIR=\"{folder}\"\n" if exports_folder else ""  # the name under test
    block = "#!/bin/sh\n: > {mark}\nexport PATH=\"" + str(programs) + ":$PATH\"\n" + exported + "shift 3\n/bin/sh -c \"$1\"\n"
    shell, _mark = stand_in_shell(tmp_path / "standin", block)               # the person's shell is never run
    return shell, seen                                                       # read by the test


async def logged(log: Path, kind: str, bound_s: float = BOUND_S) -> "list[dict]":
    """The log's events of `kind`, waited for until one is there or the bound passes (then an empty list)."""
    for _tick in range(int(bound_s / 0.1)):                                  # ten looks a second
        text = log.read_text(encoding="utf-8") if log.is_file() else ""      # the log so far
        found = [json.loads(line) for line in text.splitlines() if json.loads(line)["kind"] == kind]  # its lines of that kind
        if found:                                                            # one came
            return found                                                     # all of them
        await asyncio.sleep(0.1)                                             # the backend's own pace
    return []                                                                # none within the bound


def first_run(own, tmp_path, exports_folder: bool) -> "tuple[set[str], list[str]]":
    """Serve `ade --shell` with the system's PATH alone and the two stand-ins until the sign-in was read, then end
    it: the names of the files the stand-in `claude` left, and the states of the log's verdict events."""
    shell, seen = stand_ins(tmp_path, exports_folder)                        # the only shell and `claude` run
    Path(own["HOME"]).mkdir()                                              # a person's home is there: every `claude` runs in it
    env = shell_env(own, shell, PATH=SYSTEM_PATH)                            # no `claude` on it, no folder named
    log = app_dirs(own).data / "haides.log"                                  # the app's own log

    async def body():
        app = await started(env, "-m", "ade", "--shell")                     # the shell starts it
        try:
            await next_address(app.stdout)                                   # served
            assert await appears(seen / ("with" if exports_folder else "without"))  # the sign-in was read
            if not exports_folder:                                           # a verdict is owed: waited for
                assert await logged(log, "claude.verdict")                   # said in the log
            return await ended_by_eof(app)                                   # the window closed
        finally:
            await never_left(app)                                            # killed if it hangs
    code, _out, err = asyncio.run(body())                                    # the whole run
    assert code == 0, err                                                    # a clean end
    events = [json.loads(line) for line in log.read_text(encoding="utf-8").splitlines()]  # one per line
    return {p.name for p in seen.iterdir()}, [e["state"] for e in events if e["kind"] == "claude.verdict"]


def test_the_sign_in_is_read_with_the_login_shells_claude_folder(own, tmp_path):
    # Catches: a packaged app started from the desktop that asks `claude auth status` without the folder the
    # person's shell names, and says «not signed in» to a person who is logged in.
    assert not (Path("/usr/bin") / "claude").exists() and not (Path("/bin") / "claude").exists()  # the premise
    left, verdicts = first_run(own, tmp_path, exports_folder=True)           # the shell names the folder
    assert left == {"with"} and supported.NOT_LOGGED_IN not in verdicts, (left, verdicts)


def test_without_the_folder_the_same_start_says_not_logged_in(own, tmp_path):
    # Catches: the check above passing for another reason (the differential: the same start, no folder named).
    left, verdicts = first_run(own, tmp_path, exports_folder=False)          # the default folder, signed out
    assert left == {"without"} and verdicts[-1:] == [supported.NOT_LOGGED_IN], (left, verdicts)

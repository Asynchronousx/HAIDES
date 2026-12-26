"""The app on a host that is not this one: `third_host.py` runs in a process of its own where the host is forced to the
third and what only a POSIX system has is refused. The package is imported and the backend is built. Each part refuses by
name, in one sentence that never says which system it is: one with no half says what it is, a half says which library of
that system it lacks here; the entry point says it in one line. And the other way round: a start on the first host loads
no other host's half."""
import json                                                                  # what the process reports
import subprocess                                                            # it
import sys                                                                   # this interpreter

import pytest                                                                # one case per part

from ade.adapters import hosted                                              # the table, for what must be covered
from tests.desktop_rig import REPO, child_env, own_folders                   # a process on the test's own folders

SENTENCE = "not available on this system: "                                  # the one form
FOLDERS = "the person's home: USERPROFILE names no folder"                   # said more than once
KERNEL, COM = "the system's library kernel32", "the system's library ole32"  # what a half lacks on this host
SHELL = "the person's shell: neither PowerShell nor COMSPEC is there"        # in an empty environment
SAID = {                                                                     # the call → its error or answer, what is refused
    "env.home": ("Refused", FOLDERS), "env.app_dirs": ("Refused", FOLDERS), "env.config_dir": ("Refused", FOLDERS),
    "env.shell_program": ("Refused", SHELL), "env.shell_line": ("Refused", SHELL),
    "clean_library_path": ("Refused", KERNEL), "fs.read_text": ("Refused", KERNEL),
    "new_pty.open": ("Refused", "a terminal: its library is missing"),
    "process_end.hang_up": ("Refused", "ending a session of another terminal"),
    "claim": ("Refused", FOLDERS), "alive": ("Refused", KERNEL),
    "peer.own": ("Refused", KERNEL),
    "on_stop_signal": ("Refused", KERNEL), "backend_end.end": ("Refused", KERNEL),
    "autostart.said": ("AutostartRefused", "starting with the desktop"),
    "autostart.on": ("AutostartRefused", "starting with the desktop"),
    "browser.open_window": ("Refused", COM), "address_opener": ("Refused", COM),
    "file_manager.reveal": ("Refused", COM), "fonts.monospace_families": ("Refused", "the system's library gdi32"),
}
NOWHERE = ["FileNotFoundError", "[Errno 2] no such program on the PATH: 'made'"]  # a run says it as on the first host
ANSWERED = {                                                                 # the calls whose callers read an answer
    "run": NOWHERE, "stream": NOWHERE, "installed": ["NoneType", "None"],    # looked up in the PATH it was given
    "outlive.start": ["CliResult", "CliResult(line=CommandLine(argv=('made',), cwd='/', prompts=()), code=127, "  # so is
                      "stdout='', stderr='made could not start in /: it was not found. Install it, or add its folder "
                      "to your PATH')"],                                     # a server's line
    "git_program.now": ["str", "git"],                                       # the word: the run looks it up
    "login_environment": ["dict", "{}"],                                     # no shell is asked there
    "parents.of": ["NoneType", "None"],                                     # not known: said in the log
    "clients.others": ["NoneType", "None"], "file_manager.exists": ["bool", "False"],
    "profiles.dump_raw": ["NoneType", "None"],                               # and no `dconf` is run, though one is there
    "env.temp_folders": ["tuple", "()"],                                     # nothing named in an empty environment
    "default_app.open": ["DefaultAppError", "No such file or directory"],    # looked at before any opener is asked
    "dialog.available": ["bool", "False"],                                   # asked packaged there: nothing is run
    "peer.owner": ["Owner", f'Owner(uid=None, error="{SENTENCE}the system\'s library iphlpapi")'],
    "client_launcher": ["Outcome", "Outcome(state='failed', error='no absolute program', folder=None)"],  # no drive in it
    "parent.listen": ["NoneType", "None"], "leads_its_session": ["bool", "False"],  # a thread, a variable: on any host
    "backend_start.start": ["ValueError", "creationflags is only supported on Windows platforms"],  # Python's own word
}


@pytest.fixture(scope="module")
def report(tmp_path_factory):
    """What the process on the third host printed, read once; its standard input a pipe, as a window's child has."""
    root = tmp_path_factory.mktemp("third")                                  # the test's own folder
    with pytest.MonkeyPatch.context() as patch:                              # put back at the end of the module
        env = child_env(own_folders(patch, root))                            # never the person's folders
    (root / "dconf").write_text("#!/bin/sh\necho planted\n"), (root / "dconf").chmod(0o755)  # in the way of a bare name
    env["PATH"] = f"{root}:{env['PATH']}"                                    # the first one found
    ran = subprocess.run([sys.executable, "-m", "tests.contract.third_host"], cwd=REPO, env=env, input="",
                         capture_output=True, text=True, timeout=50)         # its own process, bounded
    assert ran.returncode == 0, ran.stderr                                   # an import that failed is said there
    return json.loads(ran.stdout)                                            # one line


def test_the_package_imports_and_the_backend_is_built_without_a_posix_system(report):
    # Catches: a module only a POSIX system has, or a name of `os` or `signal` it alone has, asked when a module of the
    # app loads or when an adapter is built: a half for that host could then not even be tried.
    assert len(report["imported"]) > 150 and "ade.__main__" in report["imported"]  # the whole package
    assert {"WinPeerReader", "WinFsReader", "WinDefaultApp", "NoProcessList", "NoProfiles",
            "WinBrowser"} <= set(report["built"])                                # its own
    assert report["others"] == ["ade.adapters.macos", "ade.adapters.macos.refusal", "ade.adapters.posix"]  # no half of
                                                                             # another host: the sentence, two packages


def test_every_program_is_started_in_that_hosts_own_way(report):
    # Catches: a part left with the first host's start: a console window that opens at each reading of the list, a name
    # looked up by the system beside the checkout, or a watcher whose paths match nothing the app holds.
    own = "ade.adapters.windows.run"                                         # the one home of a start there
    assert report["starts"] == {"claude": own, "installed": own, "git": own, "watch": own, "paths": "windows"}


@pytest.mark.parametrize("call", sorted(SAID))
def test_each_part_with_no_half_refuses_by_its_name(report, call):
    # Catches: a part that crashes there (an attribute the system lacks), that says nothing, that is refused with an
    # error its callers do not say in words, or that names the system the person runs.
    kind, what = SAID[call]                                                  # its error, and what is refused
    assert report["said"][call] == [kind, SENTENCE + what]                   # that error, that one sentence


def test_the_parts_whose_callers_read_an_answer_give_one(report):
    # Catches: a refusal raised where an answer is read (the page's guard, a poll of the list, a start), which would end
    # the request or the start instead of being said in the log.
    assert {call: report["said"][call] for call in ANSWERED} == ANSWERED     # each in the port's own form
    asked, alone, unread, none = report["said"]["the log"]                          # a line each: no shell, no list, no dialog
    assert asked.startswith("('start.login_environment', {'state': 'own'")   # the environment kept as it is
    assert alone == "('parents.unread', {'error': 'Refused'})"               # who calls is not known there
    assert unread == f"('clients.unread', {{'reason': '{SENTENCE}the process list'}})"  # said once, as no error
    assert none == "('folder_dialog.none', {'reason': 'not in the packaged app'})"  # and why


def test_no_part_of_the_table_is_left_out(report):
    # Catches: a row added to the table and never asked on a host that lacks it.
    asked = {call.partition(".")[0] for call in report["said"]} - {"the log"}  # the rows asked
    assert asked == set(hosted.PORTS) and set(report["said"]) == {*SAID, *ANSWERED, "the log"}  # every row, every answer


@pytest.mark.parametrize("line, what", [("", FOLDERS), ("--no-window", FOLDERS), ("--stop", FOLDERS), ("--shell", SHELL),
                                        ("--autostart status", "starting with the desktop")])
def test_the_entry_point_says_a_refusal_in_one_line(report, line, what):
    # Catches: a start on such a host that ends in a traceback, says nothing, or ends with code 0 (a script would take
    # it for done).
    assert report["entered"][line] == [1, "", f"haides: {SENTENCE}{what}\n"]  # one line on standard error, code 1


def test_a_command_is_answered_with_the_refusal(report):
    # Catches: the client ending in a traceback where a calling session reads one JSON answer.
    code, out, err = report["entered"]["commands"]                           # `haides commands`
    assert (code, json.loads(out), err) == (1, {"ok": False, "error": SENTENCE + FOLDERS}, "")  # as the table would


def test_a_start_on_the_first_host_loads_no_other_hosts_half(tmp_path, monkeypatch):
    # Catches: another host's half imported with the table: a module of it that cannot load here would end every start.
    code = ("import sys\nfrom ade import __main__, launcher\nfrom ade.adapters import host, hosted\n"
            "host.host = lambda: host.LINUX\nlauncher.build(launcher.adapters_over(hosted.env({'HOME': '/made'})))\n"
            "others = ('ade.adapters.macos', 'ade.adapters.windows')\n"      # the two other hosts' packages
            "print(*sorted(n for n in sys.modules if n.startswith(others)))")  # what is there after a start
    ran = subprocess.run([sys.executable, "-c", code], cwd=REPO, env=child_env(own_folders(monkeypatch, tmp_path)),
                         capture_output=True, text=True, timeout=50)         # its own process, bounded
    assert (ran.returncode, ran.stdout, ran.stderr) == (0, "ade.adapters.macos ade.adapters.macos.refusal\n", "")  # none

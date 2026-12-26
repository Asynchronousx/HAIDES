"""`windows.env` on the real system, over this process's own environment. Nothing is written."""
import ctypes                                                                # the system asked where it looks
import subprocess                                                            # the shell found, started once
import sys                                                                   # this interpreter
from pathlib import Path                                                     # the folders

from ade.adapters.windows import env as halves                               # under test


def test_the_folders_are_the_persons_own():
    # Catches: a home or a base that is no folder of this machine.
    env = halves.WinEnv()                                                    # the process's own environment
    dirs = env.app_dirs()                                                    # its four folders
    assert dirs.home.is_dir() and dirs.data.parent.is_dir() and dirs.data.name == "haides"  # the last one made later
    assert dirs.home in dirs.data.parents                                    # under the profile, unless it was moved


def test_the_shell_found_starts():
    # Catches: a shell that is there and cannot be started by its full path, or a flag it does not know.
    program, *flags = halves.WinEnv().shell_line()                           # what a pane would start
    ends = ["-Command", "exit 7"] if flags else ["/c", "exit 7"]             # PowerShell, or the command processor
    print("shell:", Path(program).name, *flags)                              # said in the report, without its folder
    assert subprocess.run([program, *flags, *ends], timeout=50).returncode == 7  # it ran and said so


def test_a_program_started_with_a_bare_environment_has_an_event_loop():
    # Catches: `SYSTEMROOT` left out: the backend started from a cleaned environment would end at its first import.
    line = [sys.executable, "-c", "import asyncio; asyncio.run(asyncio.sleep(0))"]  # what the backend needs first
    assert subprocess.run(line, env=halves.complete({}), timeout=50).returncode == 0  # nothing else is given


def test_the_bundles_folder_is_taken_out(tmp_path):
    # Catches: a call that leaves the bundle's folder set.
    system = ctypes.WinDLL("kernel32")                                       # asked directly
    assert system.SetDllDirectoryW(ctypes.c_wchar_p(str(tmp_path)))          # as the bundle's bootloader does
    room = ctypes.create_unicode_buffer(500)                                 # the answer's room
    assert system.GetDllDirectoryW(500, room) == len(str(tmp_path))          # it is set
    halves.clean_library_path()                                              # the half
    assert system.GetDllDirectoryW(500, room) == 0                           # nothing added any more

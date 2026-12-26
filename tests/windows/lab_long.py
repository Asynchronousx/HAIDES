"""`real_long.py` once more with the system's limit on long paths in force, as on most PCs. It changes a setting of the
whole machine and puts it back: for a machine that is thrown away."""
import subprocess                                                            # a process that reads the setting anew
import sys                                                                   # this interpreter
import winreg                                                                # the machine's setting

from tests.windows.__main__ import HERE, LINE, ROOT                          # how a file of these checks is run
from tests.windows.real_long import SWITCH, lifted                           # where the setting is; what it says


def test_long_paths_with_the_limit_in_force():
    # Catches: a read that passes only where the machine lifts the limit, as GitHub's do and most PCs do not.
    print(f"before: {'lifted' if lifted() else 'in force'}")                 # said in the report
    rights = winreg.KEY_READ | winreg.KEY_SET_VALUE                          # an administrator's
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, SWITCH, 0, rights) as key:  # the one value
        before = int(lifted())                                               # put back at the end
        winreg.SetValueEx(key, "LongPathsEnabled", 0, winreg.REG_DWORD, 0)   # in force from now on
        try:
            ran = subprocess.run([sys.executable, *LINE, str(HERE / "real_long.py")], cwd=ROOT, timeout=200,
                                 capture_output=True, text=True, errors="replace")  # each process reads it once
        finally:
            winreg.SetValueEx(key, "LongPathsEnabled", 0, winreg.REG_DWORD, before)  # as it was
    print(ran.stdout + ran.stderr)                                           # its own words
    assert ran.returncode == 0 and "is in force on this machine" in ran.stdout  # each of them, under the limit

"""The one line the app writes for PowerShell, read by PowerShell's own parser: nothing of it is run. Asked of the
system's own PowerShell, and of the newer one where it is installed."""
import base64                                                                # its answer, whatever its output's letters
import json                                                                  # what the parser saw
import ntpath                                                                # where the system keeps its own
import os                                                                    # this process's environment
import shutil                                                                # the newer one, on the PATH
import subprocess                                                            # it

import pytest                                                                # one case a sign

from ade.adapters.windows.env import NEW_SHELL, OLD_SHELL, OLD_SHELL_PLACE   # their names, and the system's folder
from ade.model.claude.supported import login_line                            # under test
from ade.model.path_form import WINDOWS                                      # that shell's system

READ = """
$t = $null; $e = $null
$a = [System.Management.Automation.Language.Parser]::ParseInput($env:MADE_LINE, [ref]$t, [ref]$e)
$s = @($a.EndBlock.Statements)
$o = @{ statements = @($s | ForEach-Object { $_.Extent.Text }); errors = @($e).Count
        name = $s[0].Left.Extent.Text; folder = $s[0].Right.Expression.Value
        own = [System.Management.Automation.Language.CodeGeneration]::EscapeSingleQuotedStringContent($env:MADE_NAME) }
[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes((ConvertTo-Json $o)))
"""                                                                          # a text is read there, none of it is run
SIGNS = ["'", "\u2018", "\u2019", "\u201a", "\u201b"]                        # what ends a quoted text there


def shells() -> "list[str]":
    """Each PowerShell of this machine, by its full path."""
    own = ntpath.join(os.environ.get("SYSTEMROOT", "C:\\Windows"), *OLD_SHELL_PLACE, OLD_SHELL)  # the system's
    return [own, *filter(None, [shutil.which(NEW_SHELL)])]                   # and the newer one, when it is there


def parsed(shell: str, line: str, name: str) -> dict:
    """What the parser of `shell` makes of `line`, and how it would write `name` itself."""
    script = base64.b64encode(READ.encode("utf-16-le")).decode()             # as `-EncodedCommand` takes it
    ran = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-EncodedCommand", script], capture_output=True,
                         text=True, timeout=60, env={**os.environ, "MADE_LINE": line, "MADE_NAME": name})  # any letter
    assert ran.returncode == 0, ran.stderr                                   # it answered
    return json.loads(base64.b64decode(ran.stdout))                          # its answer


@pytest.mark.parametrize("sign", SIGNS, ids=[f"{ord(sign):04x}" for sign in SIGNS])
def test_the_sign_in_line_is_one_folder_and_one_command(sign):
    # Catches: a sign of a folder's name that ends the quoted text: what follows it would be a command of its own.
    name = f"C:\\Users\\o{sign}n\\a{sign}; Write-Output planted; {sign}b"    # a name with a command in it
    for shell in shells():                                                   # each of the two
        seen = parsed(shell, login_line(name.replace("\\", "/"), WINDOWS), name)  # as the app writes it
        print(ntpath.basename(shell), "reads", len(seen["statements"]), "statements")  # part of the answer
        assert (seen["errors"], seen["name"], seen["folder"]) == (0, "$env:CLAUDE_CONFIG_DIR", name)  # that very folder
        assert seen["statements"] == [f"$env:CLAUDE_CONFIG_DIR='{seen['own']}'", "claude auth login"]  # nothing else

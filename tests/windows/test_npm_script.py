"""`windows.npm_script` on any host. The three scripts are npm's own, byte for byte: written by its package `cmd-shim`
for packages with these files (7.0.0, as npm 10 and 11 carry it, and 9.0.2, as npm 12 does)."""
import pytest                                                                # one case per line

from ade.adapters.windows.npm_script import MOST, Behind, behind             # under test

HEAD = ("@ECHO off\r\nGOTO start\r\n:find_dp0\r\nSET dp0=%~dp0\r\nEXIT /b\r\n:start\r\nSETLOCAL\r\n"
        "CALL :find_dp0\r\n")                                                # of each of them
PROGRAM = HEAD + '"%dp0%\\node_modules\\@opencode\\cli\\bin\\opencode.exe"   %*\r\n'  # the package's own program
ASKS = '\r\nIF EXIST "%dp0%\\node.exe" (\r\n  SET "_prog=%dp0%\\node.exe"\r\n) ELSE (\r\n  SET "_prog=node"\r\n'
NODE = HEAD + (ASKS +                                                        # Node.js with the package's file
               '  SET PATHEXT=%PATHEXT:;.JS;=;%\r\n)\r\n\r\nendLocal & goto #_undefined_# 2>NUL || title %COMSPEC% & '
               '"%_prog%"  "%dp0%\\node_modules\\@openai\\codex\\bin\\codex.js" %*\r\n')
NODE_12 = HEAD + (ASKS +                                                     # and options of the file's first line
                  ')\r\n\r\nendLocal & goto #_undefined_# 2>NUL || title %COMSPEC% & set PATHEXT=%PATHEXT:;.JS;=;% & '
                  '"%_prog%" --no-warnings=DEP0040 --max-old-space-size=8192 '
                  '"%dp0%\\node_modules\\gem\\bundle\\gem.js" %*\r\n')
PI = NODE.replace("@openai\\codex\\bin\\codex.js", "@earendil-works\\pi-coding-agent\\dist\\bundle\\cli.js")  # as Pi's
PNPM = ('@SETLOCAL\r\n@IF EXIST "%~dp0\\node.exe" (\r\n  "%~dp0\\node.exe"  "%~dp0\\..\\codex\\bin\\codex.js" %*\r\n'
        ') ELSE (\r\n  node  "%~dp0\\..\\codex\\bin\\codex.js" %*\r\n)\r\n')  # another tool's


def written(folder, text, name="codex.cmd"):
    """A script with this text in `folder`; its path."""
    folder.mkdir(exist_ok=True)                                              # on the PATH
    (folder / name).write_bytes(text.encode("utf-8"))                        # its line ends as they are
    return str(folder / name)                                                # as it is found


@pytest.mark.parametrize("text,file,options", [
    (PROGRAM, ("@opencode", "cli", "bin", "opencode.exe"), None), (NODE, ("@openai", "codex", "bin", "codex.js"), ()),
    (PI, ("@earendil-works", "pi-coding-agent", "dist", "bundle", "cli.js"), ()),
    (NODE_12, ("gem", "bundle", "gem.js"), ("--no-warnings=DEP0040", "--max-old-space-size=8192"))],
    ids=["a program", "Node.js", "Pi", "Node.js with options"])
def test_what_npms_own_script_starts_is_read_from_it(tmp_path, text, file, options):
    # Catches: a CLI that npm installed refused, or started without the options its first line asks for.
    folder = tmp_path / "npm"                                                # its folder on the PATH
    assert behind(written(folder, text)) == Behind(str(folder.joinpath("node_modules", *file)), options)
    assert behind(written(folder, text, "CODEX.CMD")) == behind(written(folder, text))  # names without case there
    up = text.replace("%dp0%\\node_modules", "%dp0%\\..")                    # one in a project's `node_modules\.bin`
    assert behind(written(folder, up)).file == str(tmp_path.joinpath(*file))  # the file itself, no `..` in it


@pytest.mark.parametrize("text", [PROGRAM, NODE, NODE_12], ids=["a program", "Node.js", "Node.js with options"])
def test_a_script_that_differs_in_one_line_is_not_npms(tmp_path, text):
    # Catches: a person's own script taken for npm's because most of it looks alike: whatever it does besides would be
    # left out without a word.
    lines = text.split("\r\n")                                               # each of them
    for i in range(len(lines)):                                              # one after the other
        without, one_more = lines[:i] + lines[i + 1:], [*lines[:i], "SET MODE=safe", *lines[i:]]
        assert behind(written(tmp_path, "\r\n".join(without))) is None, f"without {lines[i]!r}"
        assert behind(written(tmp_path, "\r\n".join(one_more))) is None, f"one more before {lines[i]!r}"


def test_whatever_else_has_the_name_is_not_npms(tmp_path):
    # Catches: a prompt read as commands by a script nobody knows; or a file of any size read whole.
    others = (PNPM, "", "@echo off\r\ncodex.exe %*\r\n", NODE.replace("%*", "%1"), NODE.replace("\r\n", "\n"),
              PROGRAM.replace("opencode.exe", "opencode.bat"), PROGRAM.replace("cli\\bin", "%HOME%\\bin"),
              NODE_12.replace("--no-warnings=DEP0040", '--title="a b"'), NODE_12.replace("--no", "a & --no"),
              NODE.replace('"_prog=node"', '"_prog=bun"').replace("node.exe", "bun.exe"), NODE + " " * MOST)
    for text in others:
        assert behind(written(tmp_path, text)) is None, text
    for name in ("codex.bat", "codex.ps1", "codex"):                         # npm writes two more, for other shells
        assert behind(written(tmp_path, NODE, name)) is None, name
    with pytest.raises(FileNotFoundError):                                   # gone meanwhile: a run says so
        behind(str(tmp_path / "none.cmd"))

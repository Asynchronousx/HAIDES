"""Made-up programs of the third host: a real `<name>.exe` that runs a Python script with its own words, so that a check
can put a `claude.exe` or a `git.exe` of its own on a PATH. No script serves there: the app starts programs, by name.

The program is a page of C#, compiled once by the compiler every such system ships with its .NET Framework
(https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/compiler-options/), then copied under each name.
It starts the interpreter named in the file beside it, on its own console and pipes, and leaves with its code.
"""
from __future__ import annotations

import hashlib                                                               # one compiled file per text of the source
import os                                                                    # where the system is
import shutil                                                                # the copy under another name
import subprocess                                                            # the compiler
import sys                                                                   # this interpreter
import tempfile                                                              # where the compiled file is kept
from pathlib import Path                                                     # files

SOURCE = """
using System; using System.Diagnostics; using System.IO;
static class Made {
  static int Main() {
    string own = Process.GetCurrentProcess().MainModule.FileName;            // where this program is
    string[] line = File.ReadAllLines(Path.ChangeExtension(own, ".line"));   // the interpreter; its first words
    string said = Environment.CommandLine;                                   // as it was started, quotes and all
    int end = said.StartsWith("\\"") ? said.IndexOf('"', 1) + 1 : said.IndexOf(' ');  // after its own name
    string rest = end <= 0 || end > said.Length ? "" : said.Substring(end);  // its words, untouched
    var how = new ProcessStartInfo(line[0], line[1] + rest) { UseShellExecute = false };  // the same console and pipes
    using (var child = Process.Start(how)) { child.WaitForExit(); return child.ExitCode; }  // its code
  }
}
"""


def compiled() -> Path:
    """The program, compiled at the first call on this machine and kept in its temporary folder."""
    made = Path(tempfile.gettempdir(), f"haides-made-{hashlib.sha256(SOURCE.encode()).hexdigest()[:12]}.exe")  # by text
    if made.is_file():                                                       # made before
        return made                                                          # as it is
    text = made.with_suffix(".cs")                                           # the page, beside it
    text.write_text(SOURCE, encoding="utf-8")                                # as above
    framework = Path(os.environ["SYSTEMROOT"], "Microsoft.NET", "Framework64", "v4.0.30319")  # shipped with the system
    compiler = framework / "csc.exe"                                         # its compiler
    subprocess.run([str(compiler), "-nologo", f"-out:{made}", str(text)], check=True, capture_output=True, text=True)
    return made                                                              # ready


def program(folder: Path, name: str, script: str | Path, python: str | Path = sys.executable) -> Path:
    """`<folder>/<name>.exe`, which runs `script` (its text, or the path of one that is there) by `python` with the
    words it is given. Its path."""
    folder.mkdir(parents=True, exist_ok=True)                                # the PATH's one folder
    if isinstance(script, str):                                              # its text
        (folder / f"{name}_script.py").write_text(script, encoding="utf-8")  # beside the program
        script = folder / f"{name}_script.py"                                # and its path
    path = folder / f"{name}.exe"                                            # named as the real program
    shutil.copyfile(compiled(), path)                                        # the one page, under this name
    path.with_suffix(".line").write_text(f'{python}\n-X utf8 "{script}"\n', encoding="utf-8")  # what it runs
    return path                                                              # to be found on a PATH

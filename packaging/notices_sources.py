"""The third-party notices' readers: what HAIDES carries, read from the files that say it, never written by hand.

Each reader keeps a package's name, its version, its licence as its own metadata or lock states it, and its licence
files' base names and texts; never a path of the machine (the files lie under a home folder). `gather` puts every
reader's entries together, each in its group (`notices.py` prints the groups in its own order):

- `python`: the frozen backend's libraries, the closure of `pyproject.toml`'s three as `packaging/requirements.txt`
  pins it, less the build's own tools (`BUILD_ONLY`), each read through `importlib.metadata` (the interpreter's own
  paths, `.pth` files followed; or the folder `site` when given, never listed by hand), its texts from the files its
  METADATA names in `License-File`, of those only `LICENSE*`, `LICENCE*`, `COPYING*` and `NOTICE*`;
- `crates`: the components of the SBOMs those libraries' wheels carry (`notices_sbom.py`), with the licence each SBOM
  states and no text (the wheel carries none);
- `frozen`: the frozen backend's own parts (PyInstaller, its hooks, CPython, the C libraries beside them), named with
  their versions; their texts are read from the build image, not here;
- `console`: the two files of a terminal's library that one system's list brings (`CONSOLE`, a package whose own code is
  not carried), with their own project's licence text (`packaging/licences/microsoft-terminal-LICENSE.txt`); none in
  another list;
- `shell`: the desktop window's production packages, from `shell/package-lock.json` (its `license` field); a package
  that ships no licence file (`NO_FILE`, the licence its lock states) gets the MIT terms taken from a vendored MIT
  text, with no copyright line (none was read for it);
- `electron`: Electron and the Chromium it embeds, whose own two files ship beside the executable;
- `page`: the terminal widget vendored in `ade/web/vendor` (its table in `VENDOR.md`, its `LICENSE-*` files) and the
  icons (Lucide: the first comment of `ade/web/js/line_signs.js`, read whole);
- `palette`: the source the `dark` palette names in `ade/model/palette.py`, with that source's own licence text
  (`packaging/licences/vscode-LICENSE.txt`, a copy kept in the tree);
- `wordmark`: the typeface the wordmark's letters are drawn from, with its own licence text
  (`packaging/licences/tenor-sans-OFL.txt`); no package holds its file, the website does (`site/fonts/`).
No network, no clock, no randomness.
"""
import importlib.metadata                                                    # installed packages, by their metadata
import importlib.util                                                        # the SBOM reader, by its path
import json                                                                  # the shell's lock
import sys                                                                   # the SBOM reader's registration
import re                                                                    # pins, tables, comments
from pathlib import Path                                                     # the repository's files
from typing import NamedTuple                                                # entries

REPO = Path(__file__).resolve().parents[1]                                   # the repository's root
REQUIREMENTS = REPO / "packaging" / "requirements.txt"                       # the frozen backend's pins
BUILD_ONLY = ("altgraph", "packaging", "pyinstaller", "pyinstaller-hooks-contrib", "setuptools")  # never shipped
BUILD_ONLY_ELSEWHERE = ("macholib", "pefile", "pywin32-ctypes")              # the freezer's own on two other systems
CONSOLE = "pywinpty"                                                         # carried for two files of it alone:
CONSOLE_FILES = ("conpty.dll", "OpenConsole.exe")                            # Microsoft's, in its folder `winpty`
LICENCE_NAME = re.compile(r"^(LICEN[CS]E|COPYING|NOTICE)", re.IGNORECASE)    # the files copied, by base name
PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)==([^\s\\;]+)", re.MULTILINE)  # `name==version` at a line's start
VENDORED = re.compile(r"^\| `(@xterm/[\w-]+)` \| ([\w.-]+) \| ([\w.-]+) \|", re.MULTILINE)  # VENDOR.md's table rows
NOT_HERE = "licence text: see the package's own file"                        # a part whose text is not read here
BESIDE = "beside the executable in each package"                             # where Electron's two files lie
NO_FILE = {"lazy-val": "MIT"}                                                # no licence file → the lock's licence
LICENCES = REPO / "packaging" / "licences"                                   # licence texts kept in the tree
_SBOM = importlib.util.spec_from_file_location("haides_notices_sbom", Path(__file__).with_name("notices_sbom.py"))
sbom = importlib.util.module_from_spec(_SBOM)                                # the SBOM reader, loaded by its path
sys.modules[_SBOM.name] = sbom                                               # named, as an imported module is
_SBOM.loader.exec_module(sbom)                                               # defined


class LicenceText(NamedTuple):
    """One licence file: its base name and its text, line endings made LF."""
    name: str                                                                # e.g. `LICENSE.txt`
    body: str                                                                # the file's text, as written


class Entry(NamedTuple):
    """One thing HAIDES carries: its group, name, version, licence as stated, its texts, and where else its text is."""
    group: str                                                               # one of notices.py's GROUPS
    name: str                                                                # a package's normalized name, or a part's
    version: str                                                             # as installed or pinned; "" when absent
    licence: str                                                             # as its own metadata or lock states it
    texts: "tuple[LicenceText, ...]" = ()                                    # its licence files, copied
    note: str = ""                                                           # where its text is, when not copied


def normalized(name: str) -> str:
    """A package's name as the packaging specifications compare it: lower case, runs of `-_.` one `-`."""
    return re.sub(r"[-_.]+", "-", name).lower()                              # PEP 503's rule


def pins(text: str) -> "dict[str, str]":
    """`name → version` of every `name==version` line of a requirements file, names normalized."""
    return {normalized(name): version for name, version in PIN.findall(text)}  # hashes and comments ignored


def lf(text: str) -> str:
    """A text with LF line endings and exactly one newline at its end."""
    return text.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n") + "\n"  # the same bytes on every machine


def _stated_licence(dist) -> str:
    """The licence a package's METADATA states: `License-Expression`, else `License`'s first line, else the
    classifier's last words; «not stated» when none."""
    meta = dist.metadata                                                     # the METADATA file, parsed
    if meta.get("License-Expression"):                                       # the newest field
        return meta["License-Expression"].strip()                            # as written
    if (meta.get("License") or "").strip():                                  # the older field
        return meta["License"].strip().splitlines()[0]                       # its first line
    trove = [c.rsplit(" :: ", 1)[-1] for c in meta.get_all("Classifier") or [] if c.startswith("License ::")]
    return "; ".join(trove) or "not stated"                                  # the classifiers', or nothing


def _read(dist, relative: str) -> "str | None":
    """A file of a package's metadata folder, or None when it is not there."""
    try:
        return dist.read_text(relative)                                      # None when absent
    except (OSError, UnicodeDecodeError):                                    # unreadable
        return None                                                          # treated as absent


def _texts(dist) -> "tuple[LicenceText, ...]":
    """A package's licence files, by the paths its METADATA names (under `licenses/`, or beside METADATA for an older
    package), sorted by those paths; only their base names and texts are kept."""
    named = sorted(dist.metadata.get_all("License-File") or [])              # relative paths, by path
    if not named:                                                            # an older package names none
        named = sorted("/".join(p.parts[1:]) for p in dist.files or [] if len(p.parts) > 1
                       and p.parts[0].endswith(".dist-info"))                # the files of its metadata folder
    found = []                                                               # the texts kept
    for relative in named:                                                   # in order
        base = relative.rsplit("/", 1)[-1]                                   # its base name
        body = _read(dist, f"licenses/{relative}") or _read(dist, relative) if LICENCE_NAME.match(base) else None
        if body:                                                             # a licence text
            found.append(LicenceText(base, lf(body)))                        # kept, without its path
    return tuple(found)                                                      # sorted by path


def installed(site: "Path | None") -> dict:
    """The installed packages by normalized name (the first found of each, in path order): the folder `site`'s, or
    the interpreter's own."""
    found = importlib.metadata.distributions(path=[str(site)]) if site else importlib.metadata.distributions()
    by_name = {}                                                             # the first of each name, in path order
    for dist in found:                                                       # every installed package
        by_name.setdefault(normalized(dist.metadata["Name"] or ""), dist)    # the first one found wins
    return by_name                                                           # name → its distribution


def python_entries(site: "Path | None", pinned: "dict[str, str]") -> "list[Entry]":
    """One entry per runtime pin: the version installed (`""` when not installed), the licence and its texts; then
    the crates its wheel's SBOMs list (group `crates`)."""
    by_name = installed(site)                                                # what is installed
    entries = []                                                             # one per pin
    for name in sorted(n for n in pinned if n not in BUILD_ONLY + BUILD_ONLY_ELSEWHERE):  # the runtime closure
        dist, whole = by_name.get(name), name != CONSOLE                     # installed, or not; its own code carried
        entries.append(Entry("python", name, dist.version if dist else "", _stated_licence(dist) if dist else "",
                             _texts(dist) if dist else (),                   # as installed
                             "" if whole else f"none of its own code: {' and '.join(CONSOLE_FILES)} alone"))
        entries += [Entry("crates", *crate[:3], (), crate.note) for crate in (sbom.entries(dist) if dist and whole else [])]
    return entries                                                           # by name


def stated_version(data: bytes) -> str:
    """The `FileVersion` a program or a library of that system states of itself (text of two bytes a letter, ended by
    a zero, after the name filled to four bytes); "" when it states none."""
    name = "FileVersion".encode("utf-16-le") + b"\0\0"                       # as the resource writes it
    at = data.find(name)                                                     # its first place
    if at < 0:                                                               # no such resource
        return ""                                                            # nothing said
    words = data[at + len(name):at + len(name) + 80].decode("utf-16-le", "ignore").lstrip("\0")  # past the filling
    return words.split("\0", 1)[0]                                           # up to its end


def console_entries(site: "Path | None", pinned: "dict[str, str]", licence: str) -> "list[Entry]":
    """The two files a list with `CONSOLE` brings, at the version the installed library states, with `licence` (their
    project's LICENSE, whole); [] for a list without it."""
    if CONSOLE not in pinned:                                                # most systems
        return []                                                            # nothing carried
    dist = installed(site).get(CONSOLE)                                      # the package, or absent
    file = Path(str(dist.locate_file(f"winpty/{CONSOLE_FILES[0]}"))) if dist else None  # the library
    version = stated_version(file.read_bytes()) if file and file.is_file() else ""  # as it says itself
    return [Entry("console", " and ".join(CONSOLE_FILES), version, "MIT",    # the project's own licence
                  (LicenceText("LICENSE (microsoft/terminal)", lf(licence)),),
                  f"as the wheel of {CONSOLE} {pinned[CONSOLE]} carries them, in the frozen backend's _internal folder")]


def frozen_entries(pinned: "dict[str, str]", containerfile: str) -> "list[Entry]":
    """The frozen backend's own parts: PyInstaller and its bootloader, its hooks, CPython (the build image's), the
    C libraries beside them; named with their versions, their texts not here."""
    cpython = re.search(r"CPython (\d+\.\d+\.\d+)", containerfile)            # the build image's interpreter
    standalone = re.search(r"python-build-standalone (\d+)", containerfile)  # its release
    python = f"{cpython.group(1)} (python-build-standalone {standalone.group(1)})" if cpython and standalone else ""
    return [Entry("frozen", "PyInstaller", pinned.get("pyinstaller", ""), NOT_HERE, (), "its bootloader runs the backend"),
            Entry("frozen", "pyinstaller-hooks-contrib", pinned.get("pyinstaller-hooks-contrib", ""), NOT_HERE),
            Entry("frozen", "CPython", python, NOT_HERE, (), "the interpreter inside the frozen backend"),
            Entry("frozen", "The C libraries beside them", "as built", NOT_HERE, (),
                  "in the frozen backend's _internal folder")]               # versions from the pins and the image


def mit_terms(mit: str) -> str:
    """The MIT terms of an MIT text, from «Permission is hereby granted» on (its copyright lines left out); "" when
    the text holds none."""
    start = mit.find("Permission is hereby granted")                         # where the terms begin
    return lf(mit[start:]) if start >= 0 else ""                             # the terms alone


def shell_entries(lock: dict, mit: str) -> "list[Entry]":
    """The desktop window's production packages (every `node_modules/…` entry not marked `dev` or `devOptional`):
    name, version and the lock's `license` field; the text ships inside the package, or, for a package of `NO_FILE`
    whose lock states its licence, the MIT terms of `mit` (a vendored MIT text) are given with no copyright line."""
    entries = []                                                             # one per package
    for key, entry in sorted(lock.get("packages", {}).items()):              # by its place in the tree
        if key.startswith("node_modules/") and not entry.get("dev") and not entry.get("devOptional"):
            name = key.rsplit("node_modules/", 1)[-1]                        # `semver`, `@scope/name`
            stated = entry.get("license", "not stated")                      # as the lock states it
            if NO_FILE.get(name) == stated == "MIT":                         # no licence file: the terms, here
                note = f"its package ships no licence file; its package.json states {stated}"  # what ships
                entries.append(Entry("shell", name, entry.get("version", ""), stated,
                                     (LicenceText("MIT terms", mit_terms(mit)),), note))  # the terms, no copyright
                continue                                                     # the next package
            entries.append(Entry("shell", name, entry.get("version", ""), stated, (),
                                 "its text ships in its folder under resources/app.asar/node_modules"))
    return entries                                                           # sorted again by render


def electron_entry(lock: dict, place: str = BESIDE) -> Entry:
    """Electron, by the version the shell's lock pins, with the Chromium it embeds; its two files named, and where in a
    package they lie (`place`)."""
    version = lock.get("packages", {}).get("node_modules/electron", {}).get("version", "")  # the pinned one
    return Entry("electron", "electron", version, "see its own files", (),
                 f"LICENSE.electron.txt and LICENSES.chromium.html, {place}")


def page_entries(vendor: Path, lucide: str) -> "list[Entry]":
    """The terminal widget's three packages (VENDOR.md's table, each `LICENSE-<name>` beside it) and Lucide's icons
    (the first comment of line_signs.js, its version from the words after it)."""
    entries = []                                                             # the four
    for name, version, licence in VENDORED.findall((vendor / "VENDOR.md").read_text(encoding="utf-8")):  # the table
        file = vendor / f"LICENSE-{name.rsplit('/', 1)[-1]}"                 # `LICENSE-xterm`, …
        entries.append(Entry("page", name, version, licence, (LicenceText(file.name, lf(file.read_text(encoding="utf-8"))),)))
    comment = re.match(r"/\*\n(.*?)\n\*/", lucide, re.DOTALL)                 # the file's first comment, whole
    version = re.search(r"\bLucide (\d+\.\d+\.\d+)", lucide)                  # its version, in the words after it
    entries.append(Entry("page", "Lucide", version.group(1) if version else "", "ISC; MIT for the icons derived from Feather",
                         (LicenceText("LICENSE (Lucide)", lf(comment.group(1))),) if comment else ()))
    return entries                                                           # by name, later


def palette_entry(palette: str, licence: str) -> Entry:
    """The `dark` palette's source as `ade/model/palette.py` names it in its comment, with that source's own licence
    text, `licence` (VS Code's LICENSE.txt, whole)."""
    comment = " ".join(line.strip().lstrip("#").strip() for line in palette.splitlines() if line.strip().startswith("#"))
    found = re.search(r"`dark`: VS Code's bundled Monokai theme \(([\w./-]+), ([\w./-]+(?:/ [\w./-]+)?), (\w+)\)",
                      comment)                                               # the repository, the file, the licence
    source = f"{found.group(1)}, {found.group(2).replace('/ ', '/')}" if found else ""  # as one path
    return Entry("palette", "Monokai (VS Code's bundled theme)", "", found.group(3) if found else "not stated",
                 (LicenceText("LICENSE.txt (microsoft/vscode)", lf(licence)),), source)  # the source as the note


def wordmark_entry(ofl: str) -> Entry:
    """The typeface the wordmark's letters are drawn from, with its own licence text, `ofl` (its OFL.txt, whole); no
    package holds the font's file, the website does."""
    return Entry("wordmark", "Tenor Sans", "", "SIL Open Font License 1.1",       # as its OFL.txt names it
                 (LicenceText("OFL.txt (Tenor Sans)", lf(ofl)),),            # the font's own text, whole
                 "the wordmark's letters are outlines drawn from it; no package holds the font's file, "
                 "the website serves it")


def gather(site: "Path | None" = None, requirements: Path = REQUIREMENTS, place: str = BESIDE) -> "list[Entry]":
    """Every entry, from the repository's own files and the installed packages (`site`, or the interpreter's); `place`
    says where in a package Electron's two files lie."""
    pinned = pins(requirements.read_text(encoding="utf-8"))                  # the frozen backend's pins
    lock = json.loads((REPO / "shell" / "package-lock.json").read_text(encoding="utf-8"))  # the shell's
    vendor = REPO / "ade" / "web" / "vendor"                                 # the terminal widget
    mit = (vendor / "LICENSE-xterm").read_text(encoding="utf-8")             # a vendored MIT text, for its terms
    return [*python_entries(site, pinned),                                   # the backend's libraries, their crates
            *frozen_entries(pinned, (REPO / "packaging" / "Containerfile").read_text(encoding="utf-8")),
            *console_entries(site, pinned, (LICENCES / "microsoft-terminal-LICENSE.txt").read_text(encoding="utf-8")),
            *shell_entries(lock, mit), electron_entry(lock, place),          # the desktop window's
            *page_entries(vendor, (REPO / "ade" / "web" / "js" / "line_signs.js").read_text(encoding="utf-8")),
            palette_entry((REPO / "ade" / "model" / "palette.py").read_text(encoding="utf-8"),
                          (LICENCES / "vscode-LICENSE.txt").read_text(encoding="utf-8")),  # the palette's source
            wordmark_entry((LICENCES / "tenor-sans-OFL.txt").read_text(encoding="utf-8"))]  # the wordmark's letters

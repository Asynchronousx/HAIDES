"""The third-party notices, `THIRD_PARTY_NOTICES.md` at the repository's root: generated from what the software HAIDES
carries says of itself (`notices_sources.py` reads it), and checked against it.

    python3 packaging/notices.py --write | --check [--site DIR] [--requirements FILE] [--output FILE] [--electron WORDS]

`--write` writes the file; `--check` says whether the file, the installed versions and the pins agree, whether every
runtime package's SBOM gave its crates and every stated licence is on `STATED_LICENCES`, each problem on a line of its
own, naming the package, and exits 1 on any (0 when none). `--site` reads the packages of that folder
instead of the interpreter's own (the build image's, later); `--requirements` another list of the pins. A package made
on another system (`packaging/native.py`) carries a text of its own, since its wheels carry other parts: `--output` is
where that text goes, `--electron` says in words where Electron's two files lie in that package.

The output is the same bytes on every run and every machine: groups in a fixed order, entries sorted by their
normalized name, each licence text printed once (by its sha256) with the list of what it covers, LF endings, no date,
no path of the machine. Paths of the repository are written in plain text, never between backticks. A package of the
window that ships no licence file has its text printed under a heading of its own name and version, the section the
package inspector looks for.
"""
import argparse                                                              # --write, --check, --site, --requirements
import hashlib                                                               # a text's identity
import importlib.util                                                        # the readers, by their path
import sys                                                                   # the module's registration, the exit code
from pathlib import Path                                                     # files

_SPEC = importlib.util.spec_from_file_location("haides_notices_sources", Path(__file__).with_name("notices_sources.py"))
sources = importlib.util.module_from_spec(_SPEC)                             # the readers, loaded by their path
sys.modules[_SPEC.name] = sources                                            # named, as an imported module is
_SPEC.loader.exec_module(sources)                                            # defined

OUTPUT = sources.REPO / "THIRD_PARTY_NOTICES.md"                             # the generated file
GROUPS = (                                                                   # (group, heading, what it is), in order
    ("python", "The backend's Python libraries", "The frozen backend carries these libraries, at the versions "
     "packaging/requirements.txt pins. Their texts are copied from each package's own licence files."),
    ("crates", "The Rust crates inside the backend's libraries", "These crates are compiled into a library's wheel, "
     "as the SBOM the wheel carries lists them, with the licence that SBOM states. Their licence texts are not in "
     "the wheel and are not printed here."),
    ("frozen", "The frozen backend's own parts", "The frozen backend is made with these and carries their parts. "
     "Their licence texts are read from the build image when a package is built; they are not copied here."),
    ("console", "The terminals' library", "The backend opens a terminal through two files of the project below. Their "
     "text is that project's own licence file."),                            # in one system's text alone
    ("shell", "The desktop window's packages", "The desktop window carries these packages, at the versions "
     "shell/package-lock.json pins; the licence is as that lock states it."),
    ("electron", "Electron and Chromium", "The desktop window runs on Electron, which embeds Chromium."),
    ("page", "The page's terminal and icons", "The page carries the terminal widget (ade/web/vendor) and the icons "
     "of Lucide (ade/web/js/line_signs.js). Their texts are copied from the files the repository keeps of them."),
    ("palette", "The dark palette's colours", "The built-in palette named dark takes its colours from the source "
     "below; its text is that source's own licence file."),
    ("wordmark", "The wordmark's letters", "The wordmark's letters are outlines drawn from the typeface below; no "
     "package holds the font's file, the website serves it. Its text is the font's own licence file."),
)
# The top of the section that prints, under its name, each package shipping no licence file
NO_FILE_HEAD = ("\n## Packages that ship no licence file\n\nThese packages ship no licence file of their own. Each "
                "one's text is printed under its name and version: the terms of the licence its package.json states, "
                "taken from a vendored copy of that licence, with no copyright line (none was read for it).\n")
STATED_LICENCES = (                                                          # every licence the column states, as read
    "(MIT OR Apache-2.0) AND Unicode-DFS-2016", "Apache 2.0", "Apache-2.0", "Apache-2.0 AND MIT",
    "Apache-2.0 WITH LLVM-exception", "BSD-2-Clause", "BSD-3-Clause", "BlueOak-1.0.0", "CC0-1.0", "ISC",
    "ISC; MIT for the icons derived from Feather", "MIT", "MIT OR Apache-2.0", "PSF-2.0", "Python-2.0",
    "SIL Open Font License 1.1", "Unlicense OR MIT", "licence text: see the package's own file",
    "see its own files",
)                                                                            # an SPDX expression is one value
STATED_ELSEWHERE = ("MIT License",)                                          # what another system's packages alone state
# The file's top: what it is, how it is made and checked, where the texts are
HEAD = ("# Third-party notices\n\nHAIDES carries, or is built from, the software below. This file is generated from "
        "that software's own files by packaging/notices.py; run it with --write after a dependency changes, and "
        "--check says whether this file is current. Each licence text is printed once, under «Licence texts», with "
        "everything it covers; the text of a package that ships no licence file is printed under its own name.\n")


def _cell(value: str) -> str:
    """A value for a table cell: a `|` escaped, an empty value a dash."""
    return value.replace("|", "\\|") if value else "-"                       # Markdown's tables


def _no_file(entry) -> bool:
    """Whether an entry is a package of the window that ships no licence file (its text printed under its name)."""
    return entry.group == "shell" and entry.name in sources.NO_FILE and bool(entry.texts)  # given its terms


def _numbered(entries: "list") -> "dict[str, tuple[int, str, list[str]]]":
    """Each distinct text, by its sha256: (its number, its body, what it covers), numbered in the order it first
    appears; the texts of a package with no licence file are printed under its name instead."""
    texts = {}                                                               # sha256 → (number, body, covers)
    for entry in (e for e in entries if not _no_file(e)):                    # in the printed order
        for text in entry.texts:                                             # each of its files
            digest = hashlib.sha256(text.body.encode("utf-8")).hexdigest()   # its identity
            number, _body, covers = texts.setdefault(digest, (len(texts) + 1, text.body, []))  # first seen numbers it
            covers.append(f"{entry.name} ({text.name})")                     # what it covers
    return texts                                                             # in insertion order


def _where(entry, numbers: "dict[str, int]") -> str:
    """The table's last cell: the entry's texts by number, then its note; for a package with no licence file, its
    note and where its text is."""
    if _no_file(entry):                                                      # printed under its own heading
        return f"{entry.note}; its text is under «{entry.name} {entry.version}» below"  # what ships, where
    refs = [f"text {numbers[hashlib.sha256(t.body.encode('utf-8')).hexdigest()]} ({t.name})" for t in entry.texts]
    return "; ".join(refs + ([entry.note] if entry.note else []))            # texts first, then where else


def render(entries: "list", pins: str = sources.REQUIREMENTS.name) -> str:
    """The file's text, from `entries` in any order: the same bytes for the same entries. `pins` is the name of the
    list whose versions they are; a group with no entry is left out."""
    ordered = sorted(entries, key=lambda e: ([g for g, *_ in GROUPS].index(e.group), sources.normalized(e.name),
                                             e.version))                     # groups, then names
    texts = _numbered(ordered)                                               # each text once
    numbers = {digest: number for digest, (number, _b, _c) in texts.items()}  # sha256 → its number
    out = [HEAD]                                                             # the top
    for group, heading, intro in GROUPS:                                     # each group, in order
        rows = [e for e in ordered if e.group == group]                      # its entries
        if not rows:                                                         # another system's group
            continue                                                         # not in this text
        intro = intro.replace(sources.REQUIREMENTS.name, pins)               # the list these versions are of
        out.append(f"\n## {heading}\n\n{intro}\n\n| Name | Version | Licence | Text |\n|---|---|---|---|\n")
        out += [f"| {_cell(e.name)} | {_cell(e.version)} | {_cell(e.licence)} | {_cell(_where(e, numbers))} |\n"
                for e in rows]                                               # one row each
    bare = [e for e in ordered if _no_file(e)]                               # the packages with no licence file
    out += [NO_FILE_HEAD] if bare else []                                    # their section, when there is one
    out += [f"\n### {e.name} {e.version}\n\n{e.note[0].upper()}{e.note[1:]}.\n\n```text\n{e.texts[0].body}```\n"
            for e in bare]                                                   # each under its name and version
    out.append("\n## Licence texts\n")                                       # then the numbered texts
    for digest, (number, body, covers) in texts.items():                     # by number
        out.append(f"\n### Text {number}\n\nsha256 {digest}. Covers: {', '.join(covers)}.\n\n```text\n{body}```\n")
    return "".join(out)                                                      # LF only, one newline at the end


def _sbom_problems(site: "Path | None", entries: "list") -> "list[str]":
    """Each runtime package whose wheel carries an SBOM that gives no component (empty, unreadable, not CycloneDX),
    named with the file."""
    installed = sources.installed(site)                                      # name → its distribution
    problems = []                                                            # found
    for entry in (e for e in entries if e.group == "python" and e.name in installed):  # the runtime closure
        for path in sources.sbom.files(installed[entry.name]):               # each SBOM its wheel carries
            if not sources.sbom.components(path):                            # nothing the notices can list
                problems.append(f"{entry.name}: its SBOM {path.name} gives no crate to list")  # named
    return problems                                                          # empty when every SBOM gave some


def check(site: "Path | None" = None, requirements: Path = sources.REQUIREMENTS, output: Path = OUTPUT,
          place: str = sources.BESIDE) -> "list[str]":
    """Every problem, one line each, naming the package: not installed, installed at another version than its pin,
    no licence file, an SBOM that gives no crate, a stated licence not on `STATED_LICENCES`; then the file itself when
    it is not what the sources generate. [] when all agree."""
    pinned = sources.pins(requirements.read_text(encoding="utf-8"))          # the pins
    entries = sources.gather(site, requirements, place)                      # what the sources say
    problems = []                                                            # found
    for entry in (e for e in entries if e.group == "python"):                # the runtime closure
        pin = pinned[entry.name]                                             # its pin
        if not entry.version:                                                # absent
            problems.append(f"{entry.name}: not installed, {pin} pinned")    # named
        elif entry.version != pin:                                           # another version
            problems.append(f"{entry.name}: {entry.version} installed, {pin} pinned")  # both named
        elif not entry.texts:                                                # nothing to copy
            problems.append(f"{entry.name}: no licence file")                # named
    problems += _sbom_problems(site, entries)                                # each SBOM that gave no crate
    problems += [f"{e.name}: its stated licence {e.licence!r} is not on STATED_LICENCES (packaging/notices.py)"
                 for e in entries if e.licence and e.licence not in STATED_LICENCES + STATED_ELSEWHERE]  # nobody has read it
    current = output.read_text(encoding="utf-8") if output.is_file() else None  # the file as it is
    if current != render(entries, requirements.name):                        # edited, stale or missing
        problems.append(f"{output.name}: not what the sources generate (packaging/notices.py --write)")
    return problems                                                          # empty when all agree


def main(argv: "list[str] | None" = None) -> int:
    """`--write` or `--check`; the exit code of the docstring."""
    parser = argparse.ArgumentParser(description="the third-party notices: write or check")  # the options
    mode = parser.add_mutually_exclusive_group(required=True)                # one of the two
    mode.add_argument("--write", action="store_true", help="write THIRD_PARTY_NOTICES.md")
    mode.add_argument("--check", action="store_true", help="check the file, the versions and the licences")
    parser.add_argument("--site", type=Path, default=None, help="a folder of installed packages")
    parser.add_argument("--requirements", type=Path, default=sources.REQUIREMENTS, help="the pins")
    parser.add_argument("--output", type=Path, default=OUTPUT, help="another system's text: where it goes")
    parser.add_argument("--electron", default=sources.BESIDE, help="where Electron's two files lie, in words")
    args = parser.parse_args(argv)                                           # parsed
    if args.write:                                                           # generate
        text = render(sources.gather(args.site, args.requirements, args.electron), args.requirements.name)  # its text
        args.output.write_bytes(text.encode("utf-8"))                        # LF as written
        print(f"wrote {args.output.name}: {len(text.encode('utf-8'))} bytes")  # said
        return 0                                                             # done
    problems = check(args.site, args.requirements, args.output, args.electron)  # the check
    for line in problems:                                                    # each one
        print(line)                                                          # named
    print(f"NOTICES {'FAIL' if problems else 'PASS'}: {len(problems)} problems")  # the last line
    return 1 if problems else 0                                              # gating


if __name__ == "__main__":                                                   # run as a script
    sys.exit(main())                                                         # 0 or 1

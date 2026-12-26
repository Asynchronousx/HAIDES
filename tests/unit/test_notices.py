"""The licence, the notice and the third-party notices: `LICENSE` is the GNU AGPL version 3, copied byte for byte from
the supplied copy and never retyped; `NOTICE` names the product, its placeholder copyright line, the licence, the name
and the logo reserved, the independence line and the trademark sentence; `THIRD_PARTY_NOTICES.md` is exactly what
`packaging/notices.py` generates from the pinned dependencies' own files, deterministic, and it names every runtime
package. Expected values are written out here.
"""
import hashlib                                                               # the licence's digest
import importlib.util                                                        # packaging/notices.py, by its path
import json                                                                  # the shell's lock
import random                                                                # entries shuffled
import sys                                                                   # the module registered before it runs
from pathlib import Path                                                     # files

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
SPEC = importlib.util.spec_from_file_location("haides_notices", REPO / "packaging" / "notices.py")
notices = importlib.util.module_from_spec(SPEC)                              # loaded once
sys.modules[SPEC.name] = notices                                             # named, as a module run by path is
SPEC.loader.exec_module(notices)                                             # its functions defined
LICENCE = (661, 34523, "0d96a4ff68ad6d4b6f1f30f713b18d5184912ba8dd389f86aa7710db079abcb0")  # lines, bytes, sha256 of the copy
APPENDIX = ("    <one line to give the program's name and a brief idea of what it does.>",
            "    Copyright (C) <year>  <name of author>",
            "    along with this program.  If not, see <https://www.gnu.org/licenses/>.",
            "<https://www.gnu.org/licenses/>.")                              # the appendix's lines with angle brackets
LICENSED = ("HAIDES is licensed under the GNU Affero General Public License, version 3 (AGPL-3.0-only); the text is in "
            "LICENSE.")                                                      # the notice's licence sentence
RESERVED = ("The name HAIDES and the HAIDES logo are reserved. As section 7(e) of the licence allows, it grants no right "
            "under trademark law to use them: a modified version is distributed under another name and another logo.")
INDEPENDENCE = ("HAIDES is an independent open-source project. It is not affiliated with, endorsed by or sponsored by "
                "the makers of the coding CLIs it runs.")                    # the depiction rules' line, for every CLI
TRADEMARK = ("Claude and Claude Code are trademarks of Anthropic, PBC. Antigravity is a trademark of Google LLC. "
             "Codex is made by OpenAI, OpenCode by Anomaly, Pi by Earendil and Deep Agents Code by "
             "LangChain.")  # whose names these are, verbatim
RUNTIME = {"aiohappyeyeballs", "aiohttp", "aiosignal", "anyio", "attrs", "frozenlist", "idna", "multidict",
           "propcache", "pygments", "typing-extensions", "watchfiles", "yarl"}  # the backend's Python closure
BUILD_ONLY = ("altgraph", "packaging", "pyinstaller", "pyinstaller-hooks-contrib", "setuptools")  # never in a package


def flat(text: str) -> str:
    """A text with every run of white space one space: a sentence wrapped over lines reads as one line."""
    return " ".join(text.split())                                            # wrapping ignored


def test_the_licence_is_agpl_3_0s_text_copied_whole():
    # Catches: a licence retyped, cut, given another version or variant, or with its appendix filled in.
    data = (REPO / "LICENSE").read_bytes()                                   # the root's
    assert (len(data.splitlines()), len(data), hashlib.sha256(data).hexdigest()) == LICENCE  # the copy's bytes
    lines = data.decode("utf-8").split("\n")                                 # the lines, the last one empty
    assert lines[0] == " " * 20 + "GNU AFFERO GENERAL PUBLIC LICENSE" and lines[-1] == ""  # one newline at the end
    assert lines[1] == " " * 23 + "Version 3, 19 November 2007"              # the version, not a later one
    start = lines.index(" " * 12 + "How to Apply These Terms to Your New Programs")  # the appendix
    assert tuple(line for line in lines[start:] if "<" in line) == APPENDIX  # its blanks as given, not filled in


def test_the_name_and_the_logo_are_reserved_in_the_notice_and_the_readme():
    # Catches: the reservation missing or reworded in either file, the licence sentence not before it, the README's
    # section missing or placed before the licence's, or a notice grown past its fifteen lines.
    notice = (REPO / "NOTICE").read_text(encoding="utf-8")                   # the root's
    assert len(notice.splitlines()) <= 15                                    # still short
    assert LICENSED in flat(notice) and RESERVED in flat(notice)             # both, verbatim
    assert flat(notice).index(LICENSED) < flat(notice).index(RESERVED)       # the licence first
    readme = (REPO / "README.md").read_text(encoding="utf-8")                # the README
    assert readme.index("\n## Licence\n") < readme.index("\n## Trade marks\n")  # after the licence's section
    section = readme.split("\n## Trade marks\n", 1)[1].split("\n## ", 1)[0]  # its own section, to the next
    assert RESERVED in flat(section), section                                # the same two sentences


def test_the_notice_names_the_product_its_holder_and_the_two_sentences():
    # Catches: another holder than the one chosen, a second copyright line, a sentence reworded, a trademark
    # symbol beside Anthropic's names, or an address of any kind.
    text = (REPO / "NOTICE").read_text(encoding="utf-8")                     # the root's
    lines = text.splitlines()                                                # its lines
    assert lines[0] == "HAIDES" and len(lines) <= 15                         # the product, short
    assert [line for line in lines if line.startswith("Copyright")] == ["Copyright 2026 Asynchronousx"]  # one, the holder chosen
    assert INDEPENDENCE in flat(text) and TRADEMARK in flat(text)                        # verbatim
    assert not any(mark in text for mark in ("™", "®", "@", "http")) and "THIRD_PARTY_NOTICES.md" in text


def test_the_third_party_notices_are_what_the_pinned_dependencies_generate():
    # Catches: a notices file edited by hand, a dependency upgraded without its notices, or a version that is not
    # the pin (each named by its package).
    assert notices.check() == []                                             # the file, the versions, the licences
    assert (REPO / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8") == notices.render(notices.sources.gather())


def test_every_runtime_package_has_an_entry_and_no_build_tool_has_one():
    # Catches: a package of the frozen backend left out of the notices, or a build tool listed as shipped.
    assert tuple(notices.sources.BUILD_ONLY) == BUILD_ONLY                   # each named
    entries = notices.sources.gather()                                       # every entry
    python = {e.name for e in entries if e.group == "python"}                # the backend's libraries
    assert python == RUNTIME                                                 # exactly the closure


def test_the_terminal_widgets_and_the_icons_licence_texts_appear_whole():
    # Catches: a vendored licence cut or retyped, or Lucide's ISC text (with its Feather list) dropped.
    out = (REPO / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")      # the generated file
    for name in ("LICENSE-xterm", "LICENSE-addon-fit", "LICENSE-addon-webgl"):  # the three vendored texts
        assert (REPO / "ade" / "web" / "vendor" / name).read_text(encoding="utf-8").strip() in out, name
    assert "Copyright (c) 2026 Lucide Icons and Contributors" in out and "derived from the Feather project" in out


def test_the_output_is_deterministic_whatever_the_order_it_is_given():
    # Catches: an output that follows the order the packages were found in (a dict, a folder), so that two runs or
    # two machines write two files.
    entries = list(notices.sources.gather())                                 # as read
    first = notices.render(entries)                                          # once
    random.Random(7).shuffle(entries)                                        # another order
    assert notices.render(entries) == first == notices.render(list(reversed(entries)))  # the same bytes
    assert "\r" not in first and first.endswith("\n") and not first.endswith("\n\n")  # LF, one newline at the end


def plant(site: Path, name: str, version: str, licence: "str | None") -> None:
    """A made-up installed package under `site`: its METADATA and, when given, one licence file."""
    info = site / f"{name.replace('-', '_')}-{version}.dist-info"            # the folder pip makes
    (info / "licenses").mkdir(parents=True)                                  # with its licences' folder
    fields = f"Metadata-Version: 2.4\nName: {name}\nVersion: {version}\nLicense-Expression: MIT\n"
    if licence is not None:                                                  # a licence file
        fields += "License-File: LICENSE\n"                                  # named in the metadata
        (info / "licenses" / "LICENSE").write_text(licence, encoding="utf-8")  # and there
    (info / "METADATA").write_text(fields, encoding="utf-8")                 # the metadata


def test_a_package_with_no_licence_file_is_named(tmp_path):
    # Catches: a dependency shipped with no licence text and nobody told.
    plant(tmp_path, "made-up", "1.0", None)                                  # no licence file
    plant(tmp_path, "made-up-two", "2.0", "made-up licence text\n")          # one
    requirements = tmp_path / "requirements.txt"                             # its pins
    requirements.write_text("made-up==1.0 \\\n    --hash=sha256:00\nmade-up-two==2.0\n", encoding="utf-8")
    found = notices.check(site=tmp_path, requirements=requirements)          # the problems
    assert "made-up: no licence file" in found and not any(p.startswith("made-up-two:") for p in found), found


def test_no_path_of_the_machine_reaches_the_output(tmp_path):
    # Catches: a notices file that writes where the packages were found (a home folder, a checkout's path).
    plant(tmp_path, "made-up", "1.0", "made-up licence text\n")              # under a temporary folder
    requirements = tmp_path / "requirements.txt"                             # its pin
    requirements.write_text("made-up==1.0\n", encoding="utf-8")              # one package
    out = notices.render(notices.sources.gather(site=tmp_path, requirements=requirements))  # generated
    assert "made-up licence text" in out and "made-up" in out                # its entry and its text
    assert str(tmp_path) not in out and tmp_path.name not in out and "dist-info" not in out  # no trace of where


def test_a_pin_changed_fails_the_check_by_naming_the_package(tmp_path):
    # Catches: a notices file that matches what is installed but not what the build pins.
    text = (REPO / "packaging" / "requirements.txt").read_text(encoding="utf-8")  # the lock
    assert "yarl==1.25.1 " in text                                           # the pin changed below
    changed = tmp_path / "requirements.txt"                                  # a copy
    changed.write_text(text.replace("yarl==1.25.1 ", "yarl==1.25.0 "), encoding="utf-8")  # one pin moved
    assert "yarl: 1.25.1 installed, 1.25.0 pinned" in notices.check(requirements=changed)  # named


SUPPLIED = {"vscode-LICENSE.txt": "9480271317925265e806a9a196aaa33410a962fa9d4d1e248a4a5187bc8c9df9",  # VS Code's
            "tenor-sans-OFL.txt": "7b826efb1b74a50b1c1aef0a1ba4530925b993ceadc3016d1d787c68a61649dd"}  # Tenor Sans'


def test_a_package_that_ships_no_licence_file_has_its_text_under_its_name():
    # Catches: a package of the window shipped with no licence text while the notices say its text ships in its
    # folder, or a text printed with a copyright line nobody read.
    lock = json.loads((REPO / "shell" / "package-lock.json").read_text(encoding="utf-8"))["packages"]  # the lock
    assert notices.sources.NO_FILE == {"lazy-val": lock["node_modules/lazy-val"]["license"]}  # as its lock states it
    out = (REPO / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")      # the generated file
    heading = f"\n### lazy-val {lock['node_modules/lazy-val']['version']}\n"  # its section, by name and version
    assert out.count(heading) == 1                                           # once
    section = out.split(heading, 1)[1].split("\n#", 1)[0]                   # to the next heading
    assert "\n```text\nPermission is hereby granted" in section and section.rstrip().endswith("```"), section
    row = [line for line in out.splitlines() if line.startswith("| lazy-val |")]  # its table row
    assert len(row) == 1 and "ships no licence file" in row[0] and "ships in its folder" not in row[0], row


def test_vs_codes_and_tenor_sans_texts_are_printed_whole():
    # Catches: a supplied text retyped, cut or swapped, or the bare MIT terms and the courtesy line kept beside it.
    out = (REPO / "THIRD_PARTY_NOTICES.md").read_text(encoding="utf-8")      # the generated file
    for name, digest in SUPPLIED.items():                                    # each supplied copy
        data = (REPO / "packaging" / "licences" / name).read_bytes()         # kept in the tree
        assert hashlib.sha256(data).hexdigest() == digest, name              # the copy whose hash was given
        assert data.decode("utf-8") in out, name                             # printed whole
    rows = {line.split(" | ", 1)[0]: line for line in out.splitlines() if line.startswith(("| Monokai", "| Tenor Sans"))}
    assert sorted(rows) == ["| Monokai (VS Code's bundled theme)", "| Tenor Sans"], rows  # one row each
    assert "MIT terms" not in rows["| Monokai (VS Code's bundled theme)"]    # VS Code's own text, not the bare terms
    assert "outlines drawn from Tenor Sans (SIL" not in out                  # the courtesy line gone


def plant_stated(site: Path, name: str, stated: str) -> None:
    """A made-up installed package under `site` whose METADATA states `stated`, with one licence file."""
    info = site / f"{name.replace('-', '_')}-1.0.dist-info"                  # the folder pip makes
    (info / "licenses").mkdir(parents=True)                                  # with its licences' folder
    (info / "licenses" / "LICENSE").write_text("made-up licence text\n", encoding="utf-8")  # its text
    (info / "METADATA").write_text(f"Metadata-Version: 2.4\nName: {name}\nVersion: 1.0\nLicense-Expression: {stated}\n"
                                   "License-File: LICENSE\n", encoding="utf-8")  # the metadata


def test_every_stated_licence_is_on_the_list_and_a_made_up_one_fails_by_name(tmp_path):
    # Catches: a dependency that comes in under a licence nobody has read, passed in silence.
    stated = {e.licence for e in notices.sources.gather() if e.licence}      # the licence column, as generated
    assert stated == set(notices.STATED_LICENCES)                            # the list, no more and no fewer
    assert len(notices.STATED_LICENCES) == len(stated)                       # each value once
    plant_stated(tmp_path, "made-up", "Made-Up-1.0")                         # a licence on no list
    requirements = tmp_path / "requirements.txt"                             # its pin
    requirements.write_text("made-up==1.0\n", encoding="utf-8")             # one package
    found = [p for p in notices.check(site=tmp_path, requirements=requirements) if "Made-Up-1.0" in p]
    assert len(found) == 1 and found[0].startswith("made-up: "), found       # named, by its package

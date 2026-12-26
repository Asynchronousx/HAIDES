"""The links a person downloads a release's files by, in the README, the public documents and the site: each one names
its release and a file of that same version. A file's name holds its version, so `…/releases/latest/download/<file>`
answers 404 as soon as a newer release is out; a link that names the release gives the same file for good. The files'
names are the packaging builds' own (`packaging/build_inside.py`, `packaging/systems.py`). An address with no file after
it is left alone: the page of the latest release, and the folder that the prompt for a coding session names (it reads
the names there).
"""
import importlib.util                                                        # build_inside.py, by its path
import json                                                                  # product.json
import re                                                                    # the addresses in a text
from pathlib import Path                                                     # files

import pytest                                                                # parametrised cases

from tests.unit.native_scripts import native_config, systems                 # what each system's build names its files

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
PAGES = ["README.md", *sorted(p.relative_to(REPO).as_posix() for p in (REPO / "docs").glob("*.md")),
         *(f"site/{name}.html" for name in ("index", "tour", "calm", "privacy"))]
LINKING = {"README.md": 8, "docs/install.md": 6, "site/index.html": 8}       # the pages that link files, and how many
PRODUCT = json.loads((REPO / "product.json").read_text(encoding="utf-8"))    # the product's name, its repository
# Where a release's file is asked for (the latest one, or one by its tag), then the file's name
FILE = re.compile(re.escape(PRODUCT["repository"])
                  + r"/releases/(latest/download|download/[^/\s]+)/([^\s\"'()<>\[\]]+)")
NAMED = re.compile(re.escape(PRODUCT["name"]) + r"[-_][0-9][\w.-]*")         # a package's file, named in a text


def files_of(version: str) -> "list[str]":
    """The files a release of `version` holds for a person: each system's packages and their checksums."""
    spec = importlib.util.spec_from_file_location("packaging_names", REPO / "packaging" / "build_inside.py")
    inside = importlib.util.module_from_spec(spec)                           # the container's steps, by path
    spec.loader.exec_module(inside)                                          # defined, nothing run
    config = {"extraMetadata": {"productName": PRODUCT["name"]}}             # what a name is made of
    linux = inside.artifact_names(config, version, ["appimage", "deb", "rpm"])  # made in their container
    others = [native_config.filled(name, {"name": PRODUCT["name"], "slug": PRODUCT["slug"], "version": version})
              for system in systems.SYSTEMS for name in system.packages]     # each made on its own system
    return [*linux, *others, "SHA256SUMS"]  # as the build names


def wrong(text: str) -> "list[str]":
    """Each link to a file in `text` that does not name a release and a file of that same version."""
    return [f"{where}/{name}" for where, name in FILE.findall(text)          # the latest one, or another version's file
            if not where.startswith("download/v") or name not in files_of(where.removeprefix("download/v"))]


@pytest.mark.parametrize("page", PAGES)
def test_every_download_link_names_a_release_and_a_file_of_it(page):
    # Catches: a link that breaks when the next release comes out, one moved to a new release with the old file's name
    # left in it, or a page whose files are of one release and its checksums of another (nothing would then check).
    text = (REPO / page).read_text(encoding="utf-8")                         # as it is published
    assert wrong(text) == []                                                 # each names both, and they agree
    links = FILE.findall(text)                                               # every one of them
    assert len(links) == LINKING.get(page, 0)                                # read at all: the form is still the one
    assert len({where for where, _ in links}) <= 1                           # one release on a page


@pytest.mark.parametrize("page, lines", [("README.md", 8), ("docs/install.md", 6)])
def test_each_line_installs_the_file_it_links(page, lines):
    # Catches: a line whose link was moved to a new release while its words, or the command to copy, name the file of
    # the old one. The README's: its two download buttons, then a line for each kind of package and a Mac's terminal.
    rows = [line for line in (REPO / page).read_text(encoding="utf-8").splitlines() if FILE.search(line)]
    assert len(rows) == lines                                                # every one of them read
    assert [row for row in rows if len(set(NAMED.findall(row))) != 1] == []  # one file named in it, however often


def test_the_rule_tells_a_link_that_breaks_from_one_that_lasts():
    # Catches: a rule that never fires, or one that refuses the page of the latest release or the folder alone.
    home = PRODUCT["repository"] + "/releases/"                              # the releases' address
    lasting = ["download/v0.1.0/HAIDES_0.1.0_amd64.deb", "download/v0.1.0/SHA256SUMS", "latest", "latest/download/",
               "download/v1.2.3/HAIDES-1.2.3-x86_64.AppImage", "tag/v0.1.0"]  # by release, or no file named
    assert wrong(" ".join(home + path for path in lasting)) == []            # none refused
    breaking = ["latest/download/HAIDES_0.1.0_amd64.deb", "latest/download/SHA256SUMS",  # another file, or none, later
                "download/v0.1.1/HAIDES_0.1.0_amd64.deb", "download/0.1.0/HAIDES_0.1.0_amd64.deb",  # not of that tag
                "download/v0.1.0/HAIDES_0.1.0_arm64.deb"]                    # a file no release holds
    written = f"[a]({home}{breaking[0]}) \"{home}{breaking[1]}\" " + " ".join(home + p for p in breaking[2:])
    assert wrong(written) == breaking                                        # each one, as a document writes it

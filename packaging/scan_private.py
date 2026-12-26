"""The artifacts' private-details scan, on the host: `python packaging/scan_private.py`.

The packages are for publication, and `tools/check_private.py` reads tracked files only. This scan reads every byte
of the frozen folder (`packaging/out/dist/backend`, with the members of its `base_library.zip`) and of each
package's unpacked contents, its install scripts and its header included, for the build machine's details: the
home folder (both forms, `/var/home/<account>` and `/home/<account>`), the account's name anywhere (unless
`product.json` states it as the public handle and it is no word of git's `user.name`: the rule of
`tools/rewrite.py`, `login_is_public`), and the machine's name where a build would leak it (`@<name>`,
`<name>.local`, `/<name>/`; as a plain word it is counted
apart, since a machine named with a common word matches library symbols). The markers are read from the running
host, so this file holds none; a finding names the file and the kind, never the value.

The packages are unpacked into `packaging/out/scan/` by a `podman run --rm` of the build image (`dpkg-deb -x` and
`-e`, `rpm2archive` piped to `tar`, the rpm's header as text, the AppImage's own `--appimage-extract`). Exit
code 1 on any finding.
"""
from __future__ import annotations

import getpass                                                               # the account's name
import io                                                                    # a zip member's bytes
import json                                                                  # product.json
import re                                                                    # the markers
import socket                                                                # the machine's name
import subprocess                                                            # podman
import sys                                                                   # the exit code
import zipfile                                                               # base_library.zip
from pathlib import Path                                                     # the tree

REPO = Path(__file__).resolve().parents[1]                                   # the repository's root
OUT = REPO / "packaging" / "out"                                             # the build's output
IMAGE = "localhost/ade-build:jammy"                                          # the unpacking tools
UNPACK = """set -e
cd /out/scan
mkdir -p deb deb-control rpm appimage
dpkg-deb -x /out/packages/{deb} deb && dpkg-deb -e /out/packages/{deb} deb-control
dpkg-deb -I /out/packages/{deb} > deb-control/info.txt
rpm2archive -n - < /out/packages/{rpm} | tar -x -C rpm
rpm -qpi --scripts /out/packages/{rpm} > rpm-header.txt 2>/dev/null
(cd appimage && /out/packages/{appimage} --appimage-extract > /dev/null)
"""


def markers() -> dict[str, re.Pattern]:
    """The build machine's details, read now from the host, as patterns by kind (never printed)."""
    user, host = getpass.getuser(), socket.gethostname().split(".")[0]       # the account; the machine
    home = str(Path.home())                                                  # the home folder as it is
    found = {"home folder": re.compile(re.escape(home.encode())),            # e.g. /var/home/<account>
             "home folder (/home form)": re.compile(re.escape(f"/home/{user}".encode()))}  # the other form
    if not stated():                                                         # a stated handle is no finding
        found["account name"] = re.compile(re.escape(user.encode()), re.IGNORECASE)  # anywhere
    found["machine name"] = re.compile(rb"(@" + re.escape(host.encode()) + rb"\b|\b" + re.escape(host.encode())
                                       + rb"\.local\b|/" + re.escape(host.encode()) + rb"/)", re.IGNORECASE)
    return found                                                             # by kind


def stated() -> bool:
    """Whether the account's name is the public handle, by the one rule for it (`tools/rewrite.py`). False where that
    tool is not: the public tree leaves it out, and another system has no list of accounts for it to read. The name is
    then private, whoever's it is."""
    tools = str(REPO / "tools")                                              # the repository's tools, stdlib only
    if tools not in sys.path:                                                # the first time
        sys.path.insert(0, tools)                                            # `rewrite` imports by its name
    try:
        from rewrite import login_is_public, name_words                      # the rule, and what it is asked with
    except ModuleNotFoundError:                                              # the tool, or what it reads accounts with
        return False                                                         # nothing is taken for public
    return login_is_public(*name_words()[::2], root=REPO)                    # as `product.json` states it


def unpack() -> int:
    """The three packages unpacked into packaging/out/scan by the build image's own tools."""
    names = json.loads((REPO / "product.json").read_text())["name"]          # the files carry the name
    version = next(line.split('"')[1] for line in (REPO / "pyproject.toml").read_text().splitlines()
                   if line.startswith("version = "))                         # `version = "x.y.z"`
    script = UNPACK.format(deb=f"{names}_{version}_amd64.deb", rpm=f"{names}-{version}.x86_64.rpm",
                           appimage=f"{names}-{version}-x86_64.AppImage")    # the three files
    (OUT / "scan").mkdir(parents=True, exist_ok=True)                        # under the writable mount
    line = ["podman", "run", "--rm", "--http-proxy=false", "--network=none", "--security-opt", "label=disable",
            "-v", f"{OUT}:/out", IMAGE, "bash", "-c", script]                # no host variable, no network
    return subprocess.run(line, check=False).returncode                      # its exit code


def blobs(root: Path, base: Path = OUT):
    """Every file under `root` as (its path under `base`, its bytes), and every member of a zip archive as one more."""
    for path in sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink()):  # each file
        data = path.read_bytes()                                             # all of it
        yield str(path.relative_to(base)), data                              # the file itself
        if path.suffix == ".zip":                                            # base_library.zip: compressed
            with zipfile.ZipFile(io.BytesIO(data)) as archive:               # its members, read
                for member in archive.namelist():                            # each one
                    yield f"{path.relative_to(base)}!{member}", archive.read(member)


def scan(roots: list[Path], found: dict[str, re.Pattern]) -> tuple[list[str], int, int]:
    """Findings (file and kind), the number of files read, and the plain-word hits of the machine's name."""
    findings, count, plain = [], 0, 0                                        # what was found
    host = re.compile(rb"\b" + re.escape(socket.gethostname().split(".")[0].encode()) + rb"\b", re.IGNORECASE)
    for root in roots:                                                       # each artifact's tree
        for name, data in blobs(root):                                       # each file and member
            count += 1                                                       # read
            findings += [f"{name}: {kind}" for kind, pattern in found.items() if pattern.search(data)]
            plain += 1 if host.search(data) else 0                           # the common word, counted apart
    return findings, count, plain                                            # said by `main`


def main() -> int:
    """Unpack, scan, say; exit code 1 on any finding."""
    if unpack():                                                             # the packages could not be unpacked
        print("scan: the packages could not be unpacked", file=sys.stderr)   # said
        return 2                                                             # nothing scanned
    scan_root = OUT / "scan"                                                 # what was unpacked
    roots = [OUT / "dist" / "backend", scan_root / "deb", scan_root / "deb-control", scan_root / "rpm",
             scan_root / "appimage" / "squashfs-root"]                       # the frozen folder, the three packages
    findings, count, plain = scan(roots, markers())                          # read
    for text in [p.name for p in scan_root.glob("rpm-header.txt")]:          # the rpm's header, as text
        data = (scan_root / text).read_bytes()                               # its fields and scripts
        findings += [f"scan/{text}: {kind}" for kind, pattern in markers().items() if pattern.search(data)]
    for line in findings:                                                    # each finding
        print(f"scan: FOUND {line}")                                         # the file and the kind
    print(f"scan: {count} files and zip members read in {len(roots)} trees and the rpm's header; "
          f"{len(findings)} findings; the machine's name as a plain word in {plain} files (not a finding: "
          "a common word)")                                                  # the verdict
    return 1 if findings else 0                                              # gating


if __name__ == "__main__":                                                   # on the host
    sys.exit(main())                                                         # its exit code

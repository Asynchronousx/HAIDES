"""`tools/ci_release.sh`, run as it is from a copy in a scratch tree (it moves to its own checkout's root), with a
stand-in `python3` and a stand-in `gh` first on a scratch `PATH`: no build, no smoke, no network, never the real `gh`.
The stand-in `python3` runs `tools/product.py` (copied) on this interpreter and records every other call; for the
build it leaves in `packaging/out/packages/` what the check gives. What the two other systems' machines built lies in
`packaging/out/others/`, as the workflow brings it. The draft's command is read from the stand-in `gh`'s record. Expected
values are written out here.
"""
import hashlib                                                               # the other machines' lists
import json                                                                  # the made-up product
import os                                                                    # the scratch environment
import shutil                                                                # the copies
import subprocess                                                            # the script, run
import sys                                                                   # this interpreter
from pathlib import Path                                                     # files

import pytest                                                                # two systems

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
HOME = "https://github.com/Asynchronousx/HAIDES"                             # the repository product.json names
NAMES = ("HAIDES-0.1.0-x86_64.AppImage", "HAIDES_0.1.0_amd64.deb", "HAIDES-0.1.0.x86_64.rpm")  # the three files
OTHERS = {"macos": (("HAIDES-0.1.0-macos-arm64.dmg", "HAIDES-0.1.0-macos-arm64.zip"), "latest-mac.yml"),
          "windows": (("HAIDES-0.1.0-windows-x64-setup.exe", "HAIDES-0.1.0-windows-x64.zip"), "latest.yml")}  # theirs
# The stand-in python3: product.py on the real interpreter; anything else recorded, the build leaving its files
PYTHON = """#!/bin/sh
echo "python3 $*" >> "$RECORD"
if [ "$1" = tools/product.py ]; then exec "$REAL_PYTHON" -I "$@"; fi
if [ "$1" = packaging/build.py ]; then
    mkdir -p packaging/out/packages && cd packaging/out/packages
    for name in $NAMES; do echo made-up > "$name"; printf '%064d  %s\\n' 0 "$name" >> SHA256SUMS; done
    if [ "$WITH_FEED" = yes ]; then echo made-up > latest-linux.yml; fi
fi
"""
GH = '#!/bin/sh\nfor word in "$@"; do echo "gh $word" >> "$RECORD"; done\n'  # each argument on its own line


def scratch(tmp_path: Path, repository: str = HOME) -> Path:
    """A scratch checkout holding the script, `tools/product.py` and a product.json naming `repository`; the stand-ins
    under `bin/`. The checkout's root."""
    tree, bin_dir = tmp_path / "tree", tmp_path / "bin"                      # the copy; the stand-ins
    (tree / "tools").mkdir(parents=True)                                     # the script's folder
    bin_dir.mkdir()                                                          # first on PATH
    for name in ("ci_release.sh", "product.py"):                             # the script and its reader
        shutil.copy2(REPO / "tools" / name, tree / "tools" / name)           # runnable as it is
    fields = json.loads((REPO / "product.json").read_text(encoding="utf-8"))  # the real fields
    (tree / "product.json").write_text(json.dumps({**fields, "repository": repository}), encoding="utf-8")
    for name, text in (("python3", PYTHON), ("gh", GH)):                     # the two stand-ins
        (bin_dir / name).write_text(text, encoding="utf-8")                  # written
        (bin_dir / name).chmod(0o755)                                        # runnable
    for system, (names, feed) in OTHERS.items():                             # what each of the two machines left
        folder = tree / "packaging" / "out" / "others" / f"packages-{system}"  # as the workflow brings it
        folder.mkdir(parents=True)                                           # its own
        for name in (*names, feed):                                          # its packages, its feed's file
            (folder / name).write_text(f"{name}, made up\n", encoding="utf-8")  # told apart by their bytes
        sums = [f"{hashlib.sha256((folder / n).read_bytes()).hexdigest()}  {n}\n" for n in names]  # as native.py writes
        (folder / "SHA256SUMS").write_text("".join(sums), encoding="utf-8")  # beside them
    return tree                                                              # where the script lives


def run(tmp_path: Path, tree: Path, *, repository: str = "Asynchronousx/HAIDES", feed: bool = True):
    """The script run with the workflow's three variables; (its result, the stand-ins' record as lines)."""
    record = tmp_path / "record"                                             # every stand-in call
    record.write_text("", encoding="utf-8")                                  # empty at the start
    env = {"PATH": f"{tmp_path / 'bin'}:/usr/bin:/bin", "RECORD": str(record), "REAL_PYTHON": sys.executable,
           "NAMES": " ".join(NAMES), "WITH_FEED": "yes" if feed else "no", "GITHUB_REF_NAME": "v0.1.0",
           "GITHUB_REPOSITORY": repository, "GH_TOKEN": "made-up", "HOME": str(tmp_path)}  # nothing of the host's
    done = subprocess.run([str(tree / "tools" / "ci_release.sh")], env=env, capture_output=True, text=True,
                          timeout=60, check=False)                           # by its path, as the workflow runs it
    return done, record.read_text(encoding="utf-8").splitlines()             # its result; the calls


def test_the_draft_carries_the_three_systems_and_each_feed_file_by_its_plain_name(tmp_path):
    # Catches: a draft without a system's packages or its feed's file (no installed copy there could find the release),
    # or one that uploads a file under a label (`file#label`), so its name would not be the one the feed is asked by.
    tree = scratch(tmp_path)                                                 # with what the two machines left
    done, calls = run(tmp_path, tree)                                        # the whole script
    assert done.returncode == 0, done.stderr                                 # passed
    uploaded = [line[3:] for line in calls if line.startswith("gh ")]        # the draft's command, word by word
    assert uploaded == ["release", "create", "v0.1.0", "--repo", "Asynchronousx/HAIDES", "--draft", "--verify-tag",
                        "--title", "v0.1.0", "SHA256SUMS", *NAMES, "HAIDES-0.1.0-macos-arm64.dmg",
                        "HAIDES-0.1.0-macos-arm64.zip", "HAIDES-0.1.0-windows-x64-setup.exe",
                        "HAIDES-0.1.0-windows-x64.zip", "latest-linux.yml", "latest-mac.yml", "latest.yml"], uploaded
    assert not [word for word in uploaded if "#" in word]                    # no label on any asset
    listed = (tree / "packaging" / "out" / "packages" / "SHA256SUMS").read_text(encoding="utf-8").splitlines()  # one list
    assert [line.split()[1] for line in listed] == uploaded[10:17]           # every package, once, in the draft's order


@pytest.mark.parametrize("gone", ["packages-macos/latest-mac.yml", "packages-windows/latest.yml"])
def test_a_system_that_is_missing_stops_before_any_build(tmp_path, gone):
    # Catches: a release that holds two systems of the three, or packages that no installed copy would hear of.
    tree = scratch(tmp_path)                                                 # both there
    (tree / "packaging" / "out" / "others" / gone).unlink()                  # not built, or not as a release
    done, calls = run(tmp_path, tree)                                        # the script
    assert done.returncode != 0 and gone in done.stderr, done.stderr         # stopped, named
    assert [line for line in calls if not line.startswith("python3 tools/product.py")] == [], calls  # nothing built


def test_a_package_that_is_not_the_one_its_machine_built_stops_before_any_build(tmp_path):
    # Catches: a file cut off on its way between two machines, published with the sum of the whole one.
    tree = scratch(tmp_path)                                                 # both whole
    package = tree / "packaging" / "out" / "others" / "packages-windows" / "HAIDES-0.1.0-windows-x64.zip"  # one
    package.write_text("cut off", encoding="utf-8")                          # other bytes
    done, calls = run(tmp_path, tree)                                        # the script
    assert done.returncode != 0 and package.name in done.stdout, done.stdout  # stopped, named by the check
    assert [line for line in calls if not line.startswith("python3 tools/product.py")] == [], calls  # nothing built


def test_with_no_feed_file_the_script_stops_before_gh(tmp_path):
    # Catches: a draft made without the feed file, to be published as it is.
    done, calls = run(tmp_path, scratch(tmp_path), feed=False)               # the build left none
    assert done.returncode != 0 and "latest-linux.yml" in done.stderr, done.stderr  # stopped, said
    assert not [line for line in calls if line.startswith("gh ")]            # the draft never asked for


def test_another_repository_than_the_feeds_stops_before_any_build(tmp_path):
    # Catches: a draft made in a fork or a renamed repository while the feed inside the packages names another one,
    # so the published release would never be what the installed copies ask for.
    tree = scratch(tmp_path)                                                 # product.json names Asynchronousx/HAIDES
    done, calls = run(tmp_path, tree, repository="Asynchronousx/Other")      # the workflow's repository differs
    assert done.returncode != 0 and "Asynchronousx/HAIDES" in done.stderr, done.stderr  # stopped, both named
    assert [line for line in calls if not line.startswith("python3 tools/product.py")] == [], calls  # nothing built
    done, calls = run(tmp_path, tree, repository="asynchronousx/haides")     # the same, in another letter case
    assert done.returncode == 0 and any(line.startswith("gh ") for line in calls), done.stderr  # accepted


def test_an_empty_or_malformed_repository_stops_before_any_build(tmp_path):
    # Catches: a release script that goes on when product.json names no repository, or one of another form.
    for index, repository in enumerate(("", f"{HOME}/")):                    # empty; a trailing slash
        root = tmp_path / str(index)                                         # a scratch of its own
        root.mkdir()                                                         # made
        done, calls = run(root, scratch(root, repository))                   # the script
        assert done.returncode != 0, repository                              # stopped
        assert [line for line in calls if not line.startswith("python3 tools/product.py")] == [], calls  # nothing built

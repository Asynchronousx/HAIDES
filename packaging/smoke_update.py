"""The update's proof, on the host: `python packaging/smoke_update.py [build]
[containers [<proof>…]] [host]` (no word: build, then containers; the host run only when asked by name).

- `build`: a free loopback port chosen once (kept in `packaging/out/update/feed-port`; it is built into the feed);
  test builds by `packaging/build.py` (its test-only options; the frozen backend must be there): N (`pyproject.toml`'s
  version) and N+1 (its patch number plus one), both with the feed `http://127.0.0.1:<port>/`, the three targets one run
  each; and N's deb and rpm again with a copy of `product.json` whose `homepage` is a release page of the smoke's own.
  Then the feeds' folders under `packaging/out/update/feeds/`: N+1's AppImage, deb or rpm with its own
  `latest-linux.yml`, and the AppImage altered by one byte (its checksum not).
- `containers`: each proof in a `podman run --rm --init --network=none` of a smoke image (the AppImage's
  `smoke-appimage-fedora`; the deb's `smoke-deb-jammy`, the rpm's `smoke-rpm-fedora`, where the test build is installed
  over the image's own package at the container's start, then the proof runs as `smoke` through `runuser`); the
  worktree and `packaging/out` read-only, no capability added; `smoke_update_app.py` inside, on the build image's
  interpreter copied under `packaging/out/cache` (`smoke_backend.py` makes it). Each proof's output is kept in
  `packaging/out/update/logs/<proof>.log`.
- `host`: the one run on this host, under FUSE: the AppImage proof with N's file in a folder of the run's own, its
  runtime mounting it, `env -i` with a PATH of `/usr/bin`, the run's own HOME and XDG folders, no display, every host
  name but the loopback unresolvable, the feed on the port built into N (it must be free), every pid of both trees
  checked gone and no AppImage mount left. The person's own app, its port and its files are never touched.
Exit code: the number of proofs that failed (a build that fails: its code).
"""
from __future__ import annotations

import importlib.util                                                        # tools/product.py, by its path
import json                                                                  # product.json's copy
import os                                                                    # hard links
import shutil                                                                # the altered copy
import socket                                                                # a free port
import subprocess                                                            # build.py, podman, the host run
import sys                                                                   # the exit code
import tempfile                                                              # the host run's own folder
from pathlib import Path                                                     # the tree

REPO = Path(__file__).resolve().parents[1]                                   # the repository's root
OUT = REPO / "packaging" / "out"                                             # the build's output
UPDATE = OUT / "update"                                                      # the test builds and the feeds
PYTHON = "/out/cache/smoke-python/bin/python3"                               # the build image's interpreter, copied
APP = "/src/packaging/smoke_update_app.py"                                   # the proofs, as a container sees them
PAGE = "https://release-page.test/ade"                                       # the smoke's own release page (RFC 2606)
IMAGES = {"appimage": "localhost/ade-build:smoke-appimage-fedora", "deb": "localhost/ade-build:smoke-deb-jammy",
          "rpm": "localhost/ade-build:smoke-rpm-fedora"}                     # the build's smoke images
# Over the image's own package, as a person does it, so that each proof starts by `/usr/bin/<slug>` after an update: the
# old rpm's removal script runs after the new one's install script and takes that command away; `rpm-after-update.sh`
# puts it back. No signature check (the packages carry none, a non-goal on Linux; dnf asks none of a local file either)
INSTALL = {"deb": "dpkg -i {file} > /tmp/install.log 2>&1",
           "rpm": "rpm -U --replacepkgs --nosignature {file} > /tmp/install.log 2>&1"}


def said(text: str) -> None:
    """One line of the smoke's report."""
    print(f"smoke-update: {text}", flush=True)                               # read as it comes


def versions() -> tuple[str, str]:
    """N (pyproject.toml's version) and N+1 (its patch number plus one)."""
    spec = importlib.util.spec_from_file_location("tools_product", REPO / "tools" / "product.py")
    product = importlib.util.module_from_spec(spec)                          # tools/ is no package
    spec.loader.exec_module(product)                                         # its readers
    n = product.read_version(REPO / "pyproject.toml")                        # x.y.z
    major, minor, patch = n.split(".")                                       # its three numbers
    return n, f"{major}.{minor}.{int(patch) + 1}"                            # N, N+1


def free_port() -> int:
    """A port of the loopback nobody holds now."""
    with socket.socket() as probe:                                           # a TCP socket
        probe.bind(("127.0.0.1", 0))                                         # any port
        return probe.getsockname()[1]                                        # its number


def feed_port() -> int:
    """The feed's port, chosen once and kept (it is built into N and N+1)."""
    kept = UPDATE / "feed-port"                                              # beside the builds
    if not kept.exists():                                                    # the first build
        UPDATE.mkdir(parents=True, exist_ok=True)                            # the folder
        kept.write_text(f"{free_port()}\n", encoding="utf-8")                # chosen now
    return int(kept.read_text().strip())                                     # the same for every proof


def build_py(*options: str) -> int:
    """`packaging/build.py packages` with test-only options; its exit code."""
    line = [sys.executable, "-I", str(REPO / "packaging" / "build.py"), "packages", *options]  # the build's entry
    said("build: " + " ".join(options))                                     # which one
    return subprocess.run(line, check=False).returncode                      # its code


def step_build() -> int:
    """N and N+1 with the loopback feed; N's deb and rpm with the smoke's own release page; then the feeds."""
    n, n1 = versions()                                                       # 0.1.0, 0.1.1
    feed = f"http://127.0.0.1:{feed_port()}/"                                # built into both
    page = UPDATE / "product-page.json"                                      # a copy of product.json
    fields = json.loads((REPO / "product.json").read_text(encoding="utf-8"))  # the product's one file
    # Another page, and no repository (one named would be opened in its place)
    page.write_text(json.dumps({**fields, "homepage": PAGE, "repository": ""}, indent=2) + "\n", encoding="utf-8")
    for options in (["--feed", feed, "--version", n], ["--feed", feed, "--version", n1],
                    ["--feed", feed, "--version", n, "--targets", "deb,rpm", "--product", str(page)]):
        code = build_py(*options)                                            # one test build
        if code:                                                             # failed
            return code                                                      # its code
    return feeds(n1)                                                         # the feeds' folders


def linked(source: Path, target: Path) -> None:
    """`target` made a hard link of `source` (no copy of 150 MB), replacing an older one."""
    target.unlink(missing_ok=True)                                           # an older build's
    os.link(source, target)                                                  # the same bytes


def feeds(n1: str) -> int:
    """Each feed's folder: N+1's file and its own `latest-linux.yml`; the AppImage altered by one byte."""
    built = UPDATE / f"{n1}-feed"                                            # N+1's test build
    files = {"appimage": f"HAIDES-{n1}-x86_64.AppImage", "deb": f"HAIDES_{n1}_amd64.deb", "rpm": f"HAIDES-{n1}.x86_64.rpm"}
    for kind, name in files.items():                                         # one feed each
        folder = UPDATE / "feeds" / kind                                     # its folder
        folder.mkdir(parents=True, exist_ok=True)                            # made once
        linked(built / name, folder / name)                                  # N+1's file
        (folder / "latest-linux.yml").write_bytes((built / f"latest-linux-{kind}.yml").read_bytes())  # its feed file
    altered = UPDATE / "feeds" / "altered"                                   # the altered AppImage's feed
    altered.mkdir(parents=True, exist_ok=True)                               # made once
    target = altered / files["appimage"]                                     # the same name
    target.unlink(missing_ok=True)                                           # an older one
    shutil.copyfile(built / files["appimage"], target)                       # a real copy
    with open(target, "r+b") as stream:                                      # one byte changed
        stream.seek(target.stat().st_size // 2)                              # in the middle
        byte = stream.read(1)                                                # as it is
        stream.seek(-1, 1)                                                   # back
        stream.write(bytes([byte[0] ^ 0xFF]))                                # flipped
    (altered / "latest-linux.yml").write_bytes((built / "latest-linux-appimage.yml").read_bytes())  # the true checksum
    said(f"feeds ready under {UPDATE.relative_to(REPO)}/feeds (appimage, altered, deb, rpm)")
    return 0                                                                 # done


def release_page() -> str:
    """The page a system package built from the real `product.json` opens for an update: the latest release of
    the repository it names, or "" when it names none (the proof then expects the words for no page). The two
    `-one-feed` proofs check a deb and an rpm against the AppImage run's feed file, the ONE file a release
    publishes for the three packages: a system package reads the version alone."""
    repository = json.loads((REPO / "product.json").read_text(encoding="utf-8")).get("repository", "")  # as written
    return f"{repository}/releases/latest" if repository else ""             # the release's page, or none


def proofs() -> dict[str, tuple[str, str, list[str]]]:
    """Each container proof: its image, the test build installed first (or none), its arguments."""
    n, n1 = versions()                                                       # 0.1.0, 0.1.1
    port, image = str(feed_port()), f"/out/update/{n}-feed/HAIDES-{n}-x86_64.AppImage"  # N's file
    feeds_dir = "/out/update/feeds"                                          # as a container sees them
    common = ["--port", port, "--version", n1]                               # every proof's
    system = ["system", "--app", "/usr/bin/haides", *common]                 # the installed command
    page = release_page()                                                    # the real product's release page, or none
    opened = ["--expect", "page", "--page", page] if page else []            # the answer a system package gives
    return {
        "appimage": ("appimage", "", ["appimage", "--app", image, "--feed", f"{feeds_dir}/appimage",
                                      "--next", f"{feeds_dir}/appimage/HAIDES-{n1}-x86_64.AppImage", *common]),
        "altered": ("appimage", "", ["altered", "--app", image, "--feed", f"{feeds_dir}/altered", *common]),
        "hang": ("appimage", "", ["hang", "--app", image, *common]),
        "nofeed": ("appimage", "", ["nofeed", "--app", f"/out/packages/HAIDES-{n}-x86_64.AppImage", *common]),
        "deb": ("deb", f"/out/update/{n}-feed/HAIDES_{n}_amd64.deb", [*system, "--feed", f"{feeds_dir}/deb", *opened]),
        "deb-one-feed": ("deb", f"/out/update/{n}-feed/HAIDES_{n}_amd64.deb",
                         [*system, "--feed", f"{feeds_dir}/appimage", *opened]),  # the AppImage run's feed file
        "deb-page": ("deb", f"/out/update/{n}-feed-product-page/HAIDES_{n}_amd64.deb",
                     [*system, "--feed", f"{feeds_dir}/deb", "--expect", "page", "--page", PAGE]),
        "rpm": ("rpm", f"/out/update/{n}-feed/HAIDES-{n}.x86_64.rpm", [*system, "--feed", f"{feeds_dir}/rpm", *opened]),
        "rpm-one-feed": ("rpm", f"/out/update/{n}-feed/HAIDES-{n}.x86_64.rpm",
                         [*system, "--feed", f"{feeds_dir}/appimage", *opened]),  # the AppImage run's feed file
        "rpm-page": ("rpm", f"/out/update/{n}-feed-product-page/HAIDES-{n}.x86_64.rpm",
                     [*system, "--feed", f"{feeds_dir}/rpm", "--expect", "page", "--page", PAGE]),
    }


def contained(name: str, kind: str, package: str, args: list[str]) -> int:
    """One proof in a throwaway container: no network, read-only mounts; a package installed first as the container's
    root, then the proof as `smoke`; its output kept in packaging/out/update/logs/<name>.log."""
    inner = [PYTHON, "-I", APP, *args]                                       # the proof
    user, command = "smoke", inner                                           # an AppImage: smoke from the start
    if package:                                                              # a deb or an rpm: installed first
        install = INSTALL[kind].format(file=package)                         # over the image's own package
        user, command = "root", ["sh", "-c", f"{install} || {{ tail -5 /tmp/install.log; exit 9; }}; "
                                 'exec runuser -u smoke -- "$@"', "sh", *inner]  # then as smoke
    line = ["podman", "run", "--rm", "--init", "--http-proxy=false", "--network=none", "--security-opt",
            "label=disable", "--user", user, "-v", f"{REPO}:/src:ro", "-v", f"{OUT}:/out:ro", IMAGES[kind], *command]
    logs = UPDATE / "logs"                                                   # beside the builds
    logs.mkdir(parents=True, exist_ok=True)                                  # made once
    with open(logs / f"{name}.log", "w", encoding="utf-8") as log:           # the whole output
        code = subprocess.run(line, stdout=log, stderr=subprocess.STDOUT, check=False, timeout=900).returncode
    for text in (logs / f"{name}.log").read_text(errors="replace").splitlines():  # its report
        if text.startswith(("smoke-app:", "smoke-update:")):                 # the proof's own lines
            print(f"  {name}: {text}", flush=True)                           # said
    said(f"{name}: exit code {code}")                                        # the verdict
    return code                                                              # 0 when it passed


def step_containers(names: list[str]) -> int:
    """The container proofs asked (all when none); the number that failed."""
    table = proofs()                                                         # every proof
    failed = [name for name in (names or list(table)) if contained(name, *table[name])]  # each in turn
    said(f"containers: {len(names or table) - len(failed)} of {len(names or table)} passed; failed: {failed}")
    return len(failed)                                                       # 0 when all passed


def step_host() -> int:
    """The one run on this host under FUSE: the AppImage proof in an emptied environment, its own folders."""
    n, n1 = versions()                                                       # 0.1.0, 0.1.1
    port = feed_port()                                                       # built into N
    try:
        with socket.socket() as probe:                                       # still free on this host?
            probe.bind(("127.0.0.1", port))                                  # bound and released at once
    except OSError:                                                          # taken by something else
        said(f"host: the feed's port {port} is taken on this host: not run")  # said
        return 1                                                             # not proven
    work = Path(tempfile.mkdtemp(prefix="host-", dir=UPDATE))                # the run's own folder
    tmp = Path(tempfile.mkdtemp(prefix="ade-up-", dir="/tmp"))               # its TMPDIR: a short path (a socket's)
    venv = REPO / ".venv" / "bin" / "python"                                 # the worktree's own interpreter
    line = ["/usr/bin/env", "-i", "PATH=/usr/bin", f"HOME={work}/home", "/usr/bin/timeout", "900", str(venv), "-I",
            str(REPO / "packaging" / "smoke_update_app.py"), "appimage", "--host", "--work", str(work),
            "--app", str(UPDATE / f"{n}-feed" / f"HAIDES-{n}-x86_64.AppImage"), "--feed", str(UPDATE / "feeds" / "appimage"),
            "--next", str(UPDATE / "feeds" / "appimage" / f"HAIDES-{n1}-x86_64.AppImage"), "--port", str(port),
            "--version", n1, "--tmp", str(tmp)]                              # nothing of this shell's environment
    said(f"host: the AppImage proof under FUSE, in {work.relative_to(REPO)} (TMPDIR {tmp})")  # where
    code = subprocess.run(line, check=False).returncode                      # its report on this output
    left = sorted(p.name for p in tmp.iterdir())                             # what the runtime and Chromium left
    if not left:                                                             # emptied by their owners
        tmp.rmdir()                                                          # the empty folder goes
    said(f"host: exit code {code}; TMPDIR {'removed, it was empty' if not left else f'NOT empty, kept: {left}'}")
    return code or int(bool(left))                                           # 0 when it passed and left nothing


def main(argv: list[str]) -> int:
    """`build`, `containers [<proof>…]`, `host`, in the order given; none: build, then containers."""
    words = argv or ["build", "containers"]                                  # the default
    steps = [w for w in words if w in ("build", "containers", "host")]       # the steps
    names = [w for w in words if w not in steps]                             # the proofs named
    unknown = [w for w in names if w not in proofs()]                        # neither
    if unknown:                                                              # a wrong word
        said(f"unknown: {unknown}; proofs: {sorted(proofs())}")              # said
        return 2                                                             # refused
    failed = 0                                                               # proofs that failed
    for step in steps:                                                       # in order
        code = step_build() if step == "build" else step_containers(names) if step == "containers" else step_host()
        if step == "build" and code:                                         # no build: nothing to prove
            return code                                                      # its code
        failed += code if step == "containers" else int(bool(code))          # counted
    return failed                                                            # 0 when all passed


if __name__ == "__main__":                                                   # on the host
    sys.exit(main(sys.argv[1:]))                                             # the number that failed

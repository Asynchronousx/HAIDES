"""The packaging build's steps that run INSIDE the build image, never on the host: started by
`packaging/build.py` as `python3 -I /src/packaging/build_inside.py <step> …` in a `podman run --rm` that sees the
worktree read-only at /src and the output folder at /out.

- `lock`: resolve PyInstaller (`requirements.in`) and the app's three libraries (`pyproject.toml`) under
  `constraints.txt`, wheels only, and write `/out/lock/requirements.txt` with one hash per wheel; resolve
  `package.json` into `/out/lock/package-lock.json`. Run in the image's `base` stage.
- `backend`: freeze the backend with `packaging/backend.spec` into `/out/dist/backend`; beside it, its manifest
  (every path, its kind, mode, size and hash), its listing (the modules in its archive, headed by the executable's
  hash) and its glibc floor. With a manifest of a previous run made from the same inputs (a hash of `ade/`, the spec,
  the entry and the requirements), the file lists are compared (they must be equal) and the bytes observed.
- `packages <slug> <version> [<output> <targets> <feed|nofeed>]`: the app at /app copied to /out/work/app (its
  `test/` and `node_modules/` left out) and, only when its `package.json` declares `dependencies`, those installed
  there from its lockfile (`npm ci --omit=dev --ignore-scripts --no-audit --no-fund`, npm's cache under /out/cache/npm);
  then `electron-builder` over that copy with `/out/work/builder-config.json`, `--publish never` (one
  run, or with a feed one run a target, the AppImage first, each from a fresh `linux-unpacked`, its
  `latest-linux.yml` kept as `latest-linux-<target>.yml`); the artifacts named, `SHA256SUMS` beside them; then
  `inspect_packages.py` on them.
"""
from __future__ import annotations

import hashlib                                                               # hashes
import importlib.util                                                        # tools/product.py, by its path
import json                                                                  # the app's manifest, the configuration
import os                                                                    # modes, links
import re                                                                    # glibc versions, wheel names
import shutil                                                                # the npm work folder
import subprocess                                                            # the tools
import sys                                                                   # this interpreter, the exit code
import tempfile                                                              # throwaway folders of the container
from pathlib import Path                                                     # the tree
from typing import Sequence                                                  # how npm is started

SRC, OUT = Path("/src"), Path("/out")                                        # the worktree (read-only), the output
APP, COPY = Path("/app"), Path("/out/work/app")                              # the app (read-only); the copy built
BUILDER_NAMES = {"appimage": "AppImage", "deb": "deb", "rpm": "rpm"}         # the builder's names of the targets
DIST, FOLDER = OUT / "dist", OUT / "dist" / "backend"                        # the frozen folder; its executable `ade`
LEXER = "pygments.lexers.python"                                             # a lexer Pygments imports by name
# The hashed file's first two lines
LOCK_HEAD = ("# Written by `packaging/build.py lock`: requirements.in and pyproject.toml's\n"
             "# dependencies, resolved under constraints.txt, wheels only, one hash per wheel. Do not edit.\n")


def run(argv: list[str], cwd: str | Path = "/tmp", env: dict[str, str] | None = None) -> int:
    """`argv` in `cwd`, its output passed through; its exit code. `env` is its environment (None: this one's)."""
    print("inside: $ " + " ".join(str(a) for a in argv), flush=True)         # what runs
    # Run, never raising: the exit code is read
    return subprocess.run([str(a) for a in argv], cwd=str(cwd), env=env, check=False).returncode


def product_module():
    """`/src/tools/product.py`, loaded from its file."""
    # Where tools/product.py is, as a module spec
    spec = importlib.util.spec_from_file_location("tools_product", SRC / "tools" / "product.py")
    loaded = importlib.util.module_from_spec(spec)                           # not run yet
    sys.modules[spec.name] = loaded                                          # registered while it runs
    spec.loader.exec_module(loaded)                                          # its functions defined
    return loaded                                                            # the readers


def sha256(path: Path) -> str:
    """The SHA-256 of a file, in hex."""
    digest = hashlib.sha256()                                                # streamed
    with open(path, "rb") as stream:                                         # read in parts
        for part in iter(lambda: stream.read(1 << 20), b""):                 # 1 MB at a time
            digest.update(part)                                              # added
    return digest.hexdigest()                                                # hex


def lock() -> int:
    """`/out/lock/requirements.txt` (hashed) and `/out/lock/package-lock.json`."""
    wanted = [line.strip() for line in (SRC / "packaging" / "requirements.in").read_text().splitlines()
              if line.strip() and not line.startswith("#")]                  # PyInstaller
    wanted += product_module().read_dependencies(SRC / "pyproject.toml")     # the app's three libraries
    wheels, target = Path(tempfile.mkdtemp(prefix="wheels-")), OUT / "lock"  # the container's own; the result
    target.mkdir(parents=True, exist_ok=True)                                # under /out
    code = run([sys.executable, "-m", "pip", "download", "--cache-dir", "/out/cache/pip", "--only-binary", ":all:",
                "--dest", wheels, "-c", SRC / "constraints.txt", *wanted])   # every dependency, resolved
    if code:                                                                 # resolution failed
        return code                                                          # nothing written
    rows = sorted(wheel_row(path) for path in wheels.glob("*.whl"))          # (name, version, hash)
    # One `name==version` line per wheel, continued by its hash
    text = LOCK_HEAD + "".join(f"{n}=={v} \\\n    --hash=sha256:{h}\n" for n, v, h in rows)
    (target / "requirements.txt").write_text(text, encoding="utf-8")         # the hashed file
    npm = Path(tempfile.mkdtemp(prefix="npm-"))                              # package.json alone, resolved there
    shutil.copy(SRC / "packaging" / "package.json", npm)                     # the manifest
    # package.json resolved into a lockfile, no script run, nothing installed
    code = run(["npm", "install", "--package-lock-only", "--ignore-scripts", "--no-audit", "--no-fund"], npm)
    if code == 0:                                                            # resolved
        shutil.copy(npm / "package-lock.json", target)                       # the lockfile
    return code                                                              # npm's


def wheel_row(path: Path) -> tuple[str, str, str]:
    """A wheel's normalized name (PEP 503), its version and its SHA-256, from its file name and bytes."""
    name, version = path.name.split("-")[:2]                                 # `name-version-…whl`
    return re.sub(r"[-_.]+", "-", name).lower(), version, sha256(path)       # normalized


def backend() -> int:
    """The frozen folder `/out/dist/backend`, then its manifest, listing and glibc floor; with the same inputs as the
    previous run (`inputs_hash`), the file list compared with that run's (gating) and the bytes (observed)."""
    inputs = inputs_hash()                                                   # what this run freezes
    was = (DIST / "backend.inputs").read_text().strip() if (DIST / "backend.inputs").exists() else ""  # the last run's
    before = read_manifest(DIST / "backend.manifest") if was == inputs else {}  # compared only with the same inputs
    # PyInstaller on the spec, its output and work folders under /out
    code = run([sys.executable, "-I", "-m", "PyInstaller", "--noconfirm", "--clean", "--log-level", "WARN",
                "--distpath", DIST, "--workpath", OUT / "work" / "pyinstaller", SRC / "packaging" / "backend.spec"])
    if code:                                                                 # PyInstaller failed
        return code                                                          # its code
    rows = manifest(FOLDER)                                                  # every path of the folder
    # The manifest beside the folder (never inside: it would ship)
    (DIST / "backend.manifest").write_text("".join(f"{r}\n" for r in rows), encoding="utf-8")
    listing = archive_listing(FOLDER / "ade")                                # the modules in its archive
    (DIST / "backend.listing").write_text(listing, encoding="utf-8")         # read by the smoke
    floor, where = glibc_floor(FOLDER)                                       # the highest GLIBC_ needed
    # The glibc floor, beside the folder
    (DIST / "backend.glibc").write_text(f"{floor} {where}\n", encoding="utf-8")
    print(f"inside: backend: {len(rows)} paths, glibc floor {floor} ({where}), "
          f"{sum(int(r.split()[2]) for r in rows if r.startswith('f '))} bytes")  # said
    (DIST / "backend.inputs").write_text(inputs + "\n", encoding="utf-8")   # for the next run
    if was and was != inputs:                                                # the sources moved meanwhile
        print("inside: backend: the inputs changed since the previous run: the file lists are not compared")
    return compare(before, read_manifest(DIST / "backend.manifest"))         # 0, or 1 on a different file list


def inputs_hash() -> str:
    """One hash of what the frozen folder is made from: every file of `ade/` (no cache), the spec, the row it reads, the
    entry and the hashed requirements; two runs are compared only when it is the same."""
    files = sorted(p for p in (SRC / "ade").rglob("*") if p.is_file() and "__pycache__" not in p.parts)  # the app
    files += [SRC / "packaging" / name for name in ("backend.spec", "systems.py", "entry/ade_backend.py", "requirements.txt")]
    digest = hashlib.sha256()                                                # over paths and contents
    for path in files:                                                       # in a stable order
        digest.update(f"{path.relative_to(SRC)} {sha256(path)}\n".encode())  # each one
    return digest.hexdigest()                                                # the fingerprint


def manifest(folder: Path) -> list[str]:
    """One line per path under `folder`, sorted: `<kind> <mode> <size> <hash or link target> <path>`."""
    rows = []                                                                # the lines
    for path in sorted(folder.rglob("*")):                                   # every path, in a stable order
        rel, mode = path.relative_to(folder), oct(path.lstat().st_mode & 0o7777)  # where; its permission bits
        if path.is_symlink():                                                # a link: its target
            rows.append(f"l {mode} 0 {os.readlink(path)} {rel}")             # kept as a link
        elif path.is_dir():                                                  # a folder
            rows.append(f"d {mode} 0 - {rel}")                               # no content
        else:                                                                # a file: its size and hash
            # A file: its size and hash
            rows.append(f"f {mode} {path.stat().st_size} {sha256(path)} {rel}")
    return rows                                                              # in order


def read_manifest(path: Path) -> dict[str, str]:
    """A manifest file as {path: its line}, or {} when there is none."""
    if not path.exists():                                                    # the first run
        return {}                                                            # nothing to compare
    lines = path.read_text(encoding="utf-8").splitlines()                    # one per path
    return {line.split(" ", 4)[4]: line for line in lines}                   # by its path


def compare(before: dict[str, str], after: dict[str, str]) -> int:
    """Said: whether the file lists of two runs are equal (1 when they differ) and how many files differ in bytes."""
    if not before:                                                           # the first run here
        print("inside: backend: no previous manifest to compare with")      # said
        return 0                                                             # nothing to compare
    if set(before) != set(after):                                            # another file list
        print(f"inside: backend: FILE LIST DIFFERS: only before {sorted(set(before) - set(after))[:10]}, "
              f"only after {sorted(set(after) - set(before))[:10]}")         # the first of each
        return 1                                                             # gating
    differ = [p for p in after if before[p] != after[p]]                     # same path, other bytes or mode
    print(f"inside: backend: file list equal to the previous run ({len(after)} paths); "
          f"{len(differ)} differ in bytes or mode: {differ[:10]}")           # observed, not gating
    return 0                                                                 # the list is what gates


def archive_listing(executable: Path, python: str | Path = sys.executable) -> str:
    """The modules in the executable's archive (PyInstaller's own archive viewer, run by `python`), one per line, headed
    by the executable's hash so that a reader can tell it belongs to that folder."""
    viewer = [str(python), "-I", "-m", "PyInstaller.utils.cliutils.archive_viewer", "--list", "--recursive",
              "--brief", str(executable)]                                    # the archive's table, recursively
    shown = subprocess.run(viewer, capture_output=True, text=True, check=True).stdout  # its names
    return f"# ade sha256 {sha256(executable)}\n{shown}"                     # headed


def glibc_floor(folder: Path) -> tuple[str, str]:
    """The highest `GLIBC_` version any ELF file of `folder` requires (`objdump -T`), and that file's path."""
    best, where = (0,), "-"                                                  # nothing found yet
    for path in sorted(p for p in folder.rglob("*") if p.is_file() and not p.is_symlink()):  # each file
        with open(path, "rb") as stream:                                     # its first bytes
            if stream.read(4) != b"\x7fELF":                                 # not an ELF file
                continue                                                     # skipped
        # Its dynamic symbols, with the glibc versions they need
        table = subprocess.run(["objdump", "-T", str(path)], capture_output=True, text=True).stdout
        for found in re.findall(r"GLIBC_([0-9.]+)", table):                  # every version it names
            version = tuple(int(p) for p in found.split("."))                # comparable
            if version > best:                                               # higher
                best, where = version, str(path.relative_to(folder))         # kept
    return "GLIBC_" + ".".join(str(p) for p in best), where                  # e.g. GLIBC_2.17


def app_copy(app: Path = APP, copy: Path = COPY, npm: Sequence[str] = ("npm",), env: dict[str, str] | None = None) -> int:
    """/app copied to /out/work/app without its `test/` and `node_modules/` (at its top), then, only when its
    `package.json` declares `dependencies`, those installed from its lockfile; npm's exit code, or 0. A native build
    (`native.py`) gives its own two folders, its own `npm` and that one's environment."""
    if copy.exists():                                                        # a previous build's copy
        shutil.rmtree(copy)                                                  # made again from /app
    top = {"test", "node_modules"}                                           # left out at the top only
    shutil.copytree(app, copy, ignore=lambda folder, names: [n for n in names if Path(folder) == app and n in top])
    manifest = json.loads((copy / "package.json").read_text(encoding="utf-8"))  # the app's own
    if not manifest.get("dependencies"):                                     # the stand-in: nothing to install
        print("inside: packages: the app declares no dependencies: nothing installed")  # said
        return 0                                                             # built as it is
    # The production dependencies exactly as the lockfile says, no install script run, no audit asked
    return run([*npm, "ci", "--omit=dev", "--ignore-scripts", "--no-audit", "--no-fund"], copy, env)


def builder_run(output: Path, targets: list[str], feed: bool) -> int:
    """One `electron-builder` run of `targets` from a fresh `linux-unpacked`; with a feed, its `latest-linux.yml` kept
    under the target's name (the next run writes its own)."""
    config = json.loads((OUT / "work" / "builder-config.json").read_text(encoding="utf-8"))  # build.py's
    config["linux"]["target"] = [t for t in config["linux"]["target"]
                                 if t["target"] in {BUILDER_NAMES[name] for name in targets}]  # this run's
    path = OUT / "work" / f"builder-config-{'-'.join(targets)}.json"         # beside it
    path.write_text(json.dumps(config, indent=2), encoding="utf-8")          # this run's configuration
    if (output / "linux-unpacked").exists():                                 # another run's, maybe with package-type
        shutil.rmtree(output / "linux-unpacked")                             # never carried into this one
    code = run(["electron-builder", "--projectDir", COPY, "--config", path, "--linux", "--x64",
                "--publish", "never"])                                       # never published
    if code == 0 and feed and (output / "latest-linux.yml").exists():        # this run's feed file
        (output / "latest-linux.yml").rename(output / f"latest-linux-{targets[0]}.yml")  # kept by its target
    return code                                                              # the builder's


def artifact_names(config: dict, version: str, targets: list[str]) -> list[str]:
    """The artifacts' names for `targets`, in the build's order: the builder's templates (`${productName}…`) filled with
    the product's name its written configuration `config` carries (a test build's own copy included)."""
    name = config["extraMetadata"]["productName"]                            # `HAIDES`, as the builder writes it
    names = {"appimage": f"{name}-{version}-x86_64.AppImage", "deb": f"{name}_{version}_amd64.deb",
             "rpm": f"{name}-{version}.x86_64.rpm"}                          # one per target
    return [names[t] for t in ("appimage", "deb", "rpm") if t in targets]   # in order


def packages(slug: str, version: str, output: str = "/out/packages", targets: str = "appimage,deb,rpm",
             feed: str = "nofeed") -> int:
    """The artifacts of the app at /app (a copy, with its production dependencies), `SHA256SUMS` beside them, then
    their inspection."""
    code = app_copy()                                                        # the copy built from
    if code:                                                                 # npm failed
        return code                                                          # its code
    where, wanted, fed = Path(output), targets.split(","), feed == "feed"    # the folder, the targets, a feed
    for run_targets in ([[t] for t in wanted] if fed else [wanted]):         # one run a target with a feed
        code = builder_run(where, run_targets, fed)                          # the builder
        if code:                                                             # it failed
            return code                                                      # its code
    config = json.loads((OUT / "work" / "builder-config.json").read_text(encoding="utf-8"))  # build.py's
    names = artifact_names(config, version, wanted)                          # the agreed names
    missing = [name for name in names if not (where / name).is_file()]       # the agreed names
    if missing:                                                              # another name, or none
        # Said: what is missing, and what is there
        print(f"inside: packages: missing {missing}; found {sorted(p.name for p in where.iterdir())}")
        return 1                                                             # refused
    sums = "".join(f"{sha256(where / name)}  {name}\n" for name in names)    # `sha256sum` format
    (where / "SHA256SUMS").write_text(sums, encoding="utf-8")                # beside them
    print(sums, end="")                                                      # said
    product = config["extraMetadata"]["productName"]                         # the files' first word
    return run([sys.executable, "-I", SRC / "packaging" / "inspect_packages.py", slug, version, where, targets, feed,
                product])                                                    # the packages, inspected


def main(argv: list[str]) -> int:
    """Dispatch one step; its exit code."""
    steps = {"lock": lambda: lock(), "backend": lambda: backend(),          # no argument
             "packages": lambda: packages(*argv[1:6])}                       # slug, version[, output, targets, feed]
    if not argv or argv[0] not in steps:                                     # not a step of this file
        print(f"usage: build_inside.py {'|'.join(steps)}", file=sys.stderr)  # said
        return 2                                                             # refused
    return steps[argv[0]]()                                                  # the step


if __name__ == "__main__":                                                   # in the image only
    sys.exit(main(sys.argv[1:]))                                             # the step's exit code

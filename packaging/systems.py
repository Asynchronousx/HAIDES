"""The ONE table of the systems the app is built on natively (`packaging/native.py`, run on the very system it builds
for: neither the freezer nor a signature can be made elsewhere). A row per system, data alone: what one system needs and
another does not is a value here, an empty one where there is nothing, and never a question asked in a step. A step
reads the row it is given and names no system.

The packages the project releases today are built in their container (`packaging/build.py`) and are not made here: that
system's row makes the unpacked folder alone, so that the steps the three share can be run without another machine.

Each archive fetched is pinned by the SHA-256 its publisher lists for it: python-build-standalone's `SHA256SUMS`, Node's
`SHASUMS256.txt`, Electron's own `checksums.json`. The interpreter and Node are the versions the container has
(`packaging/Containerfile`), so that every system freezes the same Python.

`builder` is the part of the builder's configuration that is this system's own, put beside the parts all share
(`packaging/electron-builder.json`). In it `{work}` is the build's work folder; the builder fills `${…}` itself.

Loaded by its path by `native.py` and by `backend.spec`; standard library only.
"""
from __future__ import annotations

import platform                                                              # this machine's processor
import sys                                                                   # this system
from dataclasses import dataclass, field                                     # a row
from typing import Any, Mapping                                              # the builder's part

PYTHONS = "https://github.com/astral-sh/python-build-standalone/releases/download/20261124/cpython-3.14.10%2B20261124-"
NODES = "https://nodejs.org/dist/v24.22.3/node-v24.22.3-"                    # both as the container pins them
ELECTRONS = "https://github.com/electron/electron/releases/download/v{version}/{name}"  # one zip a system
STRIPPED = "-install_only_stripped.tar.gz"                                   # the container's kind of archive
FUSES = "101100011"                                                          # Electron's switches as it ships them, on
                                                                             # every system: no build sets one


@dataclass(frozen=True)
class Fetched:
    """An archive of a publisher: its address, the SHA-256 it must have, and where in it the program lies."""
    url: str                                                                 # over https, a release's own file
    sha256: str                                                              # as the publisher lists it
    program: str                                                             # inside the unpacked archive


@dataclass(frozen=True)
class System:
    """What the build needs to know of one system."""
    name: str                                                                # how the build names it
    platform: str                                                            # `sys.platform` there
    machines: tuple[str, ...]                                                # `platform.machine()` there: one processor
    python: Fetched                                                          # the interpreter that is frozen
    node: Fetched                                                            # what runs npm and the builder
    npm: str                                                                 # npm's own script in Node's archive
    requirements: str                                                        # the hashed list in packaging/
    wheels: str                                                              # the platform its wheels are made for
    electron: str                                                            # its zip: `electron-v<x.y.z>-<this>.zip`
    flags: tuple[str, ...]                                                   # the builder's: system, processor, what
    folder: str                                                              # the app, unpacked, in the output
    window: str                                                              # the program a person opens, in it
    resources: str                                                           # the resources, in it
    fuses: str = ""                                                          # the file that carries Electron's switches,
                                                                             # where it is not the window's own
    texts: str = ""                                                          # where Electron's two licence texts lie
    texts_said: str = "beside the executable in each package"                # the same, as the notices say it
    backend: str = "ade"                                                     # the frozen program's name, no ending
    ending: str = ""                                                         # what the system adds to a program's name
    pins: tuple[str, ...] = ()                                               # packages it needs beyond the first's
    libraries: tuple[tuple[str, tuple[str, ...]], ...] = ()                  # (package, its files) no analysis finds
    own_name: bool = False                                                   # the frozen program says whose it is
    without: tuple[str, ...] = ()                                            # shared resources it has no use for
    icon: str = ""                                                           # its kind of icon file: `icns`, `ico`
    packages: tuple[str, ...] = ()                                           # the files a person is given
    feed: str = ""                                                           # what its window asks an update feed for,
                                                                             # by the updater's own name for the system
    unwanted: tuple[str, ...] = ()                                           # what the builder writes beside them unasked: taken away
    shared: tuple[str, ...] = ()                                             # parts of the container's configuration
    builder: Mapping[str, Any] = field(default_factory=dict)                 # the builder's part, its own


LINUX = System(
    name="linux", platform="linux", machines=("x86_64",),
    python=Fetched(PYTHONS + "x86_64-unknown-linux-gnu" + STRIPPED,
                   "73ee0629c19e9f87077f318cd50d7e703137c274479ce8e8fd5723e75c86c9bc", "python/bin/python3"),
    node=Fetched(NODES + "linux-x64.tar.gz", "061ec3e3062115705b56b51fa9cc330ab50d34b6969387d4e4b1a50c6809acc2",
                 "node-v24.22.3-linux-x64/bin/node"),
    npm="node-v24.22.3-linux-x64/lib/node_modules/npm/bin/npm-cli.js",
    requirements="requirements.txt", wheels="manylinux_2_28_x86_64", electron="linux-x64",  # the container's list
    flags=("--linux", "--x64", "--dir"),                                     # the folder alone: see above
    folder="linux-unpacked", window="{slug}", resources="resources",
    shared=("linux",),                                                       # as the container's packages are made
)
MACOS = System(
    name="macos", platform="darwin", machines=("arm64",),
    python=Fetched(PYTHONS + "aarch64-apple-darwin" + STRIPPED,
                   "81fca81fcc8a715288fd12286b66bbdaaf4a0db6818bc91826ddbcffae2ac2cf", "python/bin/python3"),
    node=Fetched(NODES + "darwin-arm64.tar.gz", "ff6e17d4874b76d272212b908cc020d6e815fba5a6c7eaaa06add725840307fd",
                 "node-v24.22.3-darwin-arm64/bin/node"),
    npm="node-v24.22.3-darwin-arm64/lib/node_modules/npm/bin/npm-cli.js",
    requirements="requirements-macos.txt", wheels="macosx_11_0_arm64", electron="darwin-arm64",
    flags=("--mac", "--arm64"), folder="mac-arm64/{name}.app", window="Contents/MacOS/{name}",
    resources="Contents/Resources", texts="Contents/Resources", texts_said="in the app's Contents/Resources folder",
    fuses="Contents/Frameworks/Electron Framework.framework/Versions/A/Electron Framework",  # its program is a stub
    pins=("macholib==1.16.4",),                                              # the freezer's own there
    without=("icon.png",), icon="icns",                                      # a bundle has its own; no window has one
    packages=("{name}-{version}-macos-arm64.dmg", "{name}-{version}-macos-arm64.zip"),
    feed="latest-mac.yml",
    unwanted=("{name}-{version}-macos-arm64.zip.blockmap",),                 # for a fetch by its differences: the app makes none
    builder={
        "mac": {"icon": "{work}/icon.icns", "category": "public.app-category.developer-tools",
                "artifactName": "${productName}-${version}-macos-${arch}.${ext}",
                "target": [{"target": "dmg", "arch": ["arm64"]}, {"target": "zip", "arch": ["arm64"]}],
                # Signed by nobody (ad hoc): this processor starts no program without a signature. The hardened runtime
                # wants every library signed by one team, and such a signature names none: the app would not start.
                "identity": "-", "hardenedRuntime": False, "gatekeeperAssess": False},
        "dmg": {"writeUpdateInfo": False, "sign": False},                    # a feed names the zip alone
    },
)
WINDOWS = System(
    name="windows", platform="win32", machines=("AMD64",),
    python=Fetched(PYTHONS + "x86_64-pc-windows-msvc" + STRIPPED,
                   "72d45d2d16c509293999550c684003b0411ab9ec6e473675d1df2af5be050790", "python/python.exe"),
    node=Fetched(NODES + "win-x64.zip", "e612af99f626ab415ea225af6bce5c971feb448cb5cae250bb1c3fa50c5f7d9f",
                 "node-v24.22.3-win-x64/node.exe"),
    npm="node-v24.22.3-win-x64/node_modules/npm/bin/npm-cli.js",
    requirements="requirements-windows.txt", wheels="win_amd64", electron="win32-x64",
    flags=("--win", "--x64"), folder="win-unpacked", window="{name}.exe", resources="resources",
    backend="{slug}", ending=".exe",                                         # its folder goes on a session's PATH, where
    own_name=True,                                                           # no script serves: the program is the name
    pins=("pefile==2024.8.26", "pywin32-ctypes==0.2.3", "pywinpty==3.1.2"),  # the freezer's two; the console's
    libraries=(("winpty", ("conpty.dll", "OpenConsole.exe")),),              # two files of it alone, never imported
    without=("icon.png",), icon="ico",                                       # the window takes the program's own icon
    packages=("{name}-{version}-windows-x64-setup.exe", "{name}-{version}-windows-x64.zip"),
    feed="latest.yml",
    builder={
        "win": {"icon": "{work}/icon.ico", "requestedExecutionLevel": "asInvoker",
                "artifactName": "${productName}-${version}-windows-${arch}.${ext}",
                "target": [{"target": "nsis", "arch": ["x64"]}, {"target": "zip", "arch": ["x64"]}]},
        # One person's installer: no question, no administrator, its files in that person's own folder; an entry in the
        # Start menu and none on the desktop; what the app has written stays when it is removed.
        "nsis": {"oneClick": True, "perMachine": False, "allowElevation": False, "packElevateHelper": False,
                 "createDesktopShortcut": False, "createStartMenuShortcut": True, "deleteAppDataOnUninstall": False,
                 "differentialPackage": False,                               # for a fetch by differences: the app makes none
                 "include": "/src/packaging/installer.nsh",                  # nor does it keep a copy of itself for one
                 "artifactName": "${productName}-${version}-windows-${arch}-setup.${ext}"},
    },
)
SYSTEMS = (LINUX, MACOS, WINDOWS)                                            # every row


def here(platform_name: str = sys.platform, machine: str | None = None) -> System:
    """The row of the system and the processor this runs on (a check gives another's); `LookupError`, with what there
    is, for any other."""
    found = platform.machine() if machine is None else machine               # `arm64`, `AMD64`, `x86_64`
    for system in SYSTEMS:                                                   # each row
        if system.platform == platform_name and found in system.machines:    # both agree
            return system                                                    # this one
    raise LookupError(f"nothing is built on {platform_name} {found}: only on "
                      + ", ".join(f"{s.platform} {s.machines[0]}" for s in SYSTEMS))

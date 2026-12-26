"""The builder's configuration of a native build (`native.py`): the parts every package shares, taken from the
container's own (`electron-builder.json` with the product's values, by `build.builder_config`), each place of the
container made this machine's, and the system's own part from its row in `systems.py`. Files are read here and none is
written; no process is started.
"""
from __future__ import annotations

from dataclasses import dataclass                                            # where things are
from pathlib import Path                                                     # files
from typing import Any                                                       # a configuration's values

import build                                                                 # packaging/build.py: what all share
from systems import System                                                   # a row

REPO = Path(__file__).resolve().parents[1]                                   # the repository's root
# The container's configuration of its own packages: here only the parts the row names
CONTAINER = ("linux", "appImage", "deb", "rpm", "toolsets")
NOTICES = "THIRD_PARTY_NOTICES.md"                                           # each system's package carries its own


@dataclass(frozen=True)
class Places:
    """The build's folders under its output: what is frozen, what is worked on, what is made."""
    out: Path                                                                # the build's own folder

    @property
    def dist(self) -> Path:
        """Where the freezer puts the folder `backend`."""
        return self.out / "dist"                                             # as in the container

    @property
    def work(self) -> Path:
        """What is made on the way: the window's copy, the icon, the notices, the configuration."""
        return self.out / "work"                                             # as in the container

    @property
    def packages(self) -> Path:
        """What a person is given, the unpacked app beside it."""
        return self.out / "packages"                                         # as in the container


def placed(value: Any, places: Places) -> Any:
    """A configuration, or a part of it, with the container's two mounts (`/src/…`, `/out/…`) as this machine's paths
    and `{work}` as the work folder."""
    if isinstance(value, dict):                                              # each of its values
        return {key: placed(part, places) for key, part in value.items()}    # its keys as they are
    if isinstance(value, (list, tuple)):                                     # each of its items
        return [placed(part, places) for part in value]                      # in order
    if not isinstance(value, str):                                           # a number, a truth, nothing
        return value                                                         # as it is
    for mount, folder in (("/src/", REPO), ("/out/", places.out)):           # the container's two
        if value.startswith(mount):                                          # one of its paths
            return str(folder / value[len(mount):])                          # as this system writes it
    return value.replace("{work}", str(places.work))                         # a file made on the way


def resources(shared: "list[dict]", system: System, places: Places) -> "list[dict]":
    """The files put in the app's resources: the shared ones but those the system has no use for, the notices being the
    text written for this system's package."""
    kept = [dict(item) for item in shared if item["to"] not in system.without]  # in the shared order
    for item in kept:                                                        # each one
        if item["to"] == NOTICES:                                            # what this package carries
            item["from"] = str(places.work / NOTICES)                        # written by the build
    return kept                                                              # for the builder


def configuration(system: System, values: "dict[str, str]", electron: Path, places: Places, feed: str = "") -> dict:
    """What the builder is given for `system`: `values` are the product's (`build.say_product`), `electron` is the zip
    of its Electron, fetched before, `feed` the address where its window looks for a newer version. With none `publish`
    stays null: no file of an update is written, and the window never asks."""
    config = build.builder_config(REPO / "shell", values, system.electron)   # refused without a pinned checksum
    for part in CONTAINER:                                                   # the container's packages
        if part not in system.shared:                                        # not made here
            config.pop(part, None)                                           # left out
    config = {**placed(config, places), "copyright": values["copyright"],    # what the system shows of it
              "electronDist": str(electron)}                                 # unpacked from here
    config.pop("electronDownload")                                           # nothing is fetched by the builder
    config["extraResources"] = resources(config["extraResources"], system, places)  # its own notices
    if feed:                                                                 # a release's, a test's
        config["publish"] = {"provider": "generic", "url": feed}             # plain files at one address, as the container's
    return {**config, **placed(dict(system.builder), places)}                # the system's part


def filled(text: str, values: "dict[str, str]") -> str:
    """A name of a row (`{name}-{version}-….zip`, `{slug}`) with the product's values."""
    return text.format(name=values["name"], slug=values["slug"], version=values["version"])  # the three there are

"""The scene `xdg_runtime` (`--scene xdg_runtime`): the backend's runtime folder (its control file and
its claim, `ade.lock`) is `$XDG_RUNTIME_DIR/haides` of the fake app's own environment, as the real app's is, so that two
fake apps, or a fake app and `ade` run in a test's process, meet in the one folder the test chose. Every other folder
stays under the app's own root; the test gives the child its environment, never its own as it is."""
from __future__ import annotations

import os                                                                    # the child's own environment
from dataclasses import replace                                              # the folders, one changed
from pathlib import Path                                                     # the app's folder

from ade.adapters import hosted                                              # the host's reader of the folders
from ade.adapters.control_file import ControlFile                            # the real adapter, over that folder


class _Runtime:
    """The fake environment with its runtime folder moved to `runtime`; everything else asked of it is its own."""

    def __init__(self, env, runtime: Path):
        """The environment it stands in for, and the runtime folder."""
        self._env, self._runtime = env, runtime                              # what it wraps; the one folder changed

    def app_dirs(self):
        """The same folders, the runtime one moved."""
        return replace(self._env.app_dirs(), runtime=self._runtime)          # the control file's and the claim's

    def __getattr__(self, name: str):
        """Any other method: the wrapped environment's."""
        return getattr(self._env, name)                                      # home, config_dir, pty_environment…


def prepare(adapters, root: Path) -> None:
    """The environment and the control file's adapter over the runtime folder the host reads."""
    env = _Runtime(adapters.env, hosted.env(os.environ).app_dirs().runtime)  # as the host reads it
    adapters.env, adapters.control = env, ControlFile(env)                   # the claim reads `adapters.env`

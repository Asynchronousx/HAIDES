"""A made-up environment rooted in a temporary folder: no variable of the real process is read."""
from __future__ import annotations

from pathlib import Path                                                     # folders

from ade.adapters.env import PTY_TERM, AppDirs, Env                          # the adapter it stands for

SHELL_PROGRAM = "/usr/bin/made-up-shell"                                     # never run: the ptys are fakes or `cat -v`


class FakeEnv:
    """Folders under `root`; a caller's session id when given; the home `root/home` unless another is given (a
    made-up home the fixtures' folders sit under, or one reached through a link of the fake disk)."""
    ADAPTER = Env                                                            # checked against it

    def __init__(self, root: Path, session_id: str | None = None, home: Path | None = None,
                 config: str | None = None):
        """`root` is a temporary folder of the test; nothing is created in it here. `config`: another account's config
        directory (`for_account`); None: the made-up default."""
        self._root, self._session_id = root, session_id                      # everything is derived from these
        self._home = root / "home" if home is None else home                 # the person's home, as the variable says
        self._config = config                                                # one more account's; None: the default's
        self.signed: tuple[str, ...] = ()                                    # credentials the start had, as a test sets them

    def config_dir(self) -> Path:
        """A made-up Claude Code config directory."""
        return self._root / "claude-config" if self._config is None else Path(self._config)  # where fixtures are

    def app_dirs(self) -> AppDirs:
        """The app's folders, each under the temporary root."""
        return AppDirs(config=self._root / "config" / "haides", data=self._root / "data" / "haides",
                       runtime=self._root / "runtime" / "haides", home=self._home)  # four made-up folders

    def extended(self, path: Path, room: int = 0) -> Path:
        """The path itself, as on the first host."""
        return path                                                          # no limit there

    def home(self) -> Path:
        """The made-up home, as the environment would give it."""
        return self._home                                                    # as given

    def caller_session_id(self) -> str | None:
        """The made-up caller, or None for «a script»."""
        return self._session_id                                              # as given

    def shell_program(self) -> str:
        """A made-up program: the fake pty records it, the fake composition's pty runs `cat -v` in its place."""
        return SHELL_PROGRAM                                                 # never the person's

    def temp_folders(self) -> tuple[str, ...]:
        """None beside the known ones, as on the first host."""
        return ()                                                            # `/tmp` and its like are known

    def shell_line(self) -> tuple[str, ...]:
        """That program as a login shell."""
        return (self.shell_program(), "-l")                                  # as the real one builds it

    def environment(self) -> dict[str, str]:
        """The made-up environment as a whole: a PATH and the home."""
        return {"PATH": "/usr/bin:/bin", "HOME": str(self._home)}            # nothing of the real process

    def pty_environment(self) -> dict[str, str]:
        """A small fixed environment: the two terminal names and a PATH; another account's config directory too."""
        own = {} if self._config is None else {"CLAUDE_CONFIG_DIR": self._config}  # nothing set for the default one
        return {"PATH": "/usr/bin:/bin", "HOME": str(self._home), **own, **PTY_TERM}  # nothing of the real process

    def for_account(self, folder: str) -> "Env":
        """The same made-up environment, for another account's config directory."""
        return FakeEnv(self._root, self._session_id, self._home, folder)     # one variable apart

    def credentials(self) -> tuple[str, ...]:
        """`signed`."""
        return self.signed                                                   # as a test sets them

"""What a person started before on the made-up accounts, as `starts.json` keeps it: Codex in one folder, with a model of
its own. Given after the scene that has the accounts."""
from pathlib import Path

from ade.model.starts import LastChoice, Starts                              # as the file holds it

STARTED = Starts((("/home/user/site", "codex"),), (("codex", LastChoice("gpt-5.5-codex", None)),))  # one start


def prepare(adapters, root: Path) -> None:
    """The file, written by an earlier run."""
    adapters.starts.starts = STARTED

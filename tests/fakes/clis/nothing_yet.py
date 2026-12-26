"""`--scene tests.fakes.clis.nothing_yet`: the first screen on a computer that has no Claude Code and where five other
coding CLIs can be added; nothing was ever listed or added. With Codex alone: `tests.fakes.clis.codex_alone`."""
from ade.model.record import Record                                          # what the app kept: nothing
from tests.fakes.clis.five_accounts import CLIS, USUAL, having               # the computer and its programs
from tests.fakes.scenes import no_claude                                     # what is missing


def with_clis(clis: "tuple[str, ...]"):
    """A scene's `prepare` with the programs of these CLIs on the computer."""
    def prepare(adapters, root) -> None:
        """No session anywhere, and no Claude Code."""
        having((USUAL,), usual="", clis=clis)(adapters, root)
        adapters.cli.entries, adapters.record.of(USUAL).record = [], Record(None, {})
        no_claude.prepare(adapters, root)
    return prepare


prepare = with_clis((*CLIS, "pi"))                                           # Codex, OpenCode, Antigravity, Pi, `your-cli`

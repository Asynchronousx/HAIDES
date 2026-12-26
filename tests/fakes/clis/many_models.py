"""`--scene tests.fakes.clis.many_models`: the accounts of `five_accounts` with Pi and `my-cli` beside them, each of
which answers another way when it is asked for its models: three in boxes and one that is set and that no list names
(Codex), four hundred of six providers (OpenCode), twelve of two (`work`), none and where they are set up (Antigravity),
a name to type (`your-cli`), a line that failed (Pi), no model at all (`my-cli`). What was used last is there as well.
"""
from pathlib import Path                                                     # the app's folder

from ade.model.cli_models import Model                                       # what a start can be given
from ade.model.model_list import NAME, NOTHING, ModelList                    # all of an account's
from ade.model.starts import LastChoice, Starts                              # what was used last
from ade.usecases.held_accounts import HeldAccounts                          # who makes the described CLIs' accounts
from tests.fakes.clis.five_accounts import AGY, CLIS, CODEX, MINE, OPENCODE, PI, USUAL, WORK, YOURS, having

HOSTS = ("my-server", "north", "openrouter", "small-ai", "together", "west")  # made-up providers, in a CLI's order
KINDS = ("coder", "chat", "vision", "large", "mini", "reasoner")             # and their models


def of(count: int, hosts: "tuple[str, ...]" = HOSTS) -> "tuple[Model, ...]":
    """So many models, spread over these providers, the ones of one provider together."""
    each = -(-count // len(hosts))                                           # as many for each
    return tuple(Model(f"{host}/{KINDS[n % 6]}-{n // 6 + 1}", f"{KINDS[n % 6]}-{n // 6 + 1}",
                       ("low", "high") if n % 6 == 5 else (), host) for host in hosts for n in range(each))[:count]


SET = Model("my-server/qwen-large", "qwen-large", (), "my-server")           # what a person has set
THREE = (SET, *(Model(word, word) for word in ("gpt-5.5", "gpt-5.5-codex", "gpt-5.4-mini")))
LISTS = {
    CODEX: ModelList(THREE, set=SET), OPENCODE: ModelList((SET, *of(399)), set=SET), WORK: ModelList(of(12, HOSTS[:2])),
    AGY: ModelList(silent=True, setup="agy login"), YOURS: ModelList(takes=NAME), MINE: ModelList(takes=NOTHING),
    PI: ModelList(failed="Pi could not be asked for its models: no answer from my-server:8080"),
}                                                                            # whose → what is known of them
USED = Starts((), ((OPENCODE, LastChoice("north/coder-2", None, ("north/coder-2", "west/mini-3", "west/gone-1"))),
                   (YOURS, LastChoice("qwen-coder", None, ("qwen-coder", "qwen-large")))))


def prepare(adapters, root: Path) -> None:
    """The accounts, then what each of them says of its models."""
    having((USUAL, WORK, CODEX, OPENCODE, AGY, YOURS, MINE, PI), clis=(*CLIS, MINE, PI))(adapters, root)
    adapters.starts.starts, make, work = USED, HeldAccounts.source, adapters.accounts.scripts["work"]

    def source(self, added, beside):
        """The same account with its answer."""
        one = make(self, added, beside)
        one.listed = LISTS[added.id]
        return one

    def own(source) -> None:
        """The second account of Claude Code, with twelve."""
        work(source)
        source.listed = LISTS[WORK]
    HeldAccounts.source, adapters.accounts.scripts["work"] = source, own

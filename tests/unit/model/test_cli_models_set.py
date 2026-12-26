"""Which model a described CLI has set for a start that names none (`model/cli_models_set`), read from what it prints of
its settings: the last of a list counts, and an agent's own model comes before the one of all. The texts are of the shape
that OpenCode 2.6.7 printed on 25 December 2026, with made-up names.
"""
import json                                                                  # what a CLI prints
from pathlib import Path                                                     # the app's own files

import pytest                                                                # one case for each

import ade                                                                   # where they lie
from ade.model.cli_description import DescriptionError, parse                # the reader of a CLI's file

OPENCODE = (Path(ade.__file__).parent / "clis" / "opencode.toml").read_text(encoding="utf-8")


def model(name: str, variant: str = "") -> dict:
    """A model as its settings write it."""
    return {"providerID": "local", "model": name, **({"variant": variant} if variant else {})}


def document(**info) -> dict:
    """A file of its settings."""
    return {"type": "document", "path": "/home/user/.config/opencode/opencode.json", "info": info}


FOLDER = {"type": "directory", "path": "/home/user/.config/opencode"}        # printed beside the files, and says nothing
AGENTS = {"build": {"model": model("b", "high")}, "plan": {"model": model("c")}, "docs": {"description": "made up"}}


@pytest.mark.parametrize("said, wanted", [
    ([], None),                                                              # nothing is set
    ([document(model=model("a")), FOLDER], ("local/a", ())),                 # one for all
    ([document(model=model("a")), document(model=model("d", "low"))], ("local/d", ("low",))),  # the project's
    ([document(model=model("a"), agents=AGENTS)], ("local/b", ("high",))),   # the usual agent's own
    ([document(agents=AGENTS), document(model=model("a"))], ("local/b", ("high",))),  # also before a later one of all
    ([document(agents=AGENTS), document(agents={"build": {"model": model("d")}})], ("local/d", ())),  # the project's
    ([document(model=model("a"), agents=AGENTS, default_agent="plan")], ("local/c", ())),  # another agent starts
    ([document(model=model("a"), agents=AGENTS), document(default_agent="plan")], ("local/c", ())),
    ([document(model=model("a"), agents=AGENTS, default_agent="docs")], ("local/a", ())),  # which has none of its own
    ([document(model=model("a"), agents=AGENTS, default_agent="none")], ("local/a", ())),  # one that is not there
    ([document(model=model("a"), agents={"build": "x"})], ("local/a", ())),  # a form nobody expects
], ids=["none", "all", "project", "agent", "agent first", "project's agent", "default", "default elsewhere", "without one",
        "unknown", "odd"])
def test_the_model_that_a_start_gets_there(said, wanted):
    # Catches: «Auto» that names another model than the CLI itself would take, perhaps another provider's (finding A14).
    found = parse(OPENCODE, "opencode").models.set_by.read(json.dumps(said))
    assert (found and (found.id, found.efforts)) == wanted


@pytest.mark.parametrize("old, new, key", [
    ('agents = "info.agents"\n', "", "models.set.agent.agents"),
    ('usual = "build"\n', "", "models.set.agent.usual"),
    ('usual = "build"', 'usual = "-x"', "models.set.agent.usual"),
    ('usual = "build"', 'usual = "build"\nother = "x"', "models.set.agent.other"),
])
def test_a_slip_in_an_agents_table_is_refused_by_its_key(old, new, key):
    # Catches: a file taken as good whose «Auto» then says nothing, or something else.
    assert old in OPENCODE
    with pytest.raises(DescriptionError) as error:
        parse(OPENCODE.replace(old, new, 1), "opencode")
    assert error.value.key == key

"""Who may call what (`model/may`): the window everything, a terminal of the person's own all but what is a person's
alone, the session that leads all that the person does with a session and with the list and that can be undone; any other
session a look."""
import pytest                                                                # every role on every command

from ade.model.command import Arg, Kind, Spec                                # a command of each kind
from ade.model.may import LISTS, LOOKS, TOUCHES, Role, refusal             # under test
from ade.usecases.commands import FAMILIES                                   # the real table

TABLE = {spec.name: spec for family in FAMILIES for spec in family.SPECS}    # every command there is
ACTS = ("start", "stop", "restart", "hide", "adopt", "rename", "pin", "move", "group", "ungroup", "group-set",
        "group-move", "restore", "palette", "font", "size", "corners", "style", "edge-peek", "zoom", "zoom-in",
        "zoom-out", "zoom-reset", "import-palette", "widths", "file-view", "markdown")   # they change something


def test_what_a_session_may_call_is_named_and_the_rest_is_refused():
    """Every command of the table is one of three: a look, an act, a person's; a new one has to be put in one."""
    # Catches: a command added later that any session may call because nobody thought of it.
    person = {name for name, spec in TABLE.items() if spec.kind is Kind.PERSON}
    lead = {name for name, spec in TABLE.items() if spec.kind is Kind.LEAD}
    assert not LOOKS & (person | lead | set(ACTS))
    assert set(TABLE) <= LOOKS | person | lead | set(ACTS)
    for name, spec in TABLE.items():
        assert (refusal(Role.SESSION, spec) is None) == (name in LOOKS), name


def test_the_window_calls_everything_and_a_terminal_all_but_what_is_a_persons():
    """`delete` among those: a program in a terminal looks like a person there."""
    for name, spec in TABLE.items():
        assert refusal(Role.WINDOW, spec) is None or spec.kind is Kind.LEAD, name
        assert (refusal(Role.TERMINAL, spec) is None) == (spec.kind is Kind.OPEN), name
    assert TABLE["delete"].kind is Kind.PERSON and refusal(Role.TERMINAL, TABLE["delete"])


THEIRS = {                                                                   # the person's, also while a session leads
    "deleting": {"delete", "forget", "forget-all"},
    "who leads": {"lead-on", "lead-yes", "lead-no", "lead-words", "setting"},
    "accounts": {"account", "account-add", "account-cancel", "account-default", "account-forget", "account-login", "account-logout", "account-rename"},
    "an answer to a session": {"trust", "reference", "dropped"},
    "Settings and the window's look": {
        "corners", "edge-peek", "file-view", "font", "import-palette", "markdown", "palette", "size", "style", "widths",
        "zoom", "zoom-in", "zoom-out", "zoom-reset"},
    "outside HAIDES": {"adopt", "bring", "first-offer", "folders", "open-default", "pick-folder", "resumable", "resume",
                       "agent-view", "agent-view-close", "shell", "open-shell", "end-shell"},
    "itself too": {"hide-all"},                                              # it would hide the lead as well
}


def test_the_lead_does_what_the_person_does_and_can_undo():
    """Every command of the table, by hand: one that is added is put in one of the two."""
    # Catches: a command added later that the lead may call, or may not, because nobody thought of it.
    theirs = set().union(*THEIRS.values())
    assert set(LISTS) | set(TOUCHES) == {
        "back", "carry", "group", "group-move", "group-set", "hide", "logs", "move", "out", "pin", "read", "rename",
        "restart", "restore", "select", "start", "stop", "ungroup"}
    for name, spec in TABLE.items():                                         # it gives back its own, and nothing else of that
        assert (refusal(Role.LEAD, spec) is None) == (name not in theirs), name
    assert refusal(Role.SESSION, TABLE["lead-off"]) and refusal(Role.TERMINAL, TABLE["lead-off"])
    assert theirs <= set(TABLE) and set(TOUCHES) <= set(TABLE)


@pytest.mark.parametrize("name", sorted(name for name, touch in TOUCHES.items() if touch.ends))
def test_the_lead_does_not_stop_restart_move_or_hide_itself(name):
    """It would end its own leading."""
    assert "never for yourself" in refusal(Role.LEAD, TABLE[name], itself=True)


INNER = ("spec", "role", "kind", "endpoint", "quiet period", "caller", "key")  # words of the code, not of the guide


def test_every_refusal_says_what_to_do_next():
    # Catches: a session that is told no, in words of the code, and nothing about whom to ask.
    said = {(role, name): refusal(role, spec) for name, spec in TABLE.items() for role in (Role.LEAD, Role.SESSION)}
    for (role, name), why in said.items():
        if why is not None:
            assert "tell the" in why or "The person lets" in why, (role, name, why)
            assert not [word for word in INNER if f" {word} " in f" {why.split(':', 1)[1]} "], why


def test_an_order_is_the_leads_alone():
    """Not a session's, not a terminal's, and the page has no use for it."""
    tell = Spec("made-up", Kind.LEAD, (Arg("session", "session"),), "made up")
    assert [refusal(role, tell) is None for role in Role] == [role is Role.LEAD for role in Role]

"""Which acts ask a person for a second press stands in the command table alone, with what that press does."""
from ade.model.command import spec_info                                      # an entry as the page reads it
from ade.usecases.commands import FAMILIES                                   # every family's entries

TWICE = {"restart": "restart", "delete": "delete", "hide": "hide", "hide-all": "hide all", "forget": "forget",
         "forget-all": "forget all", "agent-view-close": "remove", "account-logout": "sign out",
         "account-forget": "forget", "end-shell": "end the shell"}           # what cannot be taken back, or ends work


def test_what_cannot_be_taken_back_is_asked_twice_and_nothing_else_says_so():
    """Catches: an act that lost its question, or an entry that says it for every command."""
    listed = [spec_info(spec) for family in FAMILIES for spec in family.SPECS]  # as the page is told
    assert {info["name"]: info["twice"] for info in listed if "twice" in info} == TWICE

"""The account row's pure rule (`model/account.account_view`, `shown`): what `claude auth status` printed, reduced to
the row's facts and its words. Only `loggedIn`, `email`, `authMethod` and `loginExpiresAt` are read. Every value here is
made up; expected values are written out.
"""
import pytest                                                                # parametrised cases

from ade.model.account import AccountView, account_view, shown               # under test

MADE_UP = "made-up@example.org"                                              # an address of no one
SIGNED_OUT = {"loggedIn": False, "authMethod": "none", "apiProvider": "firstParty"}  # `auth status`'s signed-out answer


@pytest.mark.parametrize("status, view, words", [
    ({"loggedIn": True, "authMethod": "claude.ai", "email": MADE_UP, "loginExpiresAt": "2027-01-01T00:00:00Z"},
     AccountView("in", MADE_UP, "claude.ai", "2027-01-01T00:00:00Z"), MADE_UP),        # signed in, an address
    ({"loggedIn": True, "authMethod": "api_key"}, AccountView("in", None, "api_key", None), "signed in with an API key"),
    ({"loggedIn": True, "authMethod": "oauth_token"}, AccountView("in", None, "oauth_token", None),
     "signed in with a token"),                                              # no address: in words
    ({"loggedIn": True, "authMethod": "made_up"}, AccountView("in", None, "made_up", None), "signed in"),  # not known
    (SIGNED_OUT, AccountView("out", None, "none", None), "signed out"),      # signed out: never the method's «none»
    (None, AccountView("unknown", None, None, None), "unknown"),             # nothing readable came back
    ({"loggedIn": "true", "email": MADE_UP}, AccountView("unknown", MADE_UP, None, None), "unknown"),  # not a bool
    ({"loggedIn": True, "email": "", "authMethod": "claude.ai"}, AccountView("in", None, "claude.ai", None), "claude.ai"),
    ({"loggedIn": True, "email": 7, "authMethod": 3}, AccountView("in", None, None, None), "signed in"),  # not text
    ({"loggedIn": True, "email": MADE_UP, "subscriptionType": "team"}, AccountView("in", MADE_UP, None, None, "team"), MADE_UP),
    ({"loggedIn": True, "email": MADE_UP, "subscriptionType": "x_5"}, AccountView("in", MADE_UP, None, None), MADE_UP),  # no plan
    ({"loggedIn": False, "subscriptionType": "max"}, AccountView("out", None, None, None), "signed out"),  # nobody has it
    ([MADE_UP], AccountView("unknown", None, None, None), "unknown"),        # not an object at all
])
def test_the_status_is_reduced_to_the_rows_facts_and_words(status, view, words):
    # Catches: an address made up from another key or a number, a signed-out row showing the method «none», a string
    # `loggedIn` read as signed in, or an empty address drawn as one.
    assert account_view(status) == view                                      # the facts
    assert shown(view) == words                                              # what the row says at its right

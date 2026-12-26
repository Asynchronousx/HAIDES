"""Other attach clients of a session (`model/clients`): tested on made-up process lists only."""
from ade.model.claude.entry import row_from_entry                            # a session, from an entry
from ade.model.clients import ambiguous, attach_clients                      # under test
from ade.model.source import full_row                                        # a session of another account
from tests.usecases.rig import entry, interactive                            # made-up entries

LISTING = """\
    1 /usr/lib/systemd/systemd --user
  700 claude attach 0000000a
  701 /home/user/.local/bin/claude attach 0000000a
  702 claude attach Made-Up Session Name
  703 claude attach made-up session name
  704 claude attach made-up session
  705 claude attach 0000000a0
  706 claude attach 0000000b
  707 notclaude attach 0000000a
  708 claude logs 0000000a
  709 claude attach
  710 bash -c claude attach 0000000a
 garbage line
"""                                                                          # made up: one shape per line


def test_the_id_and_the_whole_name_whatever_the_case_other_than_the_own_client():
    # Catches: the pane's own client counted as another (the note would never go), a client by name missed.
    assert attach_clients(LISTING, "claude", 700, "0000000a", "made-up session name") == [701, 702, 703]


def test_a_part_of_a_name_a_longer_id_another_session_or_another_verb_is_not_matched():
    # Catches: `made-up session` (a part of the name, it could name another session), an id that merely starts like
    # this one, `claude logs`, another program, or a shell line that only mentions it, read as a second client.
    assert attach_clients(LISTING, "claude", None, "0000000a", None) == [700, 701]
    assert attach_clients(LISTING, "claude", None, "0000000b", "") == [706]


def test_nothing_listed_or_nothing_matching_is_none():
    # Catches: an empty or failed listing read as a client.
    assert attach_clients("", "claude", 1, "0000000a", "x") == []
    assert attach_clients("  12 claude attach other\n", "claude", 1, "0000000a", "made-up") == []
    assert attach_clients("  12 claude attach none\n", "claude", 1, "0000000a", None) == []  # no name is no name


def listed(id, name, source=""):
    """A session as the app holds it, of the account `source`; with no `id` one that is open in a terminal."""
    return full_row(source, row_from_entry(entry(id, name=name) if id else interactive(name=name)))


def test_whose_client_it_is_cannot_be_told_when_another_account_has_one_of_that_id_or_name():
    # Catches: a client of the other account's session said of this one; or a client never said again because two
    # sessions of one account share a name, or because of one that nobody can attach to.
    work, here = "claude@work", listed("0000000a", "Made-up")
    asks = lambda *others: ambiguous("0000000a", "0000000a", "Made-up", [here, *others])
    for id, name in (("0000000a", "other"), ("0000000b", "made-UP"), ("0000000b", "0000000A")):
        assert asks(listed(id, name, work)), (id, name)
    assert not asks() and not asks(listed("0000000b", "other", work)) and not asks(listed("0000000c", "Made-up"))
    assert not asks(listed(None, "Made-up", work))                           # no short id: nobody attaches to it
    assert ambiguous(f"{work}/0000000a", "0000000a", None, [here])           # and the other way round
    assert not ambiguous(f"{work}/0000000b", "0000000b", None, [here, listed("0000000d", "")])  # no name is no name

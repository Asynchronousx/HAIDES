"""What the third host's halves take from the first host's classes as it is: each such method is on a list, with what
makes it right there. A method the first host gains is on no list, and fails here until somebody has looked at it."""
import pytest                                                                # one case per class

from ade.adapters import hosted                                              # the table
from ade.model.path_form import WINDOWS                                      # that host, by its name
from tests.contract.test_halves import public_methods                        # a class's public names

INHERITED = {                                                                # row → what is taken as it is
    "env": {"caller_session_id", "config_dir", "credentials", "environment", "for_account"},  # variables, in capitals
    "new_pty": {"on_exit", "on_output"}, "parent": {"say_address", "say_losing", "say_need_you", "say_apart", "say_raise",
                                                          "use_closed", "use_hide"},  # who listens; one line printed
    "fs": {"spelled"},                                                       # `resolve` gives the disk's spelling there
    "peer": set(), "backend_start": set(), "backend_end": set(), "clients": set(), "parents": {"of"}, "file_manager": set(),
    "default_app": set(), "fonts": set(), "browser": set(), "profiles": set()}  # all of it written for that host


@pytest.mark.parametrize("name", sorted(INHERITED))
def test_a_half_says_what_it_takes_from_the_first_host(name):
    # Catches: a call the first host gained (a picture's bytes, read without waiting) that the third inherits and whose
    # flags its system does not have: nothing fails before a person clicks there.
    first, third = hosted.PORTS[name].first(), hosted.half(name, WINDOWS)    # the contract; the half
    assert issubclass(third, first) or name == "clients"                     # wherever the first is expected
    theirs, own = public_methods(first), public_methods(third)               # both sides' public names
    assert {call for call in theirs if own[call] is theirs[call]} == INHERITED[name]  # no more, no less


def test_every_class_of_the_table_is_on_the_list():
    # Catches: a half added to the table that this check never looks at.
    filled = {name for name, port in hosted.PORTS.items() if port.third not in (None, hosted.SAME)}  # with a half
    classes = {name for name in filled if isinstance(hosted.half(name, WINDOWS), type)}  # the others are functions
    assert classes == INHERITED.keys()                                       # each of them

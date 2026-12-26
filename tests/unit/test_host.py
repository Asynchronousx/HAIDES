"""`adapters.host`: the interpreter's word for the system, given as one of the three hosts' names; any word that is not
the second host's or the third's is the first host's."""
import sys                                                                   # this interpreter's own word

import pytest                                                                # one case per word

from ade.adapters import host                                                # under test


@pytest.mark.parametrize("word, name", [("linux", host.LINUX), ("darwin", host.MACOS), ("win32", host.WINDOWS),
                                        ("freebsd", host.LINUX), ("cygwin", host.LINUX), ("", host.LINUX)])
def test_named_gives_each_other_host_for_its_one_word(word, name):
    # Catches: a system that is no host of ours (or an empty word) taken for the second or the third, so that today's
    # behaviour changes on it; or one of their words not recognised.
    assert host.named(word) == name                                          # one word each


def test_the_three_names_are_distinct_plain_words():
    # Catches: two hosts given one name, so that no half could ever be chosen.
    assert (host.LINUX, host.MACOS, host.WINDOWS) == ("linux", "macos", "windows")  # as the shell's twin names them


def test_host_is_the_interpreters_word_named():
    # Catches: a host read from anywhere but the interpreter's word, or kept from an earlier read.
    assert host.host() == host.named(sys.platform)                           # this process's own

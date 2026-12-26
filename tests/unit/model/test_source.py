"""What a source is (`model/source`): what it offers, its names, its rows' keys. Would catch: an ability offered that
nobody declared, a pane opened in a way nobody built, a list of CLIs grown into the code, a default source whose keys or
files changed, or two sources whose rows share a key or whose records share a file.
"""
import dataclasses                                                           # a source's abilities, by name

import pytest                                                                # one case a key, an id, a name

from ade.model.source import (BACKGROUND, DEFAULT, HELD, LINE, PANE, REPORTED, Capabilities, Source,  # under test
                              file_of, full_key, is_id, split_key)

FACTS = {"live": REPORTED, "waiting": True, "survives_pane": True, "joins": True, "start": (PANE,), "resume": (PANE,)}


def test_nothing_is_offered_until_it_is_declared():
    """Every ability is off, whichever is added later; how the pane opens is the one thing a source always says."""
    can = Capabilities(LINE)                                                 # the least a source says
    assert [f.name for f in dataclasses.fields(can) if f.name != "open" and getattr(can, f.name)] == []  # none on
    with pytest.raises(TypeError):                                           # left out: no silent default
        Capabilities()


def test_a_pane_opens_in_one_of_two_ways():
    """By a line that lives as long as the pane, or by connecting to a terminal the source holds; nothing else."""
    assert (Capabilities(LINE).open, Capabilities(HELD).open) == ("line", "held")  # the two, by name
    for other in ("", "Line", "attach"):                                     # a slip, or a third way
        with pytest.raises(ValueError, match="a pane opens by"):             # refused, and named
            Capabilities(other)


def test_a_source_that_ends_a_session_elsewhere_must_go_on_with_it_here():
    """A bring is an end there and a resume here: one that cannot resume would only end it."""
    with pytest.raises(ValueError, match="must resume it here"):             # found as the source is declared
        Capabilities(LINE, bring=True)
    assert Capabilities(LINE, bring=True, resume=(BACKGROUND,)).bring        # both halves


def test_what_is_not_offered_is_refused_in_the_name_of_its_cli():
    """Asked first, by whoever is about to run something: an act and an ability alike."""
    source = Source("made-up", "made-up", "Made-up CLI", None, Capabilities(LINE, acts=frozenset({"stop"})))
    assert source.must_offer("stop") is None                                 # offered: nothing is said
    for what, said in (("delete", "delete"), ("agent_view", "agent view"), ("resume", "resume")):
        with pytest.raises(ValueError) as refused:
            source.must_offer(what)
        assert str(refused.value) == f"Made-up CLI does not offer this: {said}"


def test_a_cli_known_by_a_file_of_data_fits():
    """One that holds its sessions' terminals and says their state in them sets the few abilities it has. Every other
    control stays away: no act of its own, no history (Diff is Git's), no view, no choice of a model."""
    can = Capabilities(HELD, **FACTS)                                        # what the file says, and nothing else
    assert (can.open, can.live, can.waiting, can.joins) == (HELD, REPORTED, True, True)  # its state, told by itself
    assert PANE in can.start and BACKGROUND not in can.start                 # started where a person sees it
    assert not (can.acts or can.conversation or can.touched or can.agent_view or can.bring or can.models)


@pytest.mark.parametrize("cli, label, sign", [
    ("made-up", "Made-up CLI", None),                                        # no sign of its own
    ("Some Tool 2.0 (nightly)", "Qualcosa d'altro · beta", "M4 12h6"),  # whatever a file writes
])
def test_a_source_s_names_are_free_text(cli, label, sign):
    """No name is looked up in a list, nor is a sign: what a description gives is what the source is called."""
    source = Source("made-up", cli, label, None, Capabilities(LINE), sign)   # as a file would fill it
    assert (source.cli, source.label, source.sign) == (cli, label, sign)     # as given


@pytest.mark.parametrize("source, native, key", [
    (DEFAULT, "0000000a", "0000000a"),                                       # the default: as ever
    (DEFAULT, "pid:5151", "pid:5151"),                                       # a row with no conversation too
    ("made-up@work", "0000000a", "made-up@work/0000000a"),                   # another source, the same own key
    ("made-up", "a/b", "made-up/a/b"),                                       # an own key that holds a separator
])
def test_a_key_names_its_source_and_goes_back(source, native, key):
    """One key for each row of every source; the default's rows keep theirs."""
    assert full_key(source, native) == key and split_key(key) == (source, native)  # both ways


@pytest.mark.parametrize("bad", ["a/b", "A", "a b", "a:b", "a.b", "è"])
def test_an_id_that_could_be_read_otherwise_is_refused(bad):
    """A separator, a capital, a space, a colon, a dot, a letter outside the plain ones."""
    with pytest.raises(ValueError, match="not a source id"):                 # refused, and named
        Source(bad, "made-up", "Made-up", None, Capabilities(LINE))          # before any row carries it
    assert not is_id(bad) and is_id(DEFAULT) and is_id("claude@work-2_b")    # the one rule, asked beforehand


@pytest.mark.parametrize("source, name, file", [
    (DEFAULT, "record.json", "record.json"),                                 # the default: as ever
    ("claude@work", "record.json", "record-claude@work.json"),               # an account of its own
    ("made-up", "a.b.json", "a.b-made-up.json"),                             # before the ending
])
def test_a_file_kept_for_each_source_bears_its_id(source, name, file):
    """The default source's files keep their names; no two sources write one file."""
    assert file_of(source, name) == file                                     # beside each other in one folder


def test_the_log_names_another_source_and_adds_nothing_to_the_default_ones_lines():
    """The label a person reads, in the log's own field; today's lines stay as they are."""
    def of(source):                                                          # one source of that id
        return Source(source, "made-up", "Made-up CLI", None, Capabilities(LINE)).logged()
    assert of(DEFAULT) == {} and of("made-up") == {"name": "Made-up CLI"}    # what is added

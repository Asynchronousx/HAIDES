"""The list of the sources a person added (`model/source_list`): what one may be, and that what is stored is what is
read. Every value is made up."""
import pytest                                                                # what is refused, case by case

from ade.model.source_list import AddedSource, parsed, stored                # under test

WORK = AddedSource("claude@work", "claude", "work", "/home/user/.claude-work")  # a second account
OTHER = AddedSource("made-up", "made-up", "Made-up CLI", None)               # another CLI, its own default folder


@pytest.mark.parametrize("fields", [
    ("", "claude", "work", None), ("Work", "claude", "work", None), ("a/b", "claude", "work", None),
    ("../x", "claude", "work", None), ("work", "", "work", None), ("work", "claude", None, None),
    ("work", "claude", "work", ""), ("work", "claude", 3, None), (None, "claude", "work", None)])
def test_what_could_not_be_a_source_is_refused(fields):
    # Catches: an added source taken for the default one, one whose id leads out of the folder, or one without a name.
    with pytest.raises(ValueError, match="not a source that can be added"):
        AddedSource(*fields)


def test_what_is_stored_is_what_is_read_in_the_order_of_adding():
    # Catches: a field or the order lost, or the copy given to the file tied to the list.
    assert stored([]) == {"version": 1, "sources": []} and parsed(stored([])) == ()
    assert stored([OTHER])["sources"] == [{"id": "made-up", "cli": "made-up", "label": "Made-up CLI", "home": None}]
    assert parsed(stored([WORK, OTHER])) == (WORK, OTHER)
    with pytest.raises(ValueError, match="one id stands for two sources"):
        stored([WORK, AddedSource("claude@work", "other", "other", None)])   # both would keep one record

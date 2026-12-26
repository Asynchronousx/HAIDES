"""Which session of its CLI a terminal shows (`model/held/ids`). Would catch: a row that opens somebody else's
conversation, and a line of a program that the app would run though it is not its own.
"""
import pytest                                                                # the tables

from ade.model.cli_description import parse                                  # a CLI as a file describes it
from ade.model.held.ids import NotListed, listed, named, reported, told      # under test

A, B, C = "aaaaaaaa", "bbbbbbbb", "cccccccc"                                 # three ids of the form below


def described(resume: str, more: str = ""):
    """A CLI with this way back to a session."""
    return parse(f'name = "x"\nlabel = "X"\nprogram = "x"\nversions = []\n[lines]\nstart = []\nresume = {resume}\n'
                 f'[id]\nfrom = "report"\nshape = "{{hex:8}}"\n{more}', "x")


@pytest.mark.parametrize("resume, argv, found", [
    ('["resume", "{id}"]', ("/anywhere/x", "resume", A), A), ('["--session={id}"]', ("x", f"--session={A}"), A),
    ('["-a", "{id}", "-b"]', ("x", "-a", A, "-b"), A),
    ('["resume", "{id}"]', ("x", "resume"), None), ('["resume", "{id}"]', ("x", "resume", A, "--yolo"), None),
    ('["resume", "{id}"]', ("x", "fork", A), None), ('["resume", "{id}"]', ("x", A, "resume"), None),
    ('["resume", "{id}"]', ("x", "resume", "--last"), None), ('["resume", "{id}"]', ("x", "resume", A + "a"), None),
    ('["--session={id}"]', ("x", f"--SESSION={A}"), None), ('["{id}-x"]', ("x", f"{A}-y"), None),
    ('["--session={id}"]', ("x", f"--sessions={A}"), None), ('["--session={id}"]', ("x", "--session="), None),
    ('["--session={id}"]', ("x", A), None), ('["resume", "{id}"]', (), None)])
def test_only_the_line_the_app_would_run_itself_tells_an_id(resume, argv, found):
    """Argument by argument the line of the description, whatever the program's path, with an id of the CLI's form."""
    # Catches: an option slipped in beside the id, another act on the session, an id that is an option.
    assert reported(described(resume), argv) == found


@pytest.mark.parametrize("argv, found", [
    (("x", "--home", "/a b", "resume", A), A), (("x", "--home", "/a", "--kept", "/b", "resume", A), A),
    (("x", "resume", A), A), (("x", "--yolo", "/a", "resume", A), None), (("x", "--home", "resume", A), None),
    (("x", "resume", A, "--home", "/a"), None), (("x", "--home", "/a"), None)])
def test_the_folders_a_program_names_first_are_passed_over(argv, found):
    """Those its file names, each with its folder, before the line and nowhere else."""
    # Catches: a session on a second account that nobody can open again; another option passed over with them.
    assert reported(described('["resume", "{id}"]', 'folders = ["--home", "--kept"]\n'), argv) == found


def test_a_cli_with_no_way_back_tells_nothing():
    """No line, no id."""
    # Catches: an id taken from a program whose sessions the app could not open by it.
    none = parse('name = "x"\nlabel = "X"\nprogram = "x"\nversions = []\n[lines]\nstart = ["-s", "{id}"]\n[id]\n'
                 'from = "ours"\nshape = "{hex:8}"\n', "x")
    assert reported(none, ("x", "resume", A)) is None and reported(none, ("x",)) is None


def test_the_id_told_with_a_state():
    """The one that is at work by its name; with none or several nobody says which is shown."""
    # Catches: the session of another tab taken for the one that is shown; an `id` that is no session's.
    names, plain = (described('["-s", "{id}"]', more).ids for more in ('told = "{word:8}"\n', ""))
    other = "Zz9zZz9z"
    assert told(names, [A]) == A and told(names, [other]) == told(names, ["a part of it", other]) == other
    assert told(names, []) is None and told(names, [A, other]) is None
    assert told(names, ["a part of it"]) is None                             # another form
    assert told(plain, [A]) is None                                          # its file does not say that it names them


@pytest.mark.parametrize("titles, own, before, new, found", [
    ({A: "t", B: "other"}, None, (), True, A), ({A: "t", B: "t"}, None, (), True, None),
    ({A: "t", B: "t"}, None, (A,), True, B), ({A: "t"}, None, (A,), True, NotListed),
    ({A: "t", B: "t"}, A, (A,), False, A), ({A: "x", B: "t"}, A, (A, B), False, B),
    ({A: "x", B: "t", C: "t"}, A, (A, B), False, C), ({A: "x", B: "t", C: "t"}, A, (A, B, C), False, None),
    ({A: "x"}, A, (A,), False, NotListed), ({}, A, (), False, NotListed)])
def test_the_session_of_a_title(titles, own, before, new, found):
    """Its own where that has the title; else the one that came since; else the only one. A session that was just
    started is never one that was there before. Two that are alike are told apart by nobody."""
    # Catches: a guess between two; an old conversation taken for the new one that begins with the same words.
    if found is NotListed:
        with pytest.raises(NotListed):
            listed(titles, "t", own, before, new)
    else:
        assert listed(titles, "t", own, before, new) == found


def test_a_title_is_compared_as_it_was_made_safe():
    """The terminal's was, so the list's is as well."""
    # Catches: a title with a direction mark in it that is never found again.
    assert listed({A: "mend \u202ethe\tbill"}, "mend the bill", None, (), True) == A


LONG = "Look at the failing test of the bill and mend it, then say what was wrong"  # longer than a window's title


@pytest.mark.parametrize("title, titles, own, before, new, found", [
    ("...", {A: LONG}, None, (), True, A), ("…", {A: LONG}, None, (), True, A),
    ("...", {A: LONG, B: LONG + " there"}, None, (), True, None), ("...", {A: LONG, B: LONG}, None, (A,), True, B),
    ("...", {A: LONG, B: LONG}, A, (A,), False, A), ("...", {A: LONG, B: LONG}, None, (A,), False, None),
    ("...", {A: LONG}, C, (A,), False, A), ("...", {A: LONG[:20]}, None, (), True, NotListed),
    ("", {A: LONG}, None, (), True, NotListed)])
def test_the_session_of_a_title_that_was_cut(title, titles, own, before, new, found):
    """Its dots show it: the one that begins with the rest is meant, and one alone. Two of them are told apart only by
    who was there before a new one."""
    # Catches: a long first message whose session is never found again; one of two that go on in another way.
    cut = LONG[:45] + title
    if found is NotListed:
        with pytest.raises(NotListed):
            listed(titles, cut, own, before, new)
    else:
        assert listed(titles, cut, own, before, new) == found


def test_dots_that_a_person_has_typed():
    """A title that is there as it stands is that one, whatever begins like it; a short one was never cut."""
    # Catches: «fix it...» taken for the session that is called «fix it now».
    whole = LONG[:45] + "..."
    assert listed({A: LONG, B: whole}, whole, None, (), True) == B
    with pytest.raises(NotListed):
        listed({A: "fix it now"}, "fix it...", None, (), True)


def test_the_sessions_in_a_file_of_the_clis_own():
    """A line for each name; the last one of a session counts. What is cut, or says something else, holds none."""
    # Catches: the name from before it was changed; an option in the place of an id; one odd line that hides the rest.
    ids = described('["-s", "{id}"]', '[id.file]\npath = "s.jsonl"\nid = "id"\nname = "called"\n[account]\n'
                                      'folder = ".x"\n').ids
    text = "\n".join((
        'ut": 1}', f'{{"id": "{A}", "called": "one", "at": 5}}', f'{{"id": "{B}", "called": "two\u2028lines"}}',
        f'{{"id": "{A}", "called": "one, named again"}}', '{"id": "--yolo", "called": "x"}', '["id"]', "7", "",
        f'{{"id": "{C}"}}', f'{{"id": "{C}", "called": 7}}', "[" * 200_000, f'{{"id": "{C}", "called": "ha'))
    assert named(ids, text) == {A: "one, named again", B: "two\u2028lines"} and named(ids, "") == {}

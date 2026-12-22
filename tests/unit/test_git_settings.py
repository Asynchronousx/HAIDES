"""`model.git_settings`: a repository's own settings read as git reads them, and the first one that is not known to be
harmless. The files are made up, in the forms that git, its helpers, the GitHub command line and an editor leave behind;
that the reading is git's own is shown against the real git in `tests/contract/test_git_grammar.py`."""
import pytest                                                                # parametrised cases

from ade.model.git_settings import NotUnderstood, Setting, carried, closes, flag, parse, said  # under test

NEW = "[core]\n\trepositoryformatversion = 0\n\tfilemode = true\n\tbare = false\n\tlogallrefupdates = true\n"  # `git init`
ORIGIN = '[remote "origin"]\n\turl = https://made-up.example/a/b.git\n\tfetch = +refs/heads/*:refs/remotes/origin/*\n'
MAIN = '[branch "main"]\n\tremote = origin\n\tmerge = refs/heads/main\n'     # what a clone adds
HOME = ".."                                                                  # from `<top>/.git` to `<top>`
ORDINARY = {                                                                 # what it is → its settings
    "a new repository": NEW,
    "a clone": NEW + ORIGIN + MAIN,
    "a clone on the third system": "[core]\n\trepositoryformatversion = 0\n\tfilemode = false\n\tbare = false\n"
        "\tlogallrefupdates = true\n\tsymlinks = false\n\tignorecase = true\n\tlongpaths = true\n\tautocrlf = true\n" + ORIGIN + MAIN,
    "a clone on the second": NEW + "\tignorecase = true\n\tprecomposeunicode = true\n" + ORIGIN + MAIN,
    "a fork, by the GitHub command line": NEW + ORIGIN + '[remote "upstream"]\n\turl = git@made-up.example:up/b.git\n'
        "\tfetch = +refs/heads/*:refs/remotes/upstream/*\n\tgh-resolved = base\n" + MAIN
        + '[branch "one.two"]\n\tremote = origin\n\tpushRemote = origin\n\tgh-merge-base = trunk\n',
    "a clone an editor works in": NEW + ORIGIN + MAIN + "\tvscode-merge-base = origin/main\n",
    "one that holds submodules": NEW + ORIGIN + MAIN + '[submodule]\n\tactive = .\n[submodule "libs/one"]\n'
        "\tactive = true\n\turl = https://made-up.example/a/one.git\n",
    "a clone of a part": "[core]\n\trepositoryformatversion = 1\n\tfilemode = true\n\tbare = false\n" + ORIGIN
        + "\tpromisor = true\n\tpartialclonefilter = blob:none\n\ttagOpt = --no-tags\n[extensions]\n\tpartialClone = origin\n",
    "one with large files": NEW + ORIGIN + MAIN + "[lfs]\n\trepositoryformatversion = 0\n"
        '[lfs "https://made-up.example/a/b.git/info/lfs"]\n\taccess = basic\n\tlocksverify = true\n',
    "one with some of its files": "[core]\n\trepositoryformatversion = 1\n\tbare = false\n[extensions]\n"
        "\tworktreeConfig = true\n[core]\n\tsparseCheckout = true\n\tsparseCheckoutCone = true\n[index]\n\tsparse = false\n",
    "one in a later format": "[core]\n\trepositoryformatversion = 1\n\tbare = false\n[extensions]\n"
        "\tobjectFormat = sha256\n\trefStorage = reftable\n\trelativeWorktrees = true\n",
    "one with a name of its own": NEW + "[user]\n\tname = Made Up\n\temail = made-up@example.org\n\tsigningkey = A1B2\n"
        "[pull]\n\trebase = true\n[push]\n\tdefault = current\n[init]\n\tdefaultBranch = main\n[rebase]\n\tautoStash = true\n",
    "one git's own window was used in": NEW + '[gui]\n\twmstate = normal\n\tgeometry = 1061x563+0+0 233 255\n'
        '[color]\n\tui = auto\n[color "diff"]\n\tmeta = yellow\n[advice]\n\tdetachedHead = false\n',
    "one whose addresses are written shorter": NEW + '[url "https://made-up.example/"]\n\tinsteadOf = made:\n'
        "\tpushInsteadOf = up:\n" + ORIGIN,
    "one that is kept tidy": NEW + ORIGIN + "[maintenance]\n\tauto = false\n\tstrategy = incremental\n"
        '[maintenance "gc"]\n\tenabled = false\n[gc]\n\tauto = 0\n\trecentObjectsHook = made-up\n',
    "one whose hooks a tool keeps": NEW + "\thooksPath = .husky/_\n" + ORIGIN + MAIN,
    "a large one": NEW + "\tfsmonitor = true\n\tuntrackedCache = true\n[feature]\n\tmanyFiles = true\n"
        "[index]\n\tversion = 4\n\tskipHash = true\n" + ORIGIN + MAIN,
    "one whose commits are signed": NEW + "[commit]\n\tgpgSign = true\n[tag]\n\tgpgSign = true\n[gpg]\n\tformat = ssh\n",
    "one with a server of its own": NEW + "\tsshCommand = ssh -i ~/.ssh/made-up\n[credential]\n\thelper = store\n"
        '[credential "https://made-up.example"]\n\tusername = made-up\n[http]\n\tproxy = http://made-up.example:3128\n'
        '[http "https://made-up.example/"]\n\textraheader = X-Made-Up: 1\n' + ORIGIN,
    "one whose lines are compared another way": NEW + "[diff]\n\talgorithm = histogram\n[merge]\n\tconflictStyle = zdiff3\n",
    "one saved by a plain editor": "\ufeff" + (NEW + ORIGIN).replace("\n", "\r\n"),
    "nothing at all": "",
}
CLOSING = [                                                                  # (what is added, the setting named)
    ('[filter "x"]\n\tclean = made-up\n', "filter.x.clean"), ('[filter "lfs"]\n\trequired = true\n', "filter.lfs.required"),
    ("[include]\n\tpath = other\n", "include.path"), ('[includeIf "gitdir:/a"]\n\tpath = x\n', "includeif.gitdir:/a.path"),
    ('[diff "x"]\n\ttextconv = made-up\n', "diff.x.textconv"), ("[diff]\n\texternal = made-up\n", "diff.external"),
    ('[hook "x"]\n\tevent = post-index-change\n\tcommand = made-up\n', "hook.x.event"),
    ('[diff "x"]\n\talgorithm = histogram\n', "diff.x.algorithm"), ("[diff]\n\torderFile = x\n", "diff.orderfile"),
    ("[core]\n\tattributesFile = x\n", "core.attributesfile"), ("[core]\n\texcludesFile = x\n", "core.excludesfile"),
    ("[core]\n\talternateRefsCommand = x\n", "core.alternaterefscommand"), ("[core]\n\tpager = x\n", "core.pager"),
    ("[core]\n\teditor = x\n", "core.editor"), ("[core]\n\taskPass = x\n", "core.askpass"),
    ("[core]\n\tgitProxy = x\n", "core.gitproxy"), ('[core "x"]\n\tbare = false\n', "core.x.bare"),
    ('[remote "o"]\n\tuploadpack = x\n', "remote.o.uploadpack"), ('[remote "o"]\n\treceivepack = x\n', "remote.o.receivepack"),
    ('[remote "o"]\n\tvcs = x\n', "remote.o.vcs"), ('[remote "o"]\n\tproxy = x\n', "remote.o.proxy"),
    ('[lfs "extension.x"]\n\tclean = x\n', "lfs.extension.x.clean"), ("[lfs]\n\tstorage = /x\n", "lfs.storage"),
    ('[lfs "customtransfer.x"]\n\tpath = x\n', "lfs.customtransfer.x.path"),
    ('[protocol "ext"]\n\tallow = always\n', "protocol.ext.allow"), ('[gpg "ssh"]\n\tprogram = x\n', "gpg.ssh.program"),
    ("[gpg]\n\tprogram = x\n", "gpg.program"), ('[merge "x"]\n\tdriver = x\n', "merge.x.driver"),
    ("[alias]\n\tst = status\n", "alias.st"), ("[feature]\n\texperimental = true\n", "feature.experimental"),
    ("[status]\n\tsubmoduleSummary = true\n", "status.submodulesummary"),
    ("[extensions]\n\tsubmodulePathConfig = true\n", "extensions.submodulepathconfig"),
    ("[extensions]\n\trefStorage = files:///elsewhere\n", "extensions.refstorage"),
    ("[extensions]\n\trefStorage\n", "extensions.refstorage"), ("[ofalatergit]\n\tnew = 1\n", "ofalatergit.new"),
    ("[filter.x]\n\tclean = made-up\n", "filter.x.clean"), ("[remote]\n\turl = x\n", "remote.url"),
    ("[core] Pager = made-up\n", "core.pager"), ('[user]\nname = "a\\\nb" # c\n[filter "y"] smudge=x', "filter.y.smudge"),
]


@pytest.mark.parametrize("what", ORDINARY)
def test_what_git_and_its_helpers_leave_behind_is_harmless(what):
    """Each ordinary file closes nothing."""
    # Catches: a setting that every clone has left off the list, so that ordinary checkouts are shown as closed.
    assert closes(parse(ORDINARY[what].encode()), True, HOME) is None        # every one is on the list


@pytest.mark.parametrize("added, named", CLOSING, ids=[named for _, named in CLOSING])
def test_what_is_not_on_the_list_closes_and_is_named(added, named):
    """After an ordinary clone's settings, one more: it closes, and is said by its whole name."""
    # Catches: a setting that names a program or a place on the list; a section compared by its letters' case; a key on
    # the section's own line, or after a value over two lines, that is not seen; one nobody knows let through.
    assert closes(parse((ORDINARY["a clone"] + added).encode()), True, HOME) == named  # this one


def test_the_first_of_several_is_named():
    """Two that close: the first is said."""
    # Catches: the last one named, which hides the one a person would look for first.
    text = '[alias]\n\ta = b\n[filter "x"]\n\tclean = c\n'                   # both are off the list
    assert closes(parse(text.encode()), True, HOME) == "alias.a"             # in the file's order


@pytest.mark.parametrize("value, open_", [
    ("= false", True), ("= FALSE", True), ("= no", True), ("= 0", True), ("=", True), ("", False), ("= true", False),
    ("= 1", False), ("= maybe", False), ("= false\n\tbare = true", False)])
def test_a_repository_says_that_it_has_files(value, open_):
    """`core.bare` is harmless as a plain «no», each time it is given; a key without a value is git's «yes»."""
    # Catches: a word git takes for neither read as «no», and the second of two not looked at.
    found = parse(f"[core]\n\tbare {value}\n".encode())                      # as written
    assert (closes(found, True, HOME) is None) is open_                      # harmless, or `core.bare`
    assert closes(found, False, HOME) is None                                # not obeyed there: it says nothing


@pytest.mark.parametrize("value, open_", [
    ("../../../libs/one", True), ("../../../libs/two", False), ("/libs/one", False), ("../../../libs/one/", False),
    ("../../../libs/x/../one", False), ("//far/libs/one", False), ("", False)])
def test_where_the_files_are_leads_back_to_the_folder_found(value, open_):
    """`core.worktree` is harmless in the one form git writes for a submodule: relative, and the very folder found."""
    # Catches: a repository that has its files looked for somewhere else, an absolute path, a share.
    found = parse(f'[core]\n\tworktree = "{value}"\n'.encode())              # as git writes it
    assert closes(found, True, "../../../libs/one") == (None if open_ else "core.worktree")  # this folder, or named
    assert closes(found, False, "../../../libs/one") is None                 # not obeyed there


READ = {                                                                     # a text → what it says: (whole name, value)
    '[a]b=c': [("a.b", "c")], '[A] B = C': [("a.b", "C")], '[a "B.c"]\nd = 1': [("a.B.c.d", "1")],
    "[a.B.c]\nd = 1": [("a.b.c.d", "1")], '[a "x\\"y\\\\z\\w"]k': [('a.x"y\\zw.k', None)], '[a ""]k=1': [("a..k", "1")],
    "[a]\nk = 'v w'  ; no\n": [("a.k", "'v w'")], '[a]\nk = " v " # no': [("a.k", " v ")],
    '[a]\nk = v";#"w': [("a.k", "v;#w")], "[a]\nk = one \\\n  two\nl": [("a.k", "one   two"), ("a.l", None)],
    "[a]\nk = \\\\\\t\\n\\b\\\"": [("a.k", '\\\t\n\b"')], "[a]k=1\r\nl=2\r\n": [("a.k", "1"), ("a.l", "2")],
    "[a]\nk=1\nk=2": [("a.k", "1"), ("a.k", "2")], "# c\n;d\n[a]#e\nk": [("a.k", None)],
    "\ufeff[a]\nk=1": [("a.k", "1")], "[a]\nk = 1\\": [("a.k", "1")], "[a]\nk = =": [("a.k", "=")],
}


@pytest.mark.parametrize("text", READ)
def test_a_text_is_read_as_git_reads_it(text):
    """Names, values, quotes, escapes, comments, a line that goes on, an editor's mark at the start."""
    # Catches: each rule of the grammar taken away: the case of a name, a quote, a comment inside one, a `\`.
    assert [(one.full, one.value) for one in parse(text.encode())] == READ[text]  # all of it, in order


@pytest.mark.parametrize("text, line", [
    ("[a]\nk = \"open\n", 2), ("[a]\nk = \\q", 2), ("[a", 1), ("[a\n]", 1), ("[]", 1), ("[a_b]", 1), ('[a "b" ]', 1),
    ('[a "b\n"]', 1), ("[a]\n\n1k = 2", 3), ("[a]\nk_b = 1", 2), ("[a]\nk v", 2), ("k = 1", 1), ("[a]\nk = 1\n]", 3),
    ("[a]\nk = 1\0\n", 2), ("\n[a\0]", 2), ("[a]\né = 1", 2), ("\ufeff\ufeff[a]", 1), ("[a]\nk\x0b= 1", 2)])
def test_a_text_that_is_not_read_for_sure_is_refused_by_its_line(text, line):
    """What git refuses, and what two readers may read in two ways."""
    # Catches: a line passed over in silence, after which everything git obeys would be missed.
    with pytest.raises(NotUnderstood) as refused:                            # never a part of it
        parse(text.encode())
    assert refused.value.line == line and str(refused.value) == f"line {line}"  # where to look


def test_a_text_in_no_known_encoding_is_read_all_the_same():
    """Bytes that are no UTF-8 stand in a value and a second name as they are."""
    # Catches: a decoding error that ends the look, or one that swallows the quote after a broken byte.
    found = parse(b'[a "\xff"]\nk = \xc3"x"\n')                              # a broken letter before a quote
    assert found == (Setting("a", "\udcff", "k", "\udcc3x"),)                # both as the disk would name them


def test_the_last_one_counts_and_a_word_may_be_neither():
    """`said` gives the setting that counts; `flag` tells yes, no and neither."""
    # Catches: the first of two taken for the one git obeys; a second name taken for none.
    found = parse(b'[core]\nbare = true\n[core "x"]\nbare = maybe\n[core]\nbare = off\n')  # three
    assert said(found, "core", "bare").value == "off" and said(found, "core", "worktree") is None  # the last; none
    assert [flag(said(found, "core", "bare")), flag(None), flag(found[0]), flag(found[1])] == [False, False, True, None]


IGNORED = ("-c", "core.excludesfile=/home/u/.config/git/ignore")             # git's own, when none is named
TAKEN = {                                                                    # what git prints of the person's → what goes along
    b"": (), b"core.symlinks\0": ("-c", "core.symlinks"),                    # nothing is set; a yes without a word
    b"core.autocrlf\ninput\0core.eol\nlf\0": ("-c", "core.autocrlf=input", "-c", "core.eol=lf"),  # in git's order
    b"core.excludesfile\n~/never\0": ("-c", "core.excludesfile=/home/u/never"),  # after git's own: the last one counts
    b"core.excludesfile\n:(optional)~/never\0": ("-c", "core.excludesfile=:(optional)/home/u/never"),  # a later git's word
    b"core.excludesfile\n/a/~/b\0": ("-c", "core.excludesfile=/a/~/b"),      # no home but at the start
    b"safe.directory\n~\0safe.directory\n\0safe.directory\n~u/x\0safe.directory\n*\0":  # each time it is given; an empty
        ("-c", "safe.directory=/home/u", "-c", "safe.directory=", "-c", "safe.directory=~u/x", "-c", "safe.directory=*"),
    b"safe.directory\n/a=b\nc \xff\0": ("-c", "safe.directory=/a=b\nc \udcff"),  # any letter a path may have
    b"filter.x.clean\nmade-up\0core.fsmonitor\nmade-up\0core.eolx\n1\0": ()}  # nothing that was not asked for


@pytest.mark.parametrize("printed", TAKEN, ids=lambda one: repr(one)[2:-1] or "nothing")
def test_of_a_persons_own_settings_the_listed_ones_go_along(printed):
    # Catches: a setting misread, one that names a program handed over, a path that leads from a home git does not know.
    assert carried(printed, "/home/u", None) == IGNORED + TAKEN[printed]     # as options


def test_gits_own_ignore_file_is_where_the_desktops_rules_say():
    # Catches: the ignore file of whoever keeps their settings in another folder not found.
    assert carried(b"", "/home/u", "/x") == ("-c", "core.excludesfile=/x/git/ignore")  # `$XDG_CONFIG_HOME`
    assert carried(b"", "/home/u", "") == IGNORED                            # which counts for nothing when it is empty

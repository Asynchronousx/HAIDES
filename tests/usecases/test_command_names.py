"""Every command of the table is entered, in its family and with its kind; names are frozen."""
from ade.model.command import ARG_TYPES, Kind                                # the kinds, the argument types
from ade.usecases.commands import (FAMILIES, account, arrange, filepane, lead, new_session,  # the registration
                                   person, run, see)                               # list

EXPECTED = {                                                                 # family → its commands, in order
    "see": ["state", "commands", "diff", "file-diff", "ls", "file", "artifacts", "subagents", "subagent-items",
            "logs", "themes", "profiles", "fonts", "folded-file",           # the settings' reads; the edge peek's file
            "worktrees", "history", "link", "elsewhere", "about"],                                   # worktrees, hidden ones, a link, outside ones; About
    "arrange": ["select", "tab", "open-file", "open-link", "reveal-link",
                "reveal-file", "open-default",                               # a Files row's two acts on its path
                "close-file", "wing", "fold", "unfold",
                "collapse",
                "show-subagent", "toggle-branch", "widths", "centre", "palette", "font", "size", "corners",
                "style",                                                     # the signs in cells, or as thin lines
                "edge-peek",                                                 # the edge peek
                "zoom", "zoom-in", "zoom-out", "zoom-reset", "import-palette", "open-window", "redraw",  # the zoom; a window; the pane redrawn
                "next-waiting",                                              # `w`: the next row that waits
                "diff-unfold",                                               # one file of the Diff tab
                "worktree", "rename", "pin", "move",                         # a pick; the label; the pin; by hand
                "group", "ungroup", "group-set", "group-move", "filter",     # the groups; the filter
                "filter-folder", "filter-clis", "filter-source", "filter-working", "filter-leading"],  # the filter's one folder; the row of
                                                                             # the CLIs' signs, the accounts it leaves
                                                                             # out; its «Working»
    "run": ["start", "stop", "restart", "delete", "hide", "hide-all", "restore", "adopt", "first-offer", "forget",  # the
                                                                             # hide, all of them, the restore; `adopt`; the
                                                                             # first start's
            "forget-all",                                                    # the history cleared in one go
            "resumable", "resume", "trust", "agent-view",                    # the panel's past conversations, last row
            "agent-view-close"],                                             # the view's row in the list
    "new-session": ["models", "start-choice"],                               # what a session can start with
    "person": ["setting", "folders", "pick-folder", "bring", "carry", "shell", "open-shell", "end-shell",
               "out", "back"],                                              # a session in a window of its own
    "account": ["account", "account-login", "account-cancel", "account-logout", "accounts", "account-add", "account-rename",
                "account-default", "account-forget"],                                           # its menu; one more, and what is done to it
    "lead": ["lead-on", "lead-off", "lead-yes", "lead-words", "lead-no",                 # who leads the others
             "lead", "tell", "read"],                                        # and what that one gives and reads
    "filepane": ["reference", "dropped",                                     # a line of the open file, for the input; files
                                                                             # dropped on the session
                 "file-formatted", "file-view", "file-picture", "markdown"],  # a file's other view; which of the two
                                                                             # a kind is shown in; a picture; the older
                                                                             # name of the choice for Markdown
}
CHANGES_VIEW = ["select", "tab", "open-file", "open-link", "reveal-link", "reveal-file", "close-file", "wing", "fold",
                "unfold",
                "collapse",
                "show-subagent", "toggle-branch", "widths", "centre", "open-window", "next-waiting", "diff-unfold",
                "worktree", "rename", "pin", "move", "group", "ungroup", "group-set", "group-move",
                "filter", "filter-folder", "filter-clis", "filter-source", "filter-working", "filter-leading", "hide", "hide-all", "restore", "adopt", "resume", "trust", "shell", "open-shell",
                "end-shell", "out", "back", "account-login", "account-cancel", "account-logout", "account-forget", "lead-words", "reference",
                "dropped"]                                                   # refused to
                                                                             # callers in the
                                                                             # quiet period


def test_the_families_in_the_order_of_the_design():
    """See, arrange, run sessions, what one can start with, person only, the account's menu, the file pane."""
    assert [family.FAMILY for family in FAMILIES] == ["see", "arrange", "run", "new-session", "person",
                                                      "account", "lead", "filepane"]
    assert FAMILIES == (see, arrange, run, new_session, person, account, lead, filepane)  # the registration list itself


def test_every_command_is_entered_in_its_family():
    """The hundred and fifteen names, family by family."""
    assert {family.FAMILY: [spec.name for spec in family.SPECS] for family in FAMILIES} == EXPECTED
    names = [spec.name for family in FAMILIES for spec in family.SPECS]      # the whole table
    assert len(names) == len(set(names)) == 115                               # no name twice


def test_kinds_and_what_changes_the_view():
    """Thirty-two commands are a person's in the table's own word, the rest are open; forty-seven change the
    view, and a start changes it only when it is asked to select."""
    kinds = {spec.name: spec.kind for family in FAMILIES for spec in family.SPECS}  # name → kind
    assert [n for n, k in kinds.items() if k is Kind.PERSON] == ["open-default",  # a Files row's file, by the desktop
                                                                 "delete", "hide-all", "first-offer", "forget", "forget-all", "resumable", "resume", "trust", "agent-view",
                                                                 "agent-view-close", "setting", "folders", "pick-folder",
                                                                 "bring", "carry", "shell", "open-shell", "end-shell",
                                                                 "out", "back",
                                                                 "account", "account-login", "account-cancel", "account-logout",
                                                                 "account-add", "account-rename", "account-default",
                                                                 "account-forget",  # one more account
                                                                 "lead-on", "lead-off", "lead-yes", "lead-words", "lead-no",  # who leads the others
                                                                 "reference",  # the panel's three, the drawer's three; the account row's two; a line's
                                                                 "dropped"]  # and a drop's, for the session's input
    assert [n for n, k in kinds.items() if k is Kind.LEAD] == ["lead", "tell", "read"]  # the session in control
    assert sum(k is Kind.OPEN for k in kinds.values()) == 76                 # `style`, `reveal-file`, `filter-clis`, `redraw`, `next-waiting`, `edge-peek`, `about`,
                                                                             # `link`, `elsewhere`, `adopt`,
                                                                             # `folded-file`, `worktrees`, `worktree`, `colours`,
                                                                             # `hide`, `restore`, `rename`, `pin`, `move`, the four of the groups, `history`, `filter`, `filter-folder`, `filter-source`, `filter-working`, `filter-leading`,
                                                                             # `file-formatted`, `file-view`,
                                                                             # `markdown`, `file-picture`, `accounts`,
                                                                             # `models`, `start-choice`: open to all
    specs = {spec.name: spec for family in FAMILIES for spec in family.SPECS}  # name → spec
    assert [n for n, s in specs.items() if s.changes_view] == CHANGES_VIEW
    assert [n for n, s in specs.items() if s.view_if] == ["start"] and specs["start"].view_if == "select"


def test_every_spec_is_well_formed_and_has_a_stage():
    """One line of help, arguments of a known type, a choice with its choices, and a stage for each handler."""
    for family in FAMILIES:                                                  # each family
        assert set(family.STAGE) == {spec.name for spec in family.SPECS}     # a stage per command, no stray one
        assert set(family.STAGE.values()) <= {"3", "4C", "4D", "4E", "4F", "4G"}  # one of the build's labels
        for spec in family.SPECS:                                            # each command
            assert spec.help and "\n" not in spec.help, spec.name            # one line
            assert all(arg.type in ARG_TYPES for arg in spec.args), spec.name  # a known type
            assert all(bool(arg.choices) == (arg.type == "choice") for arg in spec.args), spec.name
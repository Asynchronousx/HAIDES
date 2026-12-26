"""The gates' table of `tools/gates.py`: every gate and every extra row is there
once, each says how it is checked, and every id it names is a test that exists in this tree, read from the source
(no pytest run inside a test). The real-session gates name nothing the verifier runs.

The optional layer is not in the public tree: gate 8b (a session where the layer's own tooling is
live) is the layer's own gate, kept with it, and the five ids first listed for gate 9 are left out with the layer,
whose tests are not in this tree: gate 9 is proven by the seam's own checks.
This is not a weakening of the check: no id it still names was dropped.
"""
import ast                                                                   # a test file's top-level functions
import importlib.util                                                        # tools/ is not a package
import re                                                                    # a state's form
import sys                                                                   # the module registered while it loads
from pathlib import Path                                                     # files

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
GATES = ("1", "2", "3", "4", "5", "6", "7", "8a", "9", "10", "11", "12", "13", "14", "15", "16")  # every gate (8b: the layer's)
EXTRA = ("attach rule", "starting", "corners", "access", "client", "built-in palettes", "notices")  # the extra rows
REAL = ("7", "8a", "15")                                                     # the gates that need a real session
HOWS = {"automated", "browser", "real session", "a person"}                  # the four ways a row is checked
STATE = re.compile(r"^(observed on \d{4}-\d{2}-\d{2}, Claude Code \d+\.\d+\.\d+: |not run)")  # what was seen, dated
PLAN_IDS = (                                                                 # the first list of gate tests, less the six
                                                                             # that Remote typing took with it
    "tests/unit/model/test_session.py::test_row_carries_raw_state_status_waiting_for",
    "tests/unit/model/test_session.py::test_group_and_orange_for_each_state",
    "tests/api/test_rows.py::test_raw_entry_beside_row",
    "tests/usecases/test_terminal_bytes.py::test_record_equals_sent_bytes",
    "tests/api/test_term_socket.py::test_text_frames_never_reach_the_pty",
    "tests/api/test_term_socket.py::test_only_the_owner_page_writes",
    "tests/usecases/test_delete.py::test_refused_delete_runs_nothing_further",
    "tests/usecases/test_changes_reference.py::test_tracked_untracked_deleted_equal_reference",
    "tests/usecases/test_tree.py::test_tree_follows_create_rename_delete",
    "tests/contract/test_fs_watch.py::test_event_vocabulary",
    "tests/usecases/test_command_lines.py::test_start_for_person_and_for_caller",
    "tests/usecases/test_command_lines.py::test_stop_restart_attach",
    "tests/api/test_both_ways.py::test_same_answer_page_and_control",
    "tests/api/test_both_ways.py::test_stated_differences_hold",
    "tests/unit/model/test_keymap.py::test_unknown_command_name_refused",
    "tests/usecases/test_follow_rule.py::test_changed_name_cwd_session_id_reroot",
    "tests/usecases/test_diff_groups.py::test_touched_first_others_second",
    "tests/usecases/test_diff_groups.py::test_subagent_paths_included",
    "tests/usecases/test_diff_groups.py::test_worktree_subagent_paths_excluded",
    "tests/usecases/test_diff_groups.py::test_union_over_the_row_s_conversations",
    "tests/usecases/test_diff_groups.py::test_row_counts_are_first_group_sums",
    "tests/usecases/test_quiet_period.py::test_view_commands_and_keys_refused_inside",
    "tests/usecases/test_quiet_period.py::test_accepted_after",
    "tests/usecases/test_quiet_period.py::test_reads_never_refused",
    "tests/unit/model/test_palette.py::test_missing_colour_refused_by_name",
    "tests/unit/model/test_palette.py::test_role_failing_a_limit_takes_text_colour",
    "tests/unit/model/test_palette_import.py::test_vscode_theme_yields_palette",
    "tests/unit/model/test_palette_import.py::test_terminal_profile_yields_palette",
    "tests/unit/model/test_palette_import.py::test_profile_without_colours_not_importable",
    "tests/unit/model/test_view_fold.py::test_fold_then_unfold_restores_wings_and_file",
    "tests/unit/model/test_view_fold.py::test_next_fold_remembers_what_was_opened_while_folded",
    "tests/contract/test_settings_store.py::test_start_restores_what_was_left",
    "tests/usecases/test_attach_rule.py::test_no_attach_without_pid_unless_explicit_open",
    "tests/usecases/test_start.py::test_new_session_found_by_difference",
    "tests/usecases/test_start.py::test_same_folder_launches_one_at_a_time",
    "tests/usecases/test_start.py::test_several_new_entries_select_none",
    "tests/unit/model/test_settings.py::test_corners_square_or_round_only",
    "tests/api/test_access.py::test_secret_on_every_request",
    "tests/api/test_access.py::test_code_works_once",
    "tests/api/test_access.py::test_foreign_origin_refused",
    "tests/api/test_access.py::test_host_is_loopback_name",
    "tests/api/test_access.py::test_reads_confined_after_resolving_links",
    "tests/api/test_access.py::test_control_token_opens_the_table_only",
    "tests/unit/test_log.py::test_log_fields_are_the_closed_list",
    "tests/cli/test_ade.py::test_no_backend_starts_nothing",
    "tests/cli/test_ade.py::test_stale_control_file_reported",
    "tests/unit/model/test_palette.py::test_builtin_text_contrast_at_least_4_5",
)


def gates_module():
    """`tools/gates.py`, loaded from its file (tools/ is no package); registered so its dataclasses resolve."""
    spec = importlib.util.spec_from_file_location("tools_gates", REPO / "tools" / "gates.py")  # by path
    module = importlib.util.module_from_spec(spec)                           # not run yet
    sys.modules[spec.name] = module                                          # a dataclass looks its module up
    spec.loader.exec_module(module)                                          # run: the table is built
    return module                                                            # the table and the runner


def defined(node_id: str) -> bool:
    """True when the id's file exists, defines its function at the top level, and holds a parameter's text as
    a literal (`test_x[call-sites]`: the string `call-sites`), read from the source."""
    path, _, name = node_id.partition("::")                                  # file and test
    function, _, param = name.partition("[")                                 # a parametrised case
    file = REPO / path                                                       # the test file
    if not file.is_file():                                                   # gone
        return False                                                         # not defined
    tree = ast.parse(file.read_text(encoding="utf-8"))                       # its syntax
    names = {n.name for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}  # top level
    texts = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    return function in names and (not param or param.rstrip("]") in texts)  # the function, and its case


def marks(node_id: str) -> str:
    """The text of the id's file, to read which markers it carries (`pytest.mark.browser`, `pytest.mark.real`)."""
    return (REPO / node_id.partition("::")[0]).read_text(encoding="utf-8")   # the whole file


def test_every_gate_and_every_extra_row_is_in_the_table_once():
    # Catches: a gate or an extra row missing from the table, or listed twice.
    names = [gate.name for gate in gates_module().TABLE]                     # in the table's order
    for name in GATES + EXTRA:                                               # every row the documents name
        assert names.count(name) == 1, name                                  # exactly once
    assert len(names) == len(set(names))                                     # no row twice, the others included


def test_each_row_says_how_it_is_checked_and_what_it_means():
    # Catches: a row checked in no stated way, or a row with no sentence to say what it proves.
    for gate in gates_module().TABLE:                                        # every row
        assert gate.how in HOWS, gate.name                                   # one of the four words
        assert len(gate.sentence) >= 20, gate.name                           # a sentence, not a word


def test_every_automated_or_browser_gate_names_an_id_run_the_right_way():
    # Catches: a gate called proven with no test behind it, a browser test put in the plain run (deselected there:
    # a silence), or a plain test put in the browser run.
    for gate in gates_module().TABLE:                                        # every row
        if gate.how == "automated":                                          # the plain verifier
            assert gate.ids, gate.name                                       # at least one id
        if gate.how == "browser":                                            # headless Chrome
            assert gate.browser_ids, gate.name                               # at least one id
        for node_id in gate.ids:                                             # the plain run's
            text = marks(node_id)                                            # its file
            assert "mark.browser" not in text and "mark.real" not in text, node_id  # collected without --e2e
        for node_id in gate.browser_ids:                                     # the browser run's
            text = marks(node_id)                                            # its file
            assert "mark.browser" in text and "mark.real" not in text, node_id  # collected with --e2e alone


def test_every_id_is_a_test_defined_in_its_file():
    # Catches: an id that was renamed or moved during the build and would not collect.
    for gate in gates_module().TABLE:                                        # every row
        for node_id in gate.ids + gate.browser_ids + gate.real_ids:          # every id it names
            assert defined(node_id), f"{gate.name}: {node_id}"               # in the source today


def test_the_real_session_gates_name_no_id_the_verifier_runs():
    # Catches: a test that starts real sessions put in a run of this tool, or a real gate called proven by a run.
    module = gates_module()                                                  # the table and the runner
    run = {node_id for gate in module.TABLE for node_id in gate.ids + gate.browser_ids}  # what the tool runs
    for gate in module.TABLE:                                                # every row
        if gate.name in REAL:                                                # the three of `REAL`
            assert gate.how == "real session", gate.name                     # never run by the tool
        if gate.how in ("real session", "a person"):                         # open until seen
            assert gate.ids == () and gate.browser_ids == (), gate.name      # nothing the verifier runs
            assert STATE.match(gate.state), gate.name                        # dated, or «not run»
            for node_id in gate.real_ids:                                    # the tests a person's go runs
                assert node_id not in run and "mark.real" in marks(node_id), node_id
        else:                                                                # proven by this tree's runs
            assert gate.real_ids == () and gate.state == "", gate.name       # nothing claimed beside the run


def test_every_planned_id_is_in_the_table_or_has_a_named_successor():
    # Catches: an id of the first list dropped in silence, or a successor that is not the one the table runs.
    module = gates_module()                                                  # the table
    named = {node_id for gate in module.TABLE for node_id in gate.ids}       # what the plain run runs
    renamed = {old: new for gate in module.TABLE for old, new in gate.renamed}  # the first id → today's
    for old, new in renamed.items():                                         # each change of name
        assert not defined(old) and old in PLAN_IDS, old                     # gone from the source, a first one
        assert all(node_id in named for node_id in new), old                 # its successors are run
    for node_id in PLAN_IDS:                                                 # each id of the first list
        assert node_id in named or node_id in renamed, node_id               # still run, or renamed


def test_the_two_runs_are_the_plain_ids_and_the_browser_ids_with_e2e():
    # Catches: a browser id run without --e2e (deselected in silence), --e2e-real in a run, or an id run twice.
    module = gates_module()                                                  # the table and the runner
    plain, browser = module.runs(module.TABLE)                               # the two pytest argument lists
    assert "--e2e" not in plain and "--e2e" in browser                       # the browser one alone with --e2e
    assert "--e2e-real" not in plain + browser                               # never a real session
    want_plain = list(dict.fromkeys(i for g in module.TABLE for i in g.ids))  # in order, once each
    want_browser = list(dict.fromkeys(i for g in module.TABLE for i in g.browser_ids))
    assert [a for a in plain if "::" in a] == want_plain                     # exactly the plain ids
    assert [a for a in browser if "::" in a] == want_browser                 # exactly the browser ids


def test_a_requested_id_that_did_not_collect_is_named():
    # Catches: an id deselected or not found while the run of the others passes (a missing gate test as a silence).
    module = gates_module()                                                  # the runner's helper
    collected = ["tests/a.py::test_one", "tests/b.py::test_two[x]", "tests/b.py::test_two[y]"]  # made up
    assert module.not_collected(["tests/a.py::test_one", "tests/b.py::test_two"], collected) == []
    assert module.not_collected(["tests/b.py::test_two[x]", "tests/c.py::test_three"], collected) == [
        "tests/c.py::test_three"]                                            # the one that is not there
    assert module.not_collected(["tests/a.py::test_on"], collected) == ["tests/a.py::test_on"]  # no prefix match

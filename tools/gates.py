"""The gates (of gate 8, its half 8a: the other half, 8b, a session where an optional layer's
own tooling is live, is that layer's gate, kept with it) and the extra rows, as data, with the tests that
prove each one on this tree.

    .venv/bin/python tools/gates.py           # run every automated id, then every browser id with --e2e
    .venv/bin/python tools/gates.py --list    # print the table; run nothing

Run with no argument it first asks pytest to collect exactly the ids it names (a browser id with `--e2e`), and fails
if one of them does not collect: a missing gate test is an error, never a silence. Then it runs them and
exits with pytest's code. The gates that need a real session are never run here: their row carries what was seen,
with its date and Claude Code's version, or «not run»; `tests/e2e/test_real.py` runs on a person's go only, with
`--e2e --e2e-real`.
"""
import argparse                                                              # --list
import subprocess                                                            # pytest, as the verifier runs it
import sys                                                                   # the interpreter, the exit code
from dataclasses import dataclass                                            # one row of the table
from pathlib import Path                                                     # the root

REPO = Path(__file__).resolve().parents[1]                                   # the repository's root
HOWS = ("automated", "browser", "real session", "a person")                  # the four ways a row is checked
REAL_TEST = "tests/e2e/test_real.py::test_gates_7_and_8a_on_real_sessions"  # gates 7, 8a and R1, on a go
BYTES = "tests/usecases/test_terminal_bytes.py::"                            # gate 2's own file
GUARD = "tests/test_guard.py::test_rule_holds_on_the_tree"                   # one rule of the guard per case
SEAM = "tests/layer/"                                                        # gate 9's folder: the layer's seam
DIFF = "tests/usecases/test_diff_groups.py::"                                # gate 12's file
QUIET = "tests/usecases/test_quiet_period.py::"                              # gate 13's file
ACCESS = "tests/api/test_access.py::"                                        # the access row's file


@dataclass(frozen=True)
class Gate:
    """One row: a gate or an extra row, how it is checked and what proves it."""
    name: str                                                                # «1» … «16», «8a», or an extra row's name
    sentence: str                                                            # what it asks, in words
    how: str                                                                 # one of HOWS
    ids: tuple[str, ...] = ()                                                # run by the plain verifier
    browser_ids: tuple[str, ...] = ()                                        # run with --e2e (headless Chrome)
    real_ids: tuple[str, ...] = ()                                           # need --e2e-real: never run here
    state: str = ""                                                          # a real or a person's row: what was seen
    renamed: tuple[tuple[str, tuple[str, ...]], ...] = ()                    # an id first named → the ids that prove it


TABLE: tuple[Gate, ...] = (
    Gate("1", "each row carries exactly the `state`, `status`, `waitingFor` of its entry in the same poll; the API "
         "returns the raw entry beside the row", "automated",
         ("tests/unit/model/test_session.py::test_row_carries_raw_state_status_waiting_for",
          "tests/unit/model/test_session.py::test_group_and_orange_for_each_state",
          "tests/api/test_rows.py::test_raw_entry_beside_row")),
    Gate("2", "no byte reaches a session's pty except from the page's input socket, or as an order of the session "
         "that leads the others, under its typing rule", "automated",
         (f"{GUARD}[pty-only-in-bridge]", f"{GUARD}[call-sites]", f"{BYTES}test_record_equals_sent_bytes",
          "tests/usecases/test_hub.py::test_restore_takes_the_layout_left_or_the_home_view",
          "tests/unit/model/test_shapes.py::test_a_fresh_start_is_the_session_alone",
          "tests/api/test_term_socket.py::test_text_frames_never_reach_the_pty",
          "tests/api/test_term_socket.py::test_only_the_owner_page_writes")),
    Gate("3", "a refused delete leaves session and files in place, and the app runs nothing further", "automated",
         ("tests/usecases/test_delete.py::test_refused_delete_runs_nothing_further",)),
    Gate("4", "the lines shown for a file equal the reference of D§5.6: tracked, untracked and deleted files",
         "automated", ("tests/usecases/test_changes_reference.py::test_tracked_untracked_deleted_equal_reference",)),
    Gate("5", "the tree follows a create, a rename and a delete (a rename is one `added` and one `deleted`)",
         "automated", ("tests/usecases/test_tree.py::test_tree_follows_create_rename_delete",
                       "tests/contract/test_fs_watch.py::test_event_vocabulary")),
    Gate("6", "start, stop, restart and attach issue exactly the command lines of D§5.4 and D§5.5, each in the "
         "working directory stated there", "automated",
         ("tests/usecases/test_command_lines.py::test_start_for_person_and_for_caller",
          "tests/usecases/test_command_lines.py::test_stop_restart_attach")),
    Gate("7", "goal 2: the keys of D§5.5 reach a real session while the list stays on screen", "real session",
         real_ids=(REAL_TEST,),
         state="observed on 2026-11-13, Claude Code 2.1.323: in part, run 3 of tests/e2e/test_real.py: a session "
               "started from the new-session panel, selected and attached by the app, took text, Shift+Enter (a "
               "second line, no submit), the up and down arrows, Ctrl+C, a paste, Ctrl+R then Esc, Ctrl+O then Esc "
               "and Shift+Tab, with the list on screen; Tab, Ctrl+B, Enter with a reply, PgUp and PgDn were not "
               "reached, and run 4 stopped before any key. Not passed."),
    Gate("8a", "goal 6, a folder without the framework's hooks: a Claude Code permission prompt appears in a session "
         "started from the app and is answered in the pane", "real session", real_ids=(REAL_TEST,),
         state="not run to the gate: the runs of 2026-11-13 (Claude Code 2.1.323) stopped before a permission "
               "prompt appeared (run 3 on its own base-screen check, run 4 on a listing without a pid)."),
    Gate("9", "goal 7: with no layer no row carries `layer` and the page loads no extension; with the made-up layer "
         "the three parts of the seam work: the package's outcome said once at start (a failing one leaves the rows "
         "intact), a row's answer passed on as given or `failed` alone, the layer's page files under `layer/` and its "
         "module imported in the one form", "automated",
         (f"{SEAM}test_seam_start.py::test_no_package_says_none_once_and_nothing_of_a_layer_exists",
          f"{SEAM}test_seam_start.py::test_a_well_behaved_package_is_installed_and_its_refused_addresses_counted",
          f"{SEAM}test_seam_start.py::test_anything_raised_by_the_import_or_by_install_is_failed_and_the_app_starts",
          f"{SEAM}test_seam_rows.py::test_an_answer_is_passed_on_as_given",
          f"{SEAM}test_seam_rows.py::test_a_raise_gives_that_row_failed_alone_said_once_per_row_and_type",
          f"{SEAM}test_seam_files.py::test_served_under_layer_with_the_page_s_headers_and_never_in_the_page_s_place",
          f"{SEAM}test_address_form.py::test_both_sides_hold_the_same_form"),
         browser_ids=("tests/e2e/test_layer_seam.py::test_the_made_up_layer_draws_after_the_spacer_with_its_sheet_from_layer",
                      "tests/e2e/test_layer_seam.py::test_without_a_layer_nothing_is_loaded_and_nothing_stands_after_the_spacer")),
    Gate("10", "goal 8: every command name the page sends is in the table; the page's path and the control "
         "endpoint reach the same handler and give the same answer for the same arguments; the stated differences "
         "hold (a person's start in the pane, the cap and the quiet period for callers only, person-only commands "
         "refused to callers)", "automated",
         (f"{GUARD}[page-commands]", f"{GUARD}[page-network]",
          "tests/api/test_both_ways.py::test_same_answer_page_and_control",
          "tests/api/test_both_ways.py::test_stated_differences_hold",
          "tests/unit/model/test_keymap.py::test_unknown_command_name_refused")),
    Gate("11", "the follow rule: a changed `name`, `cwd` or `sessionId` re-roots title, tree, diff and transcript "
         "readers", "automated", ("tests/usecases/test_follow_rule.py::test_changed_name_cwd_session_id_reroot",)),
    Gate("12", "the two diff groups: touched and changed files first, a subagent's included, the others second; a "
         "row's counts are the first group's sums", "automated",
         (f"{DIFF}test_touched_first_others_second", f"{DIFF}test_subagent_paths_included",
          f"{DIFF}test_worktree_subagent_paths_excluded", f"{DIFF}test_union_over_the_row_s_conversations",
          f"{DIFF}test_row_counts_are_first_group_sums")),
    Gate("13", "an outside command that changes the shared view is refused inside the quiet period "
         "and accepted after it; reads never are", "automated",
         (f"{QUIET}test_view_commands_refused_inside", f"{QUIET}test_accepted_after",
          f"{QUIET}test_reads_never_refused"),
         renamed=((f"{QUIET}test_view_commands_and_keys_refused_inside", (f"{QUIET}test_view_commands_refused_inside",)),)),
    Gate("14", "goal 9: a palette file missing a colour is refused with the colour named; a VS Code theme and a "
         "terminal profile each yield a valid palette; a role colour that fails a limit takes the text colour; a "
         "profile with no stored colours is listed as not importable", "automated",
         ("tests/unit/model/test_palette.py::test_missing_colour_refused_by_name",
          "tests/unit/model/test_palette.py::test_role_failing_a_limit_takes_text_colour",
          "tests/unit/model/test_palette_import.py::test_vscode_theme_yields_palette",
          "tests/unit/model/test_palette_import.py::test_terminal_profile_yields_palette",
          "tests/unit/model/test_palette_import.py::test_profile_without_colours_not_importable")),
    Gate("15", "goal 8, for real: a Claude Code session in its usual permission mode lists the commands, selects a "
         "session, reads its diff, and is refused a start", "real session",
         state="not run: no test exists for it; the client's path is proven on fakes only (gate 10, client)."),
    Gate("16", "goal 10: folding then unfolding gives back the same wings and the same open file; what was opened "
         "while folded is what the next fold remembers; a start restores what was left", "automated",
         ("tests/unit/model/test_view_fold.py::test_fold_then_unfold_restores_wings_and_file",
          "tests/unit/model/test_view_fold.py::test_next_fold_remembers_what_was_opened_while_folded",
          "tests/contract/test_settings_store.py::test_start_restores_what_was_left")),
    Gate("attach rule", "D§5.5: no attach without a listed process unless an explicit open, whoever asks: the "
         "arrows, the rest timer, «as left» at start, an outside `select`", "automated",
         ("tests/usecases/test_attach_rule.py::test_no_attach_without_pid_unless_explicit_open",)),
    Gate("starting", "D§5.4: a new session is the entry new in the list for its folder; launches in one folder run "
         "one at a time; several new entries select none", "automated",
         ("tests/usecases/test_start.py::test_new_session_found_by_difference",
          "tests/usecases/test_start.py::test_same_folder_launches_one_at_a_time",
          "tests/usecases/test_start.py::test_several_new_entries_select_none")),
    Gate("corners", "`corners` is `square` or `round` only; a box takes its radius from `--radius` alone; the "
         "setting answers the same both ways", "automated",
         ("tests/unit/model/test_settings.py::test_corners_square_or_round_only", f"{GUARD}[page-radius]",
          "tests/api/test_both_ways.py::test_same_answer_page_and_control")),
    Gate("access", "D§5.3: the secret on every request, the one-time code works once, a foreign origin is refused, "
         "the host is a loopback name; reads confined after resolving links; the control token opens the table "
         "only; the log's fields are a closed list", "automated",
         (f"{ACCESS}test_secret_on_every_request", f"{ACCESS}test_code_works_once",
          f"{ACCESS}test_foreign_origin_refused", f"{ACCESS}test_host_is_loopback_name",
          "tests/api/test_confined.py::test_reads_confined_after_resolving_links",
          "tests/api/test_access_control.py::test_control_token_opens_the_table_only",
          "tests/unit/test_log.py::test_log_fields_are_the_closed_list"),
         renamed=((f"{ACCESS}test_reads_confined_after_resolving_links",
                   ("tests/api/test_confined.py::test_reads_confined_after_resolving_links",)),
                  (f"{ACCESS}test_control_token_opens_the_table_only",
                   ("tests/api/test_access_control.py::test_control_token_opens_the_table_only",)))),
    Gate("client", "with no backend `ade <command>` starts nothing; a stale control file is reported", "automated",
         ("tests/cli/test_ade.py::test_no_backend_starts_nothing", "tests/cli/test_ade.py::test_stale_control_file_reported")),
    Gate("built-in palettes", "every built-in palette's text reaches 4.5 to 1 on its ground", "automated",
         ("tests/unit/model/test_palette.py::test_builtin_text_contrast_at_least_4_5",)),
    Gate("notices", "the licence is the GNU AGPL version 3's text and the third-party notices are what the pinned "
         "dependencies' own files generate", "automated",
         ("tests/unit/test_notices.py::test_the_licence_is_agpl_3_0s_text_copied_whole",
          "tests/unit/test_notices.py::test_the_third_party_notices_are_what_the_pinned_dependencies_generate",
          "tests/unit/test_notices.py::test_every_runtime_package_has_an_entry_and_no_build_tool_has_one")),
    Gate("R1", "a session started in the pane outlives the close of its launch's pty and of its attach's pty, with "
         "the same process (the open risk R1 of stage 2)", "real session", real_ids=(REAL_TEST,),
         state="observed on 2026-11-13, Claude Code 2.1.323: in half, run 3 of tests/e2e/test_real.py: the session "
               "outlived its launch's pty, closed by the selection, and ran on; the close of its attach's pty with "
               "the page was not observed. Not passed."),
)


def runs(table: "tuple[Gate, ...]") -> "tuple[list[str], list[str]]":
    """The two pytest command lines: the plain ids, then the browser ids with `--e2e`; each id once, in order."""
    plain = list(dict.fromkeys(i for gate in table for i in gate.ids))       # the plain verifier's ids
    browser = list(dict.fromkeys(i for gate in table for i in gate.browser_ids))  # headless Chrome's ids
    base = [sys.executable, "-m", "pytest", "-q"]                            # as the verifier runs it
    return base + plain, base + ["--e2e"] + browser                          # never --e2e-real


def not_collected(requested: "list[str]", collected: "list[str]") -> "list[str]":
    """The requested ids that did not collect: an id is there when a collected id equals it, or is one of its
    parametrised cases (`id[…]`)."""
    return [i for i in requested if not any(c == i or c.startswith(i + "[") for c in collected)]  # in order


def collect(argv: "list[str]") -> "list[str]":
    """The node ids pytest collects for one command line (`--collect-only`), deselected ones left out."""
    done = subprocess.run(argv + ["--collect-only"], cwd=REPO, capture_output=True, text=True)  # nothing runs
    return [line.strip() for line in done.stdout.splitlines() if line.startswith("tests/") and "::" in line]


def run_all(table: "tuple[Gate, ...]") -> int:
    """Collect, then run, each of the two command lines; 0 only when every id collected and passed."""
    for label, argv in zip(("automated", "browser"), runs(table)):           # the plain run first
        ids = [a for a in argv if "::" in a]                                 # the ids of this run
        if not ids:                                                          # no row needs this run
            continue                                                         # the next one
        missing = not_collected(ids, collect(argv))                          # a gate test gone or deselected
        base = [a for a in argv if "::" not in a]                            # the command line without its ids
        if len(missing) > 1:                                                 # one id not found stops all collection
            missing = [i for i in missing if not_collected([i], collect(base + [i]))]  # each asked alone
        for node_id in missing:                                              # each one named
            print(f"NOT COLLECTED ({label}): {node_id}", flush=True)         # never a silence
        if missing:                                                          # the run would hide them
            print(f"GATES FAIL: {len(missing)} {label} ids did not collect", flush=True)  # the last line
            return 1                                                         # failed
        code = subprocess.run(argv, cwd=REPO).returncode                     # pytest's own output on the terminal
        if code != 0:                                                        # a gate test failed
            print(f"GATES FAIL: the {label} run exited {code}", flush=True)  # the last line
            return code                                                      # its code
    print(summary(table), flush=True)                                        # what passed and what is open
    return 0                                                                 # every id collected and passed


def summary(table: "tuple[Gate, ...]") -> str:
    """The last lines: the rows proven by this run, and the open ones with how they are checked."""
    proven = [g.name for g in table if g.how in ("automated", "browser")]   # run here, all passed
    still = [f"{g.name} ({g.how})" for g in table if g.how not in ("automated", "browser")]  # never run here
    plain, browser = runs(table)                                             # how many ids each run had
    count = sum("::" in a for a in plain), sum("::" in a for a in browser)  # the two counts
    return (f"GATES PASS: {len(proven)} rows proven on this tree by {count[0]} automated and {count[1]} browser ids: "
            f"{', '.join(proven)}\nOPEN, never run by this tool: {', '.join(still)}")  # two lines


def listing(table: "tuple[Gate, ...]") -> str:
    """The table as text: each row, how it is checked, its ids, what was seen, the first ids renamed."""
    lines = []                                                               # filled below
    for gate in table:                                                       # every row
        lines.append(f"gate {gate.name} · {gate.how}")                       # the head
        lines.append(f"  {gate.sentence}")                                   # what it asks
        lines += [f"  {i}" for i in gate.ids]                                # the plain run's ids
        lines += [f"  --e2e {i}" for i in gate.browser_ids]                  # the browser run's ids
        lines += [f"  --e2e --e2e-real, on a person's go: {i}" for i in gate.real_ids]  # never run here
        lines += [f"  {gate.state}"] if gate.state else []                   # what was seen, with its date
        lines += [f"  plan §6 named {old} → {', '.join(new)}" for old, new in gate.renamed]  # the build renamed it
    return "\n".join(lines)                                                  # one text


def main(argv: "list[str] | None" = None) -> int:
    """`--list` prints the table; with no argument the gates' ids are collected and run."""
    parser = argparse.ArgumentParser(description="the gates of D§5.13 and plan §6, run on this tree")  # the options
    parser.add_argument("--list", action="store_true", help="print the table and run nothing")  # read-only
    args = parser.parse_args(argv)                                           # parsed
    if args.list:                                                            # the table only
        print(listing(TABLE))                                                # shown
        return 0                                                             # nothing run
    return run_all(TABLE)                                                    # collected, then run


if __name__ == "__main__":                                                   # run as a script
    sys.exit(main())                                                         # pytest's code, or 1

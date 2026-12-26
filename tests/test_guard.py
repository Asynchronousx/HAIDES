"""The mechanical guard: every rule, run on the real tree. Green at every commit.

Each rule is proved to bite in `tests/guard/test_matchers.py`; its exceptions, one reason each, are in
`tests/guard/exceptions.py`.
"""
import shutil                                                                # the PATH lookup
from pathlib import Path                                                     # the root

import pytest                                                                # parametrised rules

from tests import conftest                                                   # the CLIs that fail
from tests.guard import measure, rules_outside, rules_page, rules_py         # the rules and the measurements
from tests.guard import rules_claude                                         # Claude Code, behind its port
from tests.guard import rules_clis                                           # the CLIs a file describes
from tests.guard import rules_git                                            # where git is asked
from tests.guard import rules_shell                                          # the shell's
from tests.guard import rules_sheets                                         # the look's values, by name
from tests.guard import rules_tags                                           # no build tag in the prose
from tests.guard.exceptions import ALLOWED, PENDING_SITES                    # the exceptions

REPO = Path(__file__).resolve().parents[1]                                   # the repository's root
RULES = {                                                                    # name → rule(root) → violations
    "py-sizes": rules_py.py_sizes, "layers": rules_py.layers, "pty-only-in-bridge": rules_py.pty_only_in_bridge,
    "hidden-functions": rules_py.hidden_functions, "defined-twice": rules_py.defined_twice,
    "names-not-there": rules_py.names_not_there,
    "call-sites": rules_py.call_sites, "named-executables": rules_py.named_executables,
    "git-allow-list": rules_py.git_allow_list, "git-asked": rules_git.git_asked,
    "outside-calls": rules_outside.outside_calls,
    "dependencies": rules_outside.dependencies, "retired-word": rules_outside.retired_word,
    "host-names": rules_outside.host_names, "cli-names": rules_clis.cli_names,
    "claude-fields": rules_claude.claude_fields, "claude-behind-its-port": rules_claude.claude_behind_its_port,
    "layer-package": rules_py.layer_package, "page-extension-import": rules_page.page_extension_import,
    "no-skips": rules_outside.no_skips, "page-sizes": rules_page.page_sizes, "page-network": rules_page.page_network,
    "page-commands": rules_page.page_commands, "page-radius": rules_page.page_radius,
    "page-imports": rules_page.page_imports,
    "sheet-values": rules_sheets.sheet_values, "sheet-capitals": rules_sheets.sheet_capitals,
    "shell-sizes": rules_shell.shell_sizes, "shell-processes": rules_shell.shell_processes,
    "shell-network": rules_shell.shell_network, "shell-product-file": rules_shell.shell_product_file,
    "shell-sandbox": rules_shell.shell_sandbox, "shell-module-kinds": rules_shell.shell_module_kinds,
    "shell-check-skips": rules_shell.shell_check_skips, "shell-host": rules_shell.shell_host,
    "build-tag": rules_tags.build_tags,
}


@pytest.mark.parametrize("name", sorted(RULES))
def test_rule_holds_on_the_tree(name):
    """No violation of the rule anywhere in the repository."""
    assert RULES[name](REPO) == []                                           # the violations are the message


@pytest.mark.parametrize("cli", ["claude", "agy", "codex", "opencode", "pi", "dcode"])
def test_a_failing_cli_is_first_on_the_path(cli):
    """A test that would start a session of any CLI finds the fake that fails; the fake is read, never run."""
    found = shutil.which(cli)                                                # what a subprocess would start
    assert found is not None and Path(found).parent == conftest.FAKE_DIR     # the fake's folder wins the lookup
    assert Path(found).read_text(encoding="utf-8") == conftest.FAILING.format(cli)  # and it is the script that fails
    assert "exit 97" in conftest.FAILING                                     # its only effect


def test_every_exception_states_its_reason():
    """One reason per entry, and a stage per pending call site."""
    reasons = [reason for entries in ALLOWED.values() for reason in entries.values()]  # every reason
    assert all(len(reason) >= 20 for reason in reasons)                      # a sentence, not a word
    assert all(stage.startswith("stage ") for stage in PENDING_SITES.values())  # who builds each site


def test_measurements_are_computed():
    """The numbers of `measure.report` come out of the guard's own walkers."""
    text = measure.report(REPO)                                              # sizes, longest function, import graph
    assert "longest function:" in text and "total in" in text                # both summaries are there

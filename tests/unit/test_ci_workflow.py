"""The CI's workflow files and its image hold to their hardening, read line by line (no YAML library is in the
environment, and none is added): every action pinned by a full commit hash with its tag in a comment; a read-only
permission at the top, `contents: write` on the release job alone and `pages: write` with `id-token: write` on the
pages job alone (what a GitHub Pages deploy needs); every `run:` step one of the five scripts of
`tools/`, never an inline list of commands; no `pull_request_target`; no secret but the default token; a concurrency
group that cancels a superseded run; a time bound on every job. The build image's last stage stays the packaging one
(`packaging/build.py image` builds the last), and the `ci` stage is not it. The five scripts are POSIX `sh` with
`set -eu`, runnable as they are.
"""
import os                                                                    # whether a script is runnable
import re                                                                    # the lines' forms
from pathlib import Path                                                     # files

REPO = Path(__file__).resolve().parents[2]                                   # the repository's root
WORKFLOWS = REPO / ".github" / "workflows"                                   # where the CI reads them
SCRIPTS = ("ci_checks.sh", "ci_container.sh", "ci_browser.sh", "ci_native.sh", "ci_release.sh")  # under tools/
USES = re.compile(r"^\s*(?:-\s+)?uses:\s*(\S+)\s*(#.*)?$")                    # an action, and its comment
PINNED = re.compile(r"^[\w.-]+/[\w./-]+@[0-9a-f]{40}$")                       # owner/name@<a full commit hash>
TAG = re.compile(r"^#\s*v\d+(?:\.\d+)*\s*$")                                 # `# v1.2.3`: the tag the hash is
RUN = re.compile(r"^\s*(?:-\s+)?run:\s*(.*)$")                                # a step's command
SCRIPT = re.compile(r"^tools/ci_(?:checks|container|browser|native|release)\.sh(?:\s+[\w./-]+)*$")  # one script, plain words
WRITE = re.compile(r"^(\s*)([\w-]+):\s*write\b")                              # a permission that writes
JOB_WRITES = {"release": {"contents"}, "pages": {"pages", "id-token"}}      # the jobs that may write, and what
SECRET = re.compile(r"secrets\.(\w+)")                                        # a secret named
STAGE = re.compile(r"^FROM\s+\S+\s+AS\s+(\S+)\s*$", re.I | re.M)              # a stage of the Containerfile


def block(lines: "list[str]", key: str) -> "list[str] | None":
    """The value of a top-level `key:` and the lines indented under it, stripped; None when the file has no such key."""
    for i, line in enumerate(lines):                                         # from the top
        if not line.startswith(f"{key}:"):                                   # not this key at the top level
            continue                                                         # the next line
        found = [line.split(":", 1)[1].strip()] if line.split(":", 1)[1].strip() else []  # an inline value
        for under in lines[i + 1:]:                                          # what is indented under it
            if under.strip() and not under.startswith((" ", "#")):           # the next top-level key
                break                                                        # the block ends
            if under.strip() and not under.lstrip().startswith("#"):         # a line of the block
                found.append(under.strip())                                  # kept
        return found                                                         # the key's lines
    return None                                                              # no such key


def jobs(lines: "list[str]") -> "dict[str, list[str]]":
    """Each job's own lines by its id: the keys two spaces in under `jobs:`."""
    found: "dict[str, list[str]]" = {}                                       # id → its lines
    inside, current = False, None                                            # under `jobs:`; the job read now
    for line in lines:                                                       # from the top
        if line.strip() and not line.startswith((" ", "#")):                 # a top-level key
            inside, current = line.startswith("jobs:"), None                 # in or out of `jobs:`
        elif inside and re.match(r"^  [\w-]+:\s*$", line):                   # a job's id
            current = line.strip()[:-1]                                      # its name
            found[current] = []                                              # its lines follow
        elif inside and current is not None:                                 # a line of that job
            found[current].append(line)                                      # kept
    return found                                                             # in the file's order


def step_rules(lines: "list[str]") -> "list[str]":
    """Every action pinned by a full hash with its tag in a comment; every `run:` one of the five scripts."""
    out = []                                                                 # violations
    for number, line in enumerate(lines, 1):                                 # each line
        if (used := USES.match(line)) and not PINNED.match(used.group(1)):   # a tag, a branch, a local action
            out.append(f"{number}: the action {used.group(1)} is not pinned by a full commit hash")
        elif used and not TAG.match(used.group(2) or ""):                    # pinned, but which tag is it?
            out.append(f"{number}: the action {used.group(1)} carries no `# v…` comment naming its tag")
        if (run := RUN.match(line)) and not SCRIPT.match(run.group(1).strip()):  # a command list or a block
            out.append(f"{number}: a run step that is not one of the five scripts of tools/: {run.group(1)!r}")
    return out                                                               # empty when every step is a script


def top_rules(lines: "list[str]", text: str) -> "list[str]":
    """Read-only at the top, a concurrency group that cancels, no `pull_request_target`, no secret but the token."""
    out = []                                                                 # violations
    granted = block(lines, "permissions")                                    # the top-level permissions
    if granted is None or not granted or not all(re.match(r"^([\w-]+:\s*read|read-all|\{\})$", g) for g in granted):
        out.append(f"the top-level permissions are not read-only: {granted}")  # missing, or one that writes
    cancels = block(lines, "concurrency") or []                              # the concurrency group
    if "cancel-in-progress: true" not in cancels or not any(c.startswith("group:") for c in cancels):
        out.append("no concurrency group that cancels a superseded run")     # two runs of one ref at once
    if "pull_request_target" in text:                                        # a trigger that runs with secrets
        out.append("pull_request_target is used")                            # on a stranger's code
    out += [f"the secret {name} is used" for name in SECRET.findall(text) if name != "GITHUB_TOKEN"]
    return out                                                               # empty when the top holds


def job_rules(lines: "list[str]") -> "list[str]":
    """A time bound on every job; a permission that writes only as `contents: write` of the job named `release`, or
    as `pages: write` and `id-token: write` of the job named `pages` (`JOB_WRITES`)."""
    out = []                                                                 # violations
    for name, own in jobs(lines).items():                                    # each job
        if not any(re.match(r"^    timeout-minutes:\s*\d+\s*$", line) for line in own):  # its own bound
            out.append(f"the job {name} has no timeout-minutes")             # six hours by default
        for line in own:                                                     # its lines
            if (writes := WRITE.match(line)) and writes.group(2) not in JOB_WRITES.get(name, set()):  # not its own
                out.append(f"the job {name} is granted {writes.group(2)}: write")  # more than its deploy needs
    top_writes = [line for line in lines if WRITE.match(line) and len(WRITE.match(line).group(1)) <= 2]
    out += [f"a permission that writes at the top: {line.strip()}" for line in top_writes]  # never for all jobs
    return out                                                               # empty when every job holds


def violations(text: str) -> "list[str]":
    """Every rule broken by one workflow file's text."""
    lines = text.splitlines()                                                # read line by line
    return step_rules(lines) + top_rules(lines, text) + job_rules(lines)     # in this order


def stages(text: str) -> "list[str]":
    """The names of the Containerfile's stages, in order."""
    return STAGE.findall(text)                                               # `FROM … AS <name>`


def stage_rules(text: str) -> "list[str]":
    """The packaging stage, `tools`, last (what `build.py image` builds); a `ci` stage before it."""
    names = stages(text)                                                     # in order
    out = [] if names[-1:] == ["tools"] else [f"the last stage is {names[-1:]}, not the packaging stage tools"]
    return out + ([] if "ci" in names[:-1] else ["no ci stage before the last one"])  # the checks' own stage


def test_the_workflows_hold_to_their_hardening():
    # Catches: an action that can move under the same tag, a job that may write to the repository, an inline command
    # the local container run does not run, a stranger's pull request run with secrets, a job that never ends.
    files = sorted(WORKFLOWS.glob("*.y*ml"))                                 # every workflow file
    assert {"checks.yml", "release.yml", "pages.yml"} <= {f.name for f in files}  # the checks, the release, the site
    for file in files:                                                       # each one
        assert violations(file.read_text(encoding="utf-8")) == [], file.name


def test_every_script_is_a_step_of_a_workflow_and_the_draft_waits_for_the_other_systems():
    # Catches: a system's packages built by hand alone, or a draft made without waiting for them.
    texts = {f.name: f.read_text(encoding="utf-8") for f in WORKFLOWS.glob("*.y*ml")}  # every workflow
    started = [name for name in SCRIPTS if any(f"- run: tools/{name}\n" in text for text in texts.values())]
    assert started == ["ci_container.sh", "ci_browser.sh", "ci_native.sh", "ci_release.sh"]  # the container runs the first
    native, release = (jobs(texts["release.yml"].splitlines())[name] for name in ("native", "release"))  # its two jobs
    assert "    needs: native" in release                                    # both systems, or no draft
    made, asked = "          name: packages-${{ matrix.system }}", "          pattern: packages-*"  # handed on by name
    assert made in native and asked in release and "          path: packaging/out/others" in release  # where it is read
    assert [line.split()[-1] for line in native if "- system:" in line] == ["macos", "windows"]  # as the script asks


def test_the_browser_suite_is_divided_whole_over_its_machines():
    # Catches: a part dropped from the list: a third of the suite that nobody runs, under a green check.
    lines = jobs((WORKFLOWS / "checks.yml").read_text(encoding="utf-8").splitlines())["browser"]  # its job
    given = next(line for line in lines if line.strip().startswith("part: "))  # one machine a part
    parts = re.findall(r'"([^"]+)"', given)                                  # as it names them
    assert parts and parts == [f"{k}/{len(parts)}" for k in range(1, len(parts) + 1)]  # every one, once
    assert "          ADE_BROWSER_PART: ${{ matrix.part }}" in lines         # and the script is told which


def test_the_build_images_last_stage_is_the_packaging_one():
    # Catches: a stage added at the end silently replacing the packaging image that `build.py image` builds.
    text = (REPO / "packaging" / "Containerfile").read_text(encoding="utf-8")  # the real file
    assert stage_rules(text) == [], stages(text)                             # the packaging stage last, `ci` before


def test_the_five_scripts_are_posix_sh_with_set_eu_and_runnable():
    # Catches: a script that goes on after a failure or an unset variable, needs bash, or cannot be run as the
    # workflow calls it.
    for name in SCRIPTS:                                                     # each entry
        path = REPO / "tools" / name                                         # under tools/
        lines = path.read_text(encoding="utf-8").splitlines()                # its lines
        assert lines[0] == "#!/bin/sh" and "set -eu" in lines, name          # POSIX sh, stopping at a failure
        assert os.access(path, os.X_OK), name                                # runnable by its path


def planted(old: str, new: str) -> "list[str]":
    """The violations of the checks workflow with `old` replaced by `new` (which must be there)."""
    text = (WORKFLOWS / "checks.yml").read_text(encoding="utf-8")            # the real file
    assert old in text                                                       # the plant lands
    return violations(text.replace(old, new, 1))                             # the rules on it


def test_a_planted_unpinned_action_or_a_missing_tag_comment_is_found():
    # Catches: a rule that reads no `uses:` line, or one that takes a tag or a short hash for a pin.
    pin = "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1  # v7.0.1"  # the real line's value
    assert any("not pinned" in v for v in planted(pin, "actions/checkout@v7"))  # a tag
    assert any("not pinned" in v for v in planted(pin, "actions/checkout@3d3c42e"))  # a short hash
    assert any("no `# v…` comment" in v for v in planted(pin, pin.split("  #")[0]))  # pinned, tag unsaid


def test_a_planted_inline_command_is_found():
    # Catches: a step that runs commands the local container run never ran, as one line or as a block.
    run = "      - run: tools/ci_container.sh"                               # the real step
    assert any("not one of the five scripts" in v for v in planted(run, "      - run: pip install -e . && pytest"))
    assert any("not one of the five scripts" in v for v in planted(run, "      - run: |\n          pytest -q"))
    assert any("not one of the five scripts" in v for v in planted(run, "      - run: tools/ci_container.sh; curl x"))


def test_a_planted_write_trigger_secret_or_unbounded_job_is_found():
    # Catches: rules that would pass a workflow able to write, run strangers' code with secrets, or never end.
    assert any("not read-only" in v for v in planted("permissions:\n  contents: read", "permissions:\n  contents: write"))
    assert any("granted contents: write" in v for v in planted("    timeout-minutes: 60\n",
                                                               "    timeout-minutes: 60\n    permissions:\n"
                                                               "      contents: write\n"))  # a job not the release
    assert any("pull_request_target" in v for v in planted("  pull_request:", "  pull_request_target:"))
    assert any("secret DEPLOY_KEY" in v for v in planted("      - run: tools/ci_browser.sh",
                                                         "      - run: tools/ci_browser.sh\n        env:\n"
                                                         "          KEY: ${{ secrets.DEPLOY_KEY }}"))
    assert any("no timeout-minutes" in v for v in planted("    timeout-minutes: 60\n", ""))
    assert any("concurrency" in v for v in planted("cancel-in-progress: true", "cancel-in-progress: false"))


def planted_in(name: str, old: str, new: str) -> "list[str]":
    """The violations of the workflow `name` with `old` replaced by `new` (which must be there)."""
    text = (WORKFLOWS / name).read_text(encoding="utf-8")                    # the real file
    assert old in text                                                       # the plant lands
    return violations(text.replace(old, new, 1))                             # the rules on it


def test_the_pages_job_alone_may_write_pages_and_an_id_token():
    # Catches: a rule widened past the site's deploy: the pages job given more, another job given what the pages job
    # has, or the deploy's grant moved to the top, where every job of the file would hold it.
    grant = "      pages: write\n"                                          # the pages job's own grant
    assert any("job pages is granted contents: write" in v
               for v in planted_in("pages.yml", grant, grant + "      contents: write\n"))  # the pages job, more
    assert any("job checks is granted pages: write" in v
               for v in planted("    timeout-minutes: 60\n",
                                "    timeout-minutes: 60\n    permissions:\n      pages: write\n"))  # another job
    assert any("job checks is granted id-token: write" in v
               for v in planted("    timeout-minutes: 60\n",
                                "    timeout-minutes: 60\n    permissions:\n      id-token: write\n"))  # the token
    top = planted_in("pages.yml", "permissions:\n  contents: read\n", "permissions:\n  contents: read\n  pages: write\n")
    assert any("not read-only" in v for v in top) and any("writes at the top: pages: write" in v for v in top)


def test_a_ci_stage_put_last_is_found():
    # Catches: a rule that would not see the `ci` stage moved to the end, where `build.py image` would build it.
    text = (REPO / "packaging" / "Containerfile").read_text(encoding="utf-8")  # the real file
    start, end = text.index("FROM base AS ci"), text.index("# The `tools` stage")  # the `ci` stage's lines
    moved = text[:start] + text[end:] + "\n" + text[start:end]               # put after `tools`
    assert stages(moved)[-1] == "ci"                                         # the plant landed: `ci` last
    assert stage_rules(moved) == ["the last stage is ['ci'], not the packaging stage tools",
                                  "no ci stage before the last one"]         # both said

"""A scheduled job that did not succeed opens one public issue (spec 010, CON-OBS-002).

Security failed on 2026-12-22, 23 and 24 and told nobody. scripts/report-failure.sh runs
here against a fake `gh` that answers the issue list from a fixture and records every
other call, so the decisions are tested without the network.
"""
import json
import os
import re
import shutil
import subprocess

import pytest
import yaml

from conftest import REPO_ROOT

SCRIPT = REPO_ROOT / "scripts" / "report-failure.sh"
WORKFLOWS = REPO_ROOT / ".github" / "workflows"
REPORTER = "./.github/workflows/report-failure.yml"
TITLE = "Scheduled job did not succeed: Security / Dependency advisories"
RUN_URL = "https://github.com/o/r/actions/runs/1"
BODY = re.compile(
    r"Workflow: Security\nRun: " + re.escape(RUN_URL) + r"\nTime: \d{4}-\d\d-\d\d \d\d:\d\d UTC\n?")

FAKE_GH = r"""#!/usr/bin/env bash
if [ "$1" = "api" ]; then
  [ -z "${FAKE_LIST_FAILS:-}" ] || { echo "HTTP 502" >&2; exit 1; }
  printf '%s\n' "$*" > "$FAKE_DIR/list-args"
  while [ $# -gt 0 ]; do [ "$1" = "--jq" ] && q="$2"; shift; done
  exec jq -r "$q" "$FAKE_DIR/issues.json"
fi
printf '%s\0' "$@" >> "$FAKE_DIR/calls"; printf '\n\0' >> "$FAKE_DIR/calls"
"""


def bot_issue(number, title=TITLE, **extra):
    return {"number": number, "title": title,
            "user": {"login": "github-actions[bot]", "type": "Bot"}, **extra}


@pytest.fixture
def report(tmp_path):
    assert shutil.which("jq"), "this test needs jq to stand in for gh's --jq"
    gh = tmp_path / "gh"
    gh.write_text(FAKE_GH)
    gh.chmod(0o755)

    def run(result, issues=(), title=TITLE, **env):
        (tmp_path / "issues.json").write_text(json.dumps(list(issues)))
        calls = tmp_path / "calls"
        calls.unlink(missing_ok=True)
        proc = subprocess.run(
            ["bash", str(SCRIPT), title, result], capture_output=True, text=True, timeout=30,
            env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}",
                 "FAKE_DIR": str(tmp_path), "GH_REPO": "o/r", "RUN_URL": RUN_URL,
                 "WORKFLOW": "Security", **env})
        raw = calls.read_text() if calls.is_file() else ""
        return proc.returncode, [c.split("\0")[:-1] for c in raw.split("\n\0") if c]
    return run


@pytest.mark.parametrize("result", ["failure", "cancelled"])
def test_opens_one_issue_holding_only_workflow_run_and_time(report, result):
    rc, calls = report(result)
    assert rc == 0
    assert [c[:4] for c in calls] == [["issue", "create", "--title", TITLE]]
    assert calls[0][4] == "--body" and BODY.fullmatch(calls[0][5]), calls[0][5]


def test_a_later_failure_comments_instead_of_opening_another(report):
    rc, calls = report("failure", [bot_issue(7)])
    assert rc == 0
    assert [c[:3] for c in calls] == [["issue", "comment", "7"]]
    assert BODY.fullmatch(calls[0][4]), calls[0][4]


def test_the_next_success_closes_every_open_copy(report):
    rc, calls = report("success", [bot_issue(7), bot_issue(8)])
    assert rc == 0
    assert [c[:3] for c in calls] == [["issue", "close", "7"], ["issue", "close", "8"]]


def test_success_with_nothing_open_does_nothing(report):
    assert report("success") == (0, [])


def test_skipped_is_not_a_verdict(report):
    assert report("skipped", [bot_issue(7)]) == (0, [])


@pytest.mark.parametrize("other", [
    bot_issue(3, title=TITLE + " again"),
    bot_issue(4, pull_request={}),
    {"number": 5, "title": TITLE, "user": {"login": "someone", "type": "User"}},
])
def test_only_our_own_issue_is_touched(report, other):
    """The repository is public: anyone can open an issue with this title."""
    assert report("success", [other]) == (0, [])
    assert report("failure", [other])[1][0][:2] == ["issue", "create"]


def test_a_missing_result_is_refused_not_reported(report):
    rc, calls = report("", [bot_issue(7)])
    assert rc != 0 and calls == []


def test_a_failed_issue_list_goes_red_and_does_not_open_a_duplicate(report):
    rc, calls = report("failure", [bot_issue(7)], FAKE_LIST_FAILS="1")
    assert rc != 0 and calls == []


def test_every_open_issue_is_listed(report, tmp_path):
    report("failure")
    assert (tmp_path / "list-args").read_text().startswith(
        "api --paginate repos/o/r/issues?state=open")


# --- every scheduled job is wired to it ---------------------------------------
def scheduled():
    for p in sorted(WORKFLOWS.glob("*.y*ml")):
        doc = yaml.safe_load(p.read_text(encoding="utf-8"))
        triggers = doc.get(True, doc.get("on"))            # YAML parses `on:` as True
        if "schedule" in triggers:
            yield p.name, doc


SCHEDULED = dict(scheduled())


def test_the_known_schedules_are_found():
    assert {"canary.yml", "security.yml"} <= set(SCHEDULED)


@pytest.mark.parametrize("name", SCHEDULED)
def test_every_scheduled_job_reports_under_its_own_title(name):
    """Mutation proving this: add a job to security.yml, or drop one from `needs`."""
    doc = SCHEDULED[name]
    reporters = {k: j for k, j in doc["jobs"].items() if j.get("uses") == REPORTER}
    assert len(reporters) == 1, f"{name} has no failure reporter"
    (key, rep), = reporters.items()
    work = {k: j for k, j in doc["jobs"].items() if k != key}

    assert set(rep["needs"]) == set(work)
    assert rep["with"] == {"title": "${{ matrix.title }}", "result": "${{ matrix.result }}"}
    assert rep["strategy"]["fail-fast"] is False
    assert rep["strategy"]["matrix"]["include"] == [
        {"title": f"Scheduled job did not succeed: {doc['name']} / {j['name']}",
         "result": "${{ needs.%s.result }}" % k} for k, j in work.items()]


@pytest.mark.parametrize("name", SCHEDULED)
def test_the_reporter_runs_when_red_and_only_for_main(name):
    doc = SCHEDULED[name]
    rep = next(j for j in doc["jobs"].values() if j.get("uses") == REPORTER)
    assert rep["if"] == ("always() && github.ref == 'refs/heads/main' && "
                         "(github.event_name == 'schedule' || "
                         "github.event_name == 'workflow_dispatch')")
    assert rep["permissions"] == {"contents": "read", "issues": "write"}


@pytest.mark.parametrize("name", SCHEDULED)
def test_no_scheduled_job_files_issues_another_way(name):
    """Two writers would open two issues for one failure, and a second body could carry
    log text into a public issue."""
    text = (WORKFLOWS / name).read_text(encoding="utf-8")
    assert "issues.create" not in text and "gh issue" not in text
    assert SCHEDULED[name]["permissions"] == {"contents": "read"}


def test_the_reporter_checks_out_only_its_script():
    """The repository is about 3 GB; a full checkout could time the reporter out."""
    doc = yaml.safe_load((WORKFLOWS / "report-failure.yml").read_text(encoding="utf-8"))
    job = doc["jobs"]["report"]
    assert job["steps"][0]["with"]["sparse-checkout"].strip() == "scripts/report-failure.sh"
    assert job["concurrency"]["cancel-in-progress"] is False

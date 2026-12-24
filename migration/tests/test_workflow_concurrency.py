"""Deploys have their own queue; CI runs do not share it (CON-PROC-017).

Until 2026-12-24 every run of hugo.yml sat in one "pages" group with
cancel-in-progress false. GitHub keeps only the newest PENDING run in a group,
so a pull-request run could drop a waiting deploy; two runs were dropped with
0 jobs (50135423140, 50137416486).
"""
import yaml

from conftest import REPO_ROOT

WF = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / "hugo.yml").read_text(encoding="utf-8"))


def _wf(name):
    return yaml.safe_load((REPO_ROOT / ".github" / "workflows" / name).read_text(encoding="utf-8"))


def test_runs_queue_per_pr_and_otherwise_alone():
    """A shared group keeps only its newest pending run. Outside a PR, a run
    shares a group with nothing (run_id), so a push, a schedule or a manual
    baseline capture is never displaced; superseded PR runs are cancelled."""
    for name in ("hugo.yml", "security.yml"):
        c = _wf(name)["concurrency"]
        assert "pages" not in c["group"], f"{name}: CI runs in the pages queue"
        assert "pull_request.number" in c["group"] and "github.run_id" in c["group"], f"{name}: {c['group']}"
        assert "pull_request" in str(c["cancel-in-progress"]), f"{name}: superseded PR runs should cancel"


def test_the_deploy_job_alone_holds_the_pages_queue_and_is_never_cancelled():
    deploy = WF["jobs"]["deploy"]["concurrency"]
    assert deploy["group"] == "pages" and deploy["cancel-in-progress"] is False
    others = [j for j, spec in WF["jobs"].items() if j != "deploy" and "pages" in str(spec.get("concurrency", ""))]
    assert not others, f"jobs other than deploy in the pages queue: {others}"

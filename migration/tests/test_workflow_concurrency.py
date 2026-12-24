"""Deploys have their own queue; CI runs do not share it (CON-PROC-017).

Until 2026-12-24 every run of hugo.yml sat in one "pages" group with
cancel-in-progress false. GitHub keeps only the newest PENDING run in a group,
so a pull-request run could drop a waiting deploy; two runs were dropped with
0 jobs (50135423140, 50137416486).
"""
import yaml

from conftest import REPO_ROOT

WF = yaml.safe_load((REPO_ROOT / ".github" / "workflows" / "hugo.yml").read_text(encoding="utf-8"))


def test_ci_runs_queue_per_branch_and_never_in_the_pages_group():
    group = WF["concurrency"]["group"]
    assert "pages" not in group and ("github.ref" in group or "pull_request.number" in group), group
    assert "pull_request" in str(WF["concurrency"]["cancel-in-progress"]), "superseded PR runs should cancel"


def test_the_deploy_job_alone_holds_the_pages_queue_and_is_never_cancelled():
    deploy = WF["jobs"]["deploy"]["concurrency"]
    assert deploy["group"] == "pages" and deploy["cancel-in-progress"] is False
    others = [j for j, spec in WF["jobs"].items() if j != "deploy" and "pages" in str(spec.get("concurrency", ""))]
    assert not others, f"jobs other than deploy in the pages queue: {others}"

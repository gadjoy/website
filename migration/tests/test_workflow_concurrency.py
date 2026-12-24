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


def test_runs_queue_per_pr_and_never_in_the_pages_group():
    """PR runs queue per PR and cancel when superseded; no CI run sits in the
    pages queue, where it could displace a pending deploy."""
    for name in ("hugo.yml", "security.yml"):
        c = _wf(name)["concurrency"]
        assert "pages" not in c["group"], f"{name}: CI runs in the pages queue"
        assert "pull_request.number" in c["group"], f"{name}: {c['group']}"
        assert "pull_request" in str(c["cancel-in-progress"]), f"{name}: superseded PR runs should cancel"


def test_pushes_to_main_deploy_in_order_and_manual_runs_stand_alone():
    """From review of #59: a group per run let two pushes deploy out of order.
    Pushes share one serial queue keyed on the ref; manual runs get their own."""
    wf = _wf("hugo.yml")
    g = wf["concurrency"]["group"]
    # Every run that can deploy (anything on main that is not a PR, per the
    # build and deploy guards) must share the serial main queue.
    assert "github.ref == 'refs/heads/main' && github.ref" in g, g
    for job in ("build", "deploy"):
        assert "github.ref == 'refs/heads/main'" in wf["jobs"][job]["if"], f"{job} deploys from outside main"
    assert "github.run_id" in g, g


def test_the_deploy_job_alone_holds_the_pages_queue_and_is_never_cancelled():
    deploy = WF["jobs"]["deploy"]["concurrency"]
    assert deploy["group"] == "pages" and deploy["cancel-in-progress"] is False
    others = [j for j, spec in WF["jobs"].items() if j != "deploy" and "pages" in str(spec.get("concurrency", ""))]
    assert not others, f"jobs other than deploy in the pages queue: {others}"

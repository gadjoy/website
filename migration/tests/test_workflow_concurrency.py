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


def test_deploying_runs_queue_serially_and_chores_stand_alone():
    """From reviews of #59. Every run that can deploy shares one serial queue on
    main, so deploys land in commit order. A baseline capture or reviews fetch
    never deploys, and stands alone so a push cannot displace it."""
    wf = _wf("hugo.yml")
    g = wf["concurrency"]["group"]
    assert "github.ref == 'refs/heads/main' && github.ref" in g, g
    chore = "(inputs.capture_baselines || inputs.fetch_reviews) && format('manual-{0}', github.run_id)"
    assert chore in g and g.index(chore) < g.index("github.ref == 'refs/heads/main'"), g
    assert g.rstrip().endswith("|| github.run_id }}"), f"no per-run fallback for other runs: {g}"
    # Both jobs carry the guard themselves (CON-PROC-006), so deploy does not
    # depend on being skipped because build was.
    for job in ("build", "deploy"):
        guard = wf["jobs"][job]["if"]
        for clause in ("github.ref == 'refs/heads/main'", "!inputs.capture_baselines", "!inputs.fetch_reviews"):
            assert clause in guard, f"{job} guard lacks {clause}: {guard}"


def test_the_deploy_job_alone_holds_the_pages_queue_and_is_never_cancelled():
    deploy = WF["jobs"]["deploy"]["concurrency"]
    assert deploy["group"] == "pages" and deploy["cancel-in-progress"] is False
    others = [j for j, spec in WF["jobs"].items() if j != "deploy" and "pages" in str(spec.get("concurrency", ""))]
    assert not others, f"jobs other than deploy in the pages queue: {others}"

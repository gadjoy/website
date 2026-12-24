"""Every exempted dependency advisory has a reason, a review-by date, and a guard.

The nightly dependency audit went red on 2026-12-22 on a Pillow advisory with no
fixed release, and stayed red three nights with no alert. An exemption is the
honest answer only while its reason holds, so the reason is tested here rather
than trusted (CON-SEC-003: a build-tree advisory is never waved away as 'not
shipped' alone).
"""
import datetime
import re

from conftest import REPO_ROOT

EXEMPTIONS = REPO_ROOT / "security" / "advisory-exemptions.txt"
LINE = re.compile(r"^(?P<id>(?:CVE|GHSA|PYSEC)-[\w-]+) (?P<date>\d{4}-\d{2}-\d{2}) (?P<reason>\S.{10,})$")


def _entries():
    out = []
    for raw in EXEMPTIONS.read_text(encoding="utf-8").splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        m = LINE.match(raw.strip())
        assert m, f"malformed exemption line: {raw!r}"
        out.append(m.groupdict())
    return out


def test_every_exemption_has_a_reason_and_a_real_date():
    for e in _entries():
        datetime.date.fromisoformat(e["date"])
        assert len(e["reason"]) >= 20, f"{e['id']}: give a reason a reader can check"


def test_no_exemption_runs_longer_than_ninety_days_from_today():
    """A review date far in the future is a permanent waiver in disguise."""
    horizon = datetime.date.today() + datetime.timedelta(days=90)
    for e in _entries():
        assert datetime.date.fromisoformat(e["date"]) <= horizon, f"{e['id']}: review-by date too far out"


def test_no_project_code_uses_pillow_imagemath():
    """The reason CVE-2026-137940 is exempt. If this fails, remove the exemption."""
    offenders = []
    for path in list(REPO_ROOT.glob("tools/**/*.py")) + list(REPO_ROOT.glob("migration/**/*.py")) \
            + list(REPO_ROOT.glob("e2e/**/*.py")) + list(REPO_ROOT.glob("scripts/**/*.py")):
        if ".venv" in path.parts or path.name == "test_advisory_exemptions.py":
            continue
        if re.search(r"\bImageMath\b", path.read_text(encoding="utf-8", errors="ignore")):
            offenders.append(str(path.relative_to(REPO_ROOT)))
    assert not offenders, f"ImageMath is used, so CVE-2026-137940 is reachable: {offenders}"

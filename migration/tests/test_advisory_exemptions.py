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


def _imagemath_is_unused():
    """CVE-2026-137940 is reachable only through Pillow's ImageMath."""
    offenders = []
    for path in REPO_ROOT.rglob("*.py"):
        rel = path.relative_to(REPO_ROOT)
        if rel.parts[0] in {".venv", ".venv-e2e", "themes", "node_modules"} or ".venv" in rel.parts \
                or rel.parts[:2] == (".claude", "worktrees") or path.name == "test_advisory_exemptions.py":
            continue
        if re.search(r"\bImageMath\b", path.read_text(encoding="utf-8", errors="ignore")):
            offenders.append(str(rel))
    assert not offenders, f"ImageMath is used, so CVE-2026-137940 is reachable: {offenders}"


# Every exemption names the check that keeps its reason true. Adding a line to
# security/advisory-exemptions.txt without adding its guard here fails below.
GUARDS = {"CVE-2026-137940": _imagemath_is_unused}


def test_every_exemption_has_a_guard():
    ids = {e["id"] for e in _entries()}
    assert ids == set(GUARDS), f"exemptions without a guard: {sorted(ids - set(GUARDS))}; stale guards: {sorted(set(GUARDS) - ids)}"


def test_every_exemption_reason_still_holds():
    for e in _entries():
        GUARDS[e["id"]]()

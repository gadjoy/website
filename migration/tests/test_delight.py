"""Delight that never costs a fact (spec 021, foundations).

These read the BUILT pages, because the question is what a customer is sent.
The browser half (does the button open, does a press move) is in
e2e/test_delight.py.
"""
import json
import re

from bs4 import BeautifulSoup

from conftest import REPO_ROOT

REVIEWS = REPO_ROOT / "data" / "reviews.json"
POST = "2021/12/17/redmi-4-dead-condition/index.html"


def _soup(built_site, rel):
    return BeautifulSoup((built_site / rel).read_text(encoding="utf-8"), "html.parser")


def _norm(s):
    return re.sub(r"\s+", " ", s).strip()


def _archived_texts():
    data = json.loads(REVIEWS.read_text(encoding="utf-8"))
    return [r for r in data["reviews"] if r.get("text")]


def test_homepage_review_cards_carry_the_whole_review(built_site):
    """SC-001 / FR-001. A customer's praise was cut at 240 characters with an
    ellipsis and no way to read the rest on the page."""
    cards = _soup(built_site, "index.html").select(".gadjoy-review .g-text")
    assert cards, "no review cards on the homepage — the selector matches nothing"
    archived = {_norm(r["text"]) for r in _archived_texts()}
    for card in cards:
        text = _norm(card.get_text())
        assert text in archived, f"review card text is not an archived review whole: {text[:80]!r}…"


def test_review_stars_are_out_of_five(built_site):
    """SC-003 / FR-003. A one-star review drawn as one lone star reads as a
    rendering fault, not as a rating."""
    stars = _soup(built_site, "index.html").select(".gadjoy-review .g-stars")
    assert stars, "no star rows on the homepage"
    by_order = _archived_texts()
    for row, review in zip(stars, by_order):
        glyphs = row.get_text().count("★")
        assert glyphs == 5, f"{glyphs} star glyphs for a {review['rating']}-star review; expected 5"
        dim = row.select(".g-dim")
        assert len(_norm("".join(d.get_text() for d in dim))) == 5 - review["rating"], (
            f"a {review['rating']}-star review should dim {5 - review['rating']} stars")
        assert row.get("aria-label") == f"{review['rating']} out of 5", (
            f"star row needs aria-label '{review['rating']} out of 5', got {row.get('aria-label')!r}")
        # A label on a plain div is not read: ARIA does not name generic
        # elements, so a reader heard five stars whatever the rating.
        assert row.get("role") == "img", "the star row needs role=img for its label to be read"


def _categories_widget(built_site):
    soup = _soup(built_site, POST)
    heading = [h for h in soup.select(".sidebar-menu .panel-title") if "ategor" in h.get_text()]
    assert heading, "no categories widget on the post page"
    return heading[0].find_parent(class_="sidebar-menu")


def test_categories_widget_is_a_disclosure(built_site):
    """SC-004 / FR-004. A real heading over the full list, which is what a
    reader without scripts gets; the inline script after it turns the heading
    into a button and folds the list on a phone (e2e/test_delight.py). The
    count in the heading is exact and equals the links listed."""
    widget = _categories_widget(built_site)
    assert widget.find("details") is None, "a <summary> hides the heading from heading navigation"
    h3 = widget.select_one("h3.gj-cats-title")
    assert h3 is not None, "the categories heading is not an <h3 class=gj-cats-title>"
    count = re.fullmatch(r"\((\d+)\)", _norm(h3.select_one(".gj-cats-n").get_text()))
    assert count, f"heading count is not '(n)': {h3.get_text()!r}"
    links = widget.select(".gj-cats-list li a")
    assert int(count.group(1)) == len(links), f"heading says {count.group(1)}, list has {len(links)}"
    script = widget.find("script")
    assert script is not None and "aria-expanded" in script.get_text(), "no fold script after the list"


def test_categories_widget_lists_every_term(built_site):
    """SC-005 / FR-005. Folding must not filter or merge: the taxonomy as
    stored, including the duplicate-looking names WordPress kept separate."""
    widget = _categories_widget(built_site)
    terms = sorted(p.name for p in (REPO_ROOT / "content" / "categories").iterdir()
                   if p.is_dir()) if (REPO_ROOT / "content" / "categories").is_dir() else None
    links = widget.select("li a")
    assert len(links) >= 20, f"only {len(links)} category links — the list was filtered"
    hrefs = [a["href"] for a in links]
    assert len(hrefs) == len(set(hrefs)), "a category is listed twice"
    if terms:
        listed = {h.rstrip("/").rsplit("/", 1)[-1] for h in hrefs}
        assert set(terms) <= listed, f"categories missing from the widget: {sorted(set(terms) - listed)}"


# Rule D-5: delight pays its weight. Ceilings measured on 2026-12-17 with B1 in
# place (custom.css 33,357 B; before-after.js 3,895 B; homepage inline script
# 6,087 B) plus about 8% headroom. Raising one is a decision written in the PR
# that does it, not a number nudged until the build is green.
WEIGHT_CEILINGS = {
    "static/css/custom.css": 36_000,
    # Raised from 5,000 on 2026-12-17 (5,572 B): review of #58 added touch
    # handling that tells a scroll from a drag, a focus class, and the sweep's
    # cancel. Recorded here and on the PR, not nudged.
    "static/js/before-after.js": 6_000,
}
INLINE_SCRIPT_CEILING = 8_000


def test_delight_pays_its_weight(built_site):
    """FR-012 / SC-012."""
    for rel, ceiling in WEIGHT_CEILINGS.items():
        size = (REPO_ROOT / rel).stat().st_size
        assert size <= ceiling, f"{rel} is {size:,} bytes, over its {ceiling:,} ceiling"
    for page in ("index.html", "2024/03/26/realme-9-pro-5g-display-combo/index.html", "contact/index.html"):
        html = (built_site / page).read_text(encoding="utf-8")
        inline = sum(len(s) for s in re.findall(r"<script>(.*?)</script>", html, re.S))
        assert inline <= INLINE_SCRIPT_CEILING, f"{page}: {inline:,} bytes of inline script, over {INLINE_SCRIPT_CEILING:,}"


def test_the_slider_script_loads_only_where_there_is_a_pair(built_site):
    """FR-012: the other pages pay nothing for B1."""
    assert "before-after.js" not in (built_site / "index.html").read_text(encoding="utf-8")
    assert "before-after.js" in (built_site / "2024/03/26/realme-9-pro-5g-display-combo/index.html").read_text(encoding="utf-8")

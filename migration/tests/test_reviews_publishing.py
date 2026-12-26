"""Reviews reach the page as the owner decided, and the structured data agrees.

Spec 015, FR-002..FR-005. FR-003 changed on 2026-12-26 by the owner's decision:
the site quotes only 4- and 5-star reviews, labelled as a selection, with the
true average and total and a link to every review on Google. Google's API gives
the site 5 of 549 reviews; two were 1-star from one customer about one job, so
"publish all five" made half the homepage quotes negative against a 4.7 average.

These build the site with a FIXTURE archive rather than the committed one, so
they assert behaviour (a 1-star review is not quoted; the label states the true
figures; the JSON-LD matches the page) instead of today's numbers, which change
whenever the shop earns another review.
"""
import html as html_lib
import json
import os
import re
import subprocess

import pytest
import yaml

from conftest import REPO_ROOT

FIXTURE = {
    "rating": 4.7,
    "user_ratings_total": 549,
    "reviews_retrieved": 4,
    "retrieval_limit": "Places caps at 5; the rest need the Business Profile API.",
    "reviews_url": "https://maps.google.com/x",
    "reviews": [
        {"time": 300, "rating": 5, "text": "Fixed my dead Redmi in a day.",
         "author_name": "Asha", "relative_time_description": "a week ago"},
        {"time": 200, "rating": 1, "text": "Took three days longer than quoted.",
         "author_name": "Ravi", "relative_time_description": "a month ago"},
        {"time": 100, "rating": 4, "text": "Fair price, honest diagnosis.",
         "author_name": "Meera", "relative_time_description": "two months ago"},
        # Google allows a star rating with no words. It is still a review and
        # belongs in the archive page; it is not a quote.
        {"time": 50, "rating": 5, "text": "",
         "author_name": "Kiran", "relative_time_description": "three months ago"},
    ],
}


def _build_with(archive, tmp_path_factory):
    """Build the real site with `archive` swapped in for data/reviews.json."""
    data = REPO_ROOT / "data" / "reviews.json"
    backup = data.read_text(encoding="utf-8") if data.is_file() else None
    data.parent.mkdir(parents=True, exist_ok=True)
    data.write_text(json.dumps(archive), encoding="utf-8")

    out = tmp_path_factory.mktemp("reviewsite")
    try:
        env = {k: v for k, v in os.environ.items() if k != "GOOGLE_PLACES_API_KEY"}
        proc = subprocess.run(
            ["hugo", "--minify", "--destination", str(out), "--logLevel", "warn"],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=900, env=env)
        assert proc.returncode == 0, proc.stderr[-1500:]
        return out
    finally:
        if backup is not None:
            data.write_text(backup, encoding="utf-8")
        else:
            data.unlink()


@pytest.fixture(scope="module")
def site_with_reviews(tmp_path_factory):
    return _build_with(FIXTURE, tmp_path_factory)


@pytest.fixture(scope="module")
def site_with_no_quotable_review(tmp_path_factory):
    """Every review is under 4 stars, so neither page has anything to quote."""
    archive = dict(FIXTURE, reviews=[r for r in FIXTURE["reviews"] if r["rating"] < 4])
    return _build_with(archive, tmp_path_factory)


@pytest.fixture(scope="module")
def site_with_only_a_wordless_five(tmp_path_factory):
    """The only 4-star-plus review has no words: nothing for the carousel to quote,
    but /testimonials/ still lists it."""
    archive = dict(FIXTURE, reviews=[r for r in FIXTURE["reviews"] if r["rating"] < 4 or not r["text"]])
    return _build_with(archive, tmp_path_factory)


@pytest.fixture(scope="module")
def site_without_figures(tmp_path_factory):
    """Reviews but no average or total (a partial fetch): no claim can be labelled."""
    archive = {k: v for k, v in FIXTURE.items() if k not in ("rating", "user_ratings_total")}
    return _build_with(archive, tmp_path_factory)


def _all_reviews_link():
    cfg = yaml.safe_load((REPO_ROOT / "hugo.yaml").read_text(encoding="utf-8"))
    return (cfg.get("params") or {}).get("googleReviewsUrl") or FIXTURE["reviews_url"]


def _read(site, rel):
    return (site / rel).read_text(encoding="utf-8", errors="ignore")


def _ld(html):
    m = re.search(r"<script type=[\"']?application/ld\+json[\"']?>(.*?)</script>", html, re.S)
    assert m, "no JSON-LD on the page"
    return json.loads(m.group(1))


def test_the_build_makes_no_places_api_call():
    """FR-002. A site build must not depend on a third party being up — and CI
    has no key, which is how a hard-coded five-star fallback got there."""
    tmpl = (REPO_ROOT / "layouts" / "partials" / "testimonials.html").read_text()
    assert "resources.GetRemote" not in tmpl
    assert "maps.googleapis.com" not in tmpl


QUOTED = [r for r in FIXTURE["reviews"] if r["rating"] >= 4]


def test_reviews_below_four_stars_are_not_quoted(site_with_reviews):
    """SC-003 (owner decision 2026-12-26). Neither page quotes a 1-3 star review."""
    for page in ("index.html", "testimonials/index.html"):
        html = _read(site_with_reviews, page)
        assert "Took three days longer than quoted." not in html, f"{page} quotes a 1-star review"
        assert "Ravi" not in html, f"{page} names the 1-star reviewer"


def test_every_four_and_five_star_review_appears(site_with_reviews):
    """SC-004. The selection drops by rating only; nothing else goes missing."""
    html = _read(site_with_reviews, "testimonials/index.html")
    for r in QUOTED:
        assert r["author_name"] in html, f"missing from /testimonials/: {r['author_name']!r}"
        assert r["text"] in html, f"missing from /testimonials/: {r['text']!r}"


@pytest.mark.parametrize("page", ["index.html", "testimonials/index.html"])
def test_the_selection_is_labelled_with_the_true_figures(site_with_reviews, page):
    """Selecting is honest only while it says so: the label names the true total
    and average and links to every review on Google."""
    html = re.sub(r"\s+", " ", _read(site_with_reviews, page))
    # The average and the rule must be IN the label: the badge also prints 4.7.
    assert re.search(r"A few of our 549 Google reviews, rated 4 or 5 stars · 4\.7 average", html), \
        f"{page}: the label does not state the rule, total and average"
    # The shop's own reviews link from hugo.yaml wins over the archive's, as in
    # the templates (`default archive.reviews_url site.googleReviewsUrl`).
    cfg = yaml.safe_load((REPO_ROOT / "hugo.yaml").read_text(encoding="utf-8"))
    link = (cfg.get("params") or {}).get("googleReviewsUrl") or FIXTURE["reviews_url"]
    assert re.search(r"A few of our 549 Google reviews.{0,200}" + re.escape(link.replace("&", "&amp;")) + "|"
                     + r"A few of our 549 Google reviews.{0,200}" + re.escape(link), html), \
        f"{page}: the label does not link to every review on Google ({link})"


def test_the_homepage_carousel_quotes_only_reviews_with_words(site_with_reviews):
    """A text-less review rendered on the homepage as an empty quote card —
    stars, a name, and a blank where the testimonial should be. The carousel
    is quotes; the rating total already counts every review, and /testimonials/
    still lists the text-less one. With the 4-star rule (FR-003 as of
    2026-12-26): the 5- and 4-star quotes with words, nothing else."""
    html = _read(site_with_reviews, "index.html")
    cards = re.findall(r"gadjoy-scroll-item review", html)
    assert len(cards) == 2, f"{len(cards)} carousel cards; want the 2 rated 4+ with text"
    assert not re.search(r"<p class=[\"']?g-text[\"']?>\s*</p>", html), "an empty quote card is on the homepage"
    assert "Kiran" not in html


def test_a_four_star_quote_is_drawn_out_of_five(site_with_reviews):
    """Spec 021 FR-003: the real archive's quotes are all 5-star, so the fixture's
    4-star review is the one place partial stars are drawn."""
    html = _read(site_with_reviews, "index.html")
    # Meera's card in the carousel, not any '4 out of 5' anywhere on the page.
    card = re.search(r'gadjoy-scroll-item review(?:(?!gadjoy-scroll-item).)*?aria-label="?4 out of 5"?>(.*?)</div>'
                     r'(?:(?!gadjoy-scroll-item).)*?Fair price, honest diagnosis', html, re.S)
    assert card, "Meera's 4-star card has no '4 out of 5' label"
    stars = html_lib.unescape(card.group(1))   # the template writes &#9733;
    assert stars.count("\u2605") == 5 and stars.count("g-dim") == 1, stars[:200]


def test_with_nothing_to_quote_the_homepage_falls_back(site_with_no_quotable_review):
    """No empty carousel under a 'few of our reviews' label."""
    home = re.sub(r"\s+", " ", _read(site_with_no_quotable_review, "index.html"))
    assert "gadjoy-scroll-item review" not in home
    assert "A few of our" not in home
    assert "gadjoy-proof" in home, "the fallback proof block did not render"
    page = re.sub(r"\s+", " ", _read(site_with_no_quotable_review, "testimonials/index.html"))
    assert "Took three days longer than quoted." not in page
    assert "A few of our" not in page, "/testimonials/ labels a selection that is empty"
    assert re.search(r'href="?' + re.escape(_all_reviews_link()) + r'"?[^>]*>Read our reviews on Google', page), \
        "the empty page does not link to every review on Google"


def test_a_wordless_five_star_is_listed_but_never_quoted(site_with_only_a_wordless_five):
    home = _read(site_with_only_a_wordless_five, "index.html")
    assert "gadjoy-scroll-item review" not in home and "A few of our" not in home
    assert "gadjoy-proof" in home
    page = re.sub(r"\s+", " ", _read(site_with_only_a_wordless_five, "testimonials/index.html"))
    assert "Kiran" in page and "A few of our 549 Google reviews" in page


def test_without_figures_no_review_is_shown_unlabelled(site_without_figures):
    """FR-003: a selection always says it is one. With no average or total to
    state, neither page quotes, and the trust line drops its figures."""
    home = re.sub(r"\s+", " ", _read(site_without_figures, "index.html"))
    assert "gadjoy-scroll-item review" not in home and "gadjoy-proof" in home
    assert "Google reviews</a>" not in home, "the trust line prints figures it does not have"
    page = re.sub(r"\s+", " ", _read(site_without_figures, "testimonials/index.html"))
    assert "Fixed my dead Redmi in a day." not in page, "/testimonials/ quotes without a label"
    assert "Read our reviews on Google" in page


def test_the_structured_data_parses_as_an_object(site_with_reviews):
    """It shipped once as an escaped STRING — valid JSON, useless structured
    data. `safeJS` is what stops Hugo escaping it."""
    ld = _ld(_read(site_with_reviews, "index.html"))
    assert isinstance(ld, dict)
    assert ld["@type"] == "LocalBusiness"


def test_the_aggregate_rating_matches_the_archive(site_with_reviews):
    """SC-005. Structured data that disagrees with the visible page is the
    machine-readable version of lying, and Google treats it as that."""
    agg = _ld(_read(site_with_reviews, "index.html")).get("aggregateRating")
    assert agg, "no AggregateRating — 549 reviews still produce no stars in search"
    assert float(agg["ratingValue"]) == FIXTURE["rating"]
    assert int(agg["reviewCount"]) == FIXTURE["user_ratings_total"]

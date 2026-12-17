"""Before and after, read from the WordPress source (spec 021, B1).

The fixtures under fixtures/wp_rows/ are rows of the posts table copied
verbatim from database.sql inside
wordpress/backup/gadjoy-in-20250425-135425-gka3pd5debht.wpress, captured
2026-12-05. They are the real format, not a belief about it (CON-COV-003).
"""
import json
import re

import pytest

import before_after as ba
from conftest import FIXTURES_DIR, REPO_ROOT, iter_generated_posts, media_ref_resolves

ROWS = FIXTURES_DIR / "wp_rows"
MD = FIXTURES_DIR / "before_after_md"
SHORTCODE = re.compile(r'\{\{< before-after before="([^"]+)" after="([^"]+)"')
ANY_USE = re.compile(r"\{\{[<%]\s*before-after\b")


def _pairs(name):
    return ba.pairs_from_dump((ROWS / f"{name}.sql").read_text(encoding="utf-8"))


# ------------------------------------------------------------ reading the dump

def test_reads_the_column_pair_as_recorded():
    pairs = _pairs("column-pair")
    p = pairs["realme-9-pro-5g-display-combo"]
    assert p["before"]["stem"] == "2024/03/image-52"
    assert p["after"]["stem"] == "2024/03/image-53"
    assert p["before"]["caption"] == "The device was received in display broken condition"
    assert p["date"] == "2024-03-26"


@pytest.mark.parametrize("name", ["old-layout", "two-columns-one-image"])
def test_reads_nothing_where_the_source_records_no_column_pair(name):
    """The 2021 layout (image, then a 'Before' paragraph) and a pair of columns
    holding one image are NOT pairs. Guessing them would be D-1's violation."""
    assert _pairs(name) == {}


def test_stem_keeps_the_month_and_drops_the_size_suffix():
    assert ba.stem("https://gadjoy.in/wp-content/uploads/2024/03/image-52-1024x563.png") == "2024/03/image-52"
    assert ba.stem("/img/uploads/2024/03/image-52.webp") == "2024/03/image-52"
    assert ba.stem("/img/uploads/2024/04/image-52.webp") != ba.stem("/img/uploads/2024/03/image-52.webp")


# ---------------------------------------------------------- rewriting Markdown

def _body(name):
    return (MD / f"{name}.md").read_text(encoding="utf-8").split("---", 2)[2]


def test_rewrites_the_flattened_headings_into_one_pair():
    pair = _pairs("column-pair")["realme-9-pro-5g-display-combo"]
    new, why = ba.rewrite_body(_body("column-pair"), pair)
    assert why is None
    assert "## Before" not in new and "## After" not in new
    m = SHORTCODE.search(new)
    assert m and m.groups() == ("/img/uploads/2024/03/image-52.webp", "/img/uploads/2024/03/image-53.webp")
    assert 'before_caption="The device was received in display broken condition"' in new


def test_texturized_caption_is_the_same_text():
    """WordPress renders '-' as an en dash; the Markdown came from the render."""
    pair = _pairs("texturized-caption")["asus-zen-5x-dead-condition"]
    new, why = ba.rewrite_body(_body("texturized-caption"), pair)
    assert why is None, why
    assert "–" in new.split(">}}")[0], "the caption keeps the published punctuation"


def test_a_caption_that_differs_is_left_alone_and_reported():
    pair = _pairs("caption-differs")["dell-p75f905-software-service"]
    new, why = ba.rewrite_body(_body("caption-differs"), pair)
    assert new is None and "caption differs" in why


def test_a_different_photo_is_left_alone_and_reported():
    pair = _pairs("column-pair")["realme-9-pro-5g-display-combo"]
    swapped = {"before": pair["after"], "after": pair["before"]}
    new, why = ba.rewrite_body(_body("column-pair"), swapped)
    assert new is None and "is not WordPress's" in why


def test_quotes_in_a_caption_are_escaped():
    pair = {"before": {"stem": "2024/03/image-52", "caption": 'He said "dead"'},
            "after": {"stem": "2024/03/image-53", "caption": ""}}
    body = '\n## Before\n\n## After\n\n![](/img/uploads/2024/03/image-52.webp)\n\nHe said "dead"\n\n![](/img/uploads/2024/03/image-53.webp)\n'
    new, why = ba.rewrite_body(body, pair)
    assert why is None and 'before_caption="He said \\"dead\\""' in new


# ------------------------------------------------------- the content as shipped

MANIFEST_PATH = REPO_ROOT / "migration" / "tests" / "data" / "before_after_pairs.json"


def test_every_pair_on_the_site_is_one_wordpress_recorded():
    """No invented pairs (rule D-1): each shortcode in content/ is in the
    manifest the tool wrote from the dump, with the same two photos, in the
    same order."""
    assert MANIFEST_PATH.is_file(), "no manifest: run migration/scripts/before_after.py --write"
    MANIFEST = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    seen = any_use = 0
    for path, _fm, body in iter_generated_posts():
        any_use += len(ANY_USE.findall(body))
        for b, a in SHORTCODE.findall(body):
            seen += 1
            rel = str(path.relative_to(REPO_ROOT))
            assert rel in MANIFEST["pairs"], f"{rel} carries a before/after pair WordPress did not record"
            want = MANIFEST["pairs"][rel]
            assert (ba.stem(b), ba.stem(a)) == (want["before"]["stem"], want["after"]["stem"]), (
                f"{rel}: pair is not the one recorded ({b}, {a})")
    assert seen == len(MANIFEST["pairs"]), f"{seen} pairs in content, {len(MANIFEST['pairs'])} in the manifest"
    # Any other spelling of the shortcode (parameters swapped, {{% %}}, extra
    # spaces) would slip past the pattern above, so every use is counted too.
    assert any_use == seen, f"{any_use} before-after shortcodes in content, but only {seen} in the checked form"
    assert seen >= 848, f"only {seen} pairs — the tool recorded 848 on 2026-12-05"


def test_both_photos_of_every_pair_exist():
    """Principle V, for references that live in a shortcode parameter."""
    for path, _fm, body in iter_generated_posts():
        for ref in (r for pair in SHORTCODE.findall(body) for r in pair):
            assert media_ref_resolves(ref), f"{path.relative_to(REPO_ROOT)}: {ref} is not on disk"


def test_no_marked_post_keeps_the_empty_headings():
    for path, _fm, body in iter_generated_posts():
        if "{{< before-after" in body:
            assert "## Before\n\n## After" not in body, f"{path.relative_to(REPO_ROOT)} kept the empty headings"


def test_built_pair_is_complete_without_scripts(built_site):
    """Rule D-3: both photos and both captions are in the HTML itself."""
    html = (built_site / "2024/03/26/realme-9-pro-5g-display-combo/index.html").read_text(encoding="utf-8")
    assert "data-ba" in html
    assert "/img/uploads/2024/03/image-52.webp" in html and "/img/uploads/2024/03/image-53.webp" in html
    assert "The device was received in display broken condition" in html
    assert "We repaired the device by replacing the broken display" in html
    assert re.search(r"<h2[^>]*>\s*Before\s*</h2>", html) is None, "the empty Before heading is still rendered"


def test_the_tool_reports_without_writing(tmp_path, capsys):
    """A dry run over real rows names what it would leave alone, and why."""
    dump = tmp_path / "database.sql"
    dump.write_text("".join((ROWS / f"{n}.sql").read_text(encoding="utf-8")
                            for n in ("column-pair", "old-layout", "caption-differs")), encoding="utf-8")
    before = {p: p.stat().st_mtime_ns for p in [MANIFEST_PATH] if p.exists()}
    assert ba.main(["--dump", str(dump)]) == 0
    out = capsys.readouterr().out
    assert "records a before/after pair in 2 published posts" in out
    assert "left alone  dell-p75f905-software-service: before caption differs" in out
    assert {p: p.stat().st_mtime_ns for p in before} == before, "a dry run wrote the manifest"


# ----------------------------------------------- the branches that say "no"
# Each variant is the captured column-pair row with one thing changed, so the
# format under test is still the real one (CON-COV-003).

def _row(name="column-pair"):
    return (ROWS / f"{name}.sql").read_text(encoding="utf-8")


def test_a_revision_row_is_not_a_post():
    row = _row().replace(",'post','',0);", ",'revision','',0);")
    assert row != _row()
    assert ba.pairs_from_dump(row) == {}


def test_headings_with_no_photo_block_after_them_are_not_a_pair():
    content = ba._unescape_sql(_row())
    cut = content.index("<!-- /wp:columns -->") + len("<!-- /wp:columns -->")
    assert ba.pair_from_content(content[:cut] + "\n\n<p>No photos.</p>") is None


def test_three_photo_columns_are_not_a_pair():
    content = ba._unescape_sql(_row())
    # The third column holds its own image, so only the column-count guard can refuse it.
    extra = ('<!-- wp:column -->\n<div class="wp-block-column"><img src="http://gadjoy.in/wp-content/uploads'
             '/2024/03/image-54.png" alt=""/></div>\n<!-- /wp:column -->')
    last = content.rindex("</div>\n<!-- /wp:columns -->")
    assert ba.pair_from_content(content[:last] + extra + content[last:]) is None


def test_a_photo_with_no_recognisable_path_is_not_a_pair():
    original = ba._unescape_sql(_row())
    content = original.replace("uploads/2024/03/image-52.png", "image-52")
    assert content != original, "the edit did not apply; the fixture changed"
    assert ba.pair_from_content(content) is None


def test_running_out_of_paragraphs_is_reported():
    """A post that stops after its first photo. Captions are emptied so that
    only the paragraph count can refuse it."""
    real = _pairs("column-pair")["realme-9-pro-5g-display-combo"]
    pair = {side: {"stem": real[side]["stem"], "caption": ""} for side in ("before", "after")}
    new, why = ba.rewrite_body("\n## Before\n\n## After\n\n![](/img/uploads/2024/03/image-52.webp)", pair)
    assert new is None and why == "ran out of paragraphs before the after image"


def test_a_post_without_the_headings_is_reported():
    pair = _pairs("column-pair")["realme-9-pro-5g-display-combo"]
    new, why = ba.rewrite_body("\nSome other post.\n", pair)
    assert new is None and "does not open" in why


def test_write_marks_a_post_once_and_records_it(tmp_path, monkeypatch, capsys):
    """--write in a scratch tree: the post is rewritten and listed, a second run
    finds it already marked, and a row with no migrated post is reported."""
    blog = tmp_path / "content" / "blog"
    post = blog / "2024" / "03" / "26" / "realme-9-pro-5g-display-combo" / "index.md"
    post.parent.mkdir(parents=True)
    post.write_text((MD / "column-pair.md").read_text(encoding="utf-8"), encoding="utf-8")
    manifest = tmp_path / "pairs.json"
    monkeypatch.setattr(ba, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(ba, "CONTENT_BLOG_DIR", blog)
    monkeypatch.setattr(ba, "MANIFEST", manifest)
    dump = tmp_path / "database.sql"
    dump.write_text(_row("column-pair") + _row("texturized-caption"), encoding="utf-8")

    assert ba.main(["--dump", str(dump), "--write"]) == 0
    out = capsys.readouterr().out
    assert "marked now: 1" in out and "no migrated post" in out
    assert "{{< before-after" in post.read_text(encoding="utf-8")
    pairs = json.loads(manifest.read_text(encoding="utf-8"))["pairs"]
    assert list(pairs) == ["content/blog/2024/03/26/realme-9-pro-5g-display-combo/index.md"]

    assert ba.main(["--dump", str(dump), "--write"]) == 0
    assert "marked now: 0; already marked: 1" in capsys.readouterr().out

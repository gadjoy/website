#!/usr/bin/env python3
"""Read which photo is "before" and which is "after" from the WordPress source,
and mark the pair in the migrated post (spec 021, B1).

The pairing is an OBSERVATION, not an inference (Principle III). In 851
published posts WordPress stored it as two consecutive Columns blocks: the
first holds a "Before" heading and an "After" heading, one per column; the
second holds one image per column. The left image sits under "Before", the
right under "After". The migration flattened both blocks, which is why 869
posts open with an empty "Before" heading directly above an empty "After".

Nothing else is read as a pair. Not the order photos appear in, not a file name
containing "before", not the older 2021 layout of an image followed by a
"Before" paragraph (318 posts; see spec 021 for why those wait). A post whose
Markdown does not show exactly the two images and captions WordPress recorded
is left alone and reported, never reconciled (CON-DATA-003).

Usage:
    python migration/scripts/before_after.py --dump <database.sql> [--write]

`--dump` is the database.sql inside the .wpress backup. Without `--write` it
reports what it would change.
"""
import argparse
import html
import json
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
CONTENT_BLOG_DIR = REPO_ROOT / "content" / "blog"
MANIFEST = REPO_ROOT / "migration" / "tests" / "data" / "before_after_pairs.json"

# One row of the ServMask dump's posts table. Only the columns used are named.
_ROW = re.compile(
    r"INSERT INTO `SERVMASK_PREFIX_posts` VALUES \((\d+),\d+,'([^']*)','[^']*',"
    r"'((?:[^'\\]|\\.)*)','((?:[^'\\]|\\.)*)','(?:[^'\\]|\\.)*','(\w+)','\w*','\w*',"
    r"'(?:[^'\\]|\\.)*','((?:[^'\\]|\\.)*)',.*?,'(\w+)','[^']*',\d+\);")

_COL = r"<!-- wp:column[^>]*-->\s*<div class=\"wp-block-column[^\"]*\">\s*"
_END_COL = r"\s*</div>\s*<!-- /wp:column -->\s*"
_HEADINGS = re.compile(
    r"<!-- wp:columns[^>]*-->\s*<div class=\"wp-block-columns[^\"]*\">\s*"
    + _COL + r"<!-- wp:heading[^>]*-->\s*<h2[^>]*>\s*Before\s*</h2>\s*<!-- /wp:heading -->" + _END_COL
    + _COL + r"<!-- wp:heading[^>]*-->\s*<h2[^>]*>\s*After\s*</h2>\s*<!-- /wp:heading -->" + _END_COL
    + r"</div>\s*<!-- /wp:columns -->\s*", re.S)
_COLUMNS_BLOCK = re.compile(r"<!-- wp:columns[^>]*-->(.*?)<!-- /wp:columns -->", re.S)
_COLUMN = re.compile(r"<!-- wp:column[^>]*-->(.*?)<!-- /wp:column -->", re.S)
_IMG_SRC = re.compile(r"<img [^>]*src=\"([^\"]+)\"")
_CAPTION = re.compile(r"<figcaption[^>]*>(.*?)</figcaption>", re.S)


def _unescape_sql(s):
    return (s.replace("\\n", "\n").replace("\\r", "").replace('\\"', '"')
             .replace("\\'", "'").replace("\\\\", "\\"))


def _text(fragment):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", fragment))).strip()


def stem(url):
    """`.../2024/03/image-52-1024x563.png` -> `2024/03/image-52`. The month folder
    is kept so two months' `image-52` never match each other."""
    m = re.search(r"(\d{4}/\d{2}/[^/]+?)(?:-\d+x\d+)?\.\w+$", url)
    return m.group(1) if m else None


def pair_from_content(content):
    """The (before, after) pair WordPress recorded in one post's block markup,
    or None when the post does not record one in the column layout."""
    h = _HEADINGS.search(content)
    if not h:
        return None
    block = _COLUMNS_BLOCK.match(content, h.end())
    if not block:
        return None
    cols = _COLUMN.findall(block.group(1))
    if len(cols) != 2:
        return None
    sides = []
    for col in cols:
        imgs = _IMG_SRC.findall(col)
        if len(imgs) != 1:
            return None
        cap = _CAPTION.search(col)
        sides.append({"stem": stem(imgs[0]), "caption": _text(cap.group(1)) if cap else ""})
    if not all(s["stem"] for s in sides):
        return None
    return {"before": sides[0], "after": sides[1]}


def pairs_from_dump(sql):
    """{slug: {"id", "date", "before", "after"}} for every published post that
    records the pairing."""
    out = {}
    for m in _ROW.finditer(sql):
        pid, date, content, _title, status, slug, ptype = m.groups()
        if ptype != "post" or status != "publish":
            continue
        pair = pair_from_content(_unescape_sql(content))
        if pair:
            out[slug] = {"id": int(pid), "date": date[:10], **pair}
    return out


# --------------------------------------------------------------- Markdown side

_MD_HEAD = "## Before\n\n## After\n\n"
_MD_IMG = re.compile(r"!\[[^\]]*\]\((\S+?)\)")


# WordPress "texturizes" text when it renders it (wptexturize): a hyphen
# between spaces becomes an en dash, straight quotes become curly. The Markdown
# was converted from the RENDERED page and the dump holds the RAW text, so the
# two are compared with that one transformation undone, and nothing else.
_TEXTURIZE = str.maketrans({"\u2013": "-", "\u2014": "-", "\u2018": "'", "\u2019": "'",
                            "\u201c": '"', "\u201d": '"', "\u00a0": " ", "\u2026": "..."})


def _norm_caption(s):
    s = s.replace("**", "").replace("\\", "").translate(_TEXTURIZE)
    return re.sub(r"\s+", " ", s).strip()


def _display_caption(s):
    return re.sub(r"\s+", " ", s.replace("**", "").replace("\\", "")).strip()


def _escape_param(s):
    return s.replace("\\", "\\\\").replace('"', '\\"')


def rewrite_body(body, pair):
    """Replace the flattened headings, both images and both captions with one
    `before-after` shortcode. Returns (new_body, None) or (None, reason)."""
    lead = len(body) - len(body.lstrip("\n"))
    rest = body[lead:]
    if not rest.startswith(_MD_HEAD):
        return None, "does not open with the flattened Before/After headings"
    rest = rest[len(_MD_HEAD):]
    paras = rest.split("\n\n")
    # Expect: [img A] [caption A]? [img B] [caption B]?
    i = 0
    sides = []
    for side in ("before", "after"):
        if i >= len(paras):
            return None, f"ran out of paragraphs before the {side} image"
        img = _MD_IMG.fullmatch(paras[i].strip())
        if not img:
            return None, f"expected the {side} image, found {paras[i][:50]!r}"
        if stem(img.group(1)) != pair[side]["stem"]:
            return None, f"{side} image {img.group(1)} is not WordPress's {pair[side]['stem']}"
        i += 1
        want = pair[side]["caption"]
        if want:
            if i >= len(paras) or _norm_caption(paras[i]) != _norm_caption(want):
                got = paras[i][:60] if i < len(paras) else None
                return None, f"{side} caption differs from WordPress: {got!r} vs {want[:60]!r}"
            cap = _display_caption(paras[i])
            i += 1
        else:
            cap = ""
        sides.append((img.group(1), cap))
    (b_src, b_cap), (a_src, a_cap) = sides
    code = (f'{{{{< before-after before="{b_src}" after="{a_src}"'
            f' before_caption="{_escape_param(b_cap)}" after_caption="{_escape_param(a_cap)}" >}}}}')
    tail = "\n\n".join(paras[i:])
    return body[:lead] + code + ("\n\n" + tail if tail.strip() else "\n"), None


def _split(text):
    _, fm, body = text.split("---", 2)
    return fm, body


def find_post(slug, date):
    y, m, d = date.split("-")
    p = CONTENT_BLOG_DIR / y / m / d / slug / "index.md"
    return p if p.is_file() else None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dump", required=True, type=Path)
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args(argv)

    pairs = pairs_from_dump(args.dump.read_text(encoding="utf-8", errors="replace"))
    done, skipped, manifest = 0, [], {}
    for slug, pair in sorted(pairs.items()):
        post = find_post(slug, pair["date"])
        if post is None:
            skipped.append((slug, "no migrated post at the WordPress date and slug"))
            continue
        text = post.read_text(encoding="utf-8")
        fm, body = _split(text)
        if "{{< before-after" in body:
            manifest[str(post.relative_to(REPO_ROOT))] = pair
            continue
        new, why = rewrite_body(body, pair)
        if new is None:
            skipped.append((slug, why))
            continue
        manifest[str(post.relative_to(REPO_ROOT))] = pair
        done += 1
        if args.write:
            out = "---" + fm + "---" + new
            post.write_text(out, encoding="utf-8")
            assert post.read_text(encoding="utf-8") == out

    print(f"WordPress records a before/after pair in {len(pairs)} published posts")
    print(f"  marked now: {done}; already marked: {len(manifest) - done}; left alone: {len(skipped)}")
    for slug, why in skipped:
        print(f"  left alone  {slug}: {why}")
    if args.write:
        MANIFEST.write_text(json.dumps(
            {"source": "database.sql in wordpress/backup/gadjoy-in-20250425-135425-gka3pd5debht.wpress",
             "rule": "two consecutive Columns blocks: Before|After headings, then one image per column",
             "pairs": manifest}, indent=1, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        print(f"manifest: {MANIFEST.relative_to(REPO_ROOT)} ({len(manifest)} pairs)")
    return 0


if __name__ == "__main__":
    sys.exit(main())

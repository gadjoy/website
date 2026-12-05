"""Drag to see the repair, in a real browser (spec 021, B1)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conftest import PAGES  # noqa: E402

pytest.importorskip("playwright.sync_api", reason="playwright not installed")

REPAIR = PAGES["repair"]


def _pos(pg):
    return pg.evaluate("parseFloat(getComputedStyle(document.querySelector('.gj-ba-stage')).getPropertyValue('--pos'))")


@pytest.fixture
def still(browser):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    pg = ctx.new_page()
    try:
        yield pg
    finally:
        ctx.close()


def test_the_pair_becomes_one_frame(still, site_url):
    still.goto(site_url + REPAIR, wait_until="load")
    stage = still.locator(".gj-ba-stage")
    assert stage.count() == 1, "the before/after pair was not enhanced"
    assert _pos(still) == 50
    # Both captions are still on the page, under the frame.
    assert still.locator(".gj-ba-before figcaption").is_visible()
    assert still.locator(".gj-ba-after figcaption").is_visible()


def test_arrow_keys_move_the_handle(still, site_url):
    """Rule D-4: the frame is a standard range control."""
    still.goto(site_url + REPAIR, wait_until="load")
    still.locator(".gj-ba-range").focus()
    for _ in range(10):
        still.keyboard.press("ArrowLeft")
    assert _pos(still) == 40
    ring = still.evaluate("getComputedStyle(document.querySelector('.gj-ba-stage')).outlineStyle")
    assert ring != "none", "the focused frame shows no ring"


def test_dragging_moves_the_handle(still, site_url):
    still.goto(site_url + REPAIR, wait_until="load")
    stage = still.locator(".gj-ba-stage")
    stage.scroll_into_view_if_needed()
    box = stage.bounding_box()
    y = box["y"] + box["height"] / 2
    still.mouse.move(box["x"] + box["width"] * 0.5, y)
    still.mouse.down()
    still.mouse.move(box["x"] + box["width"] * 0.8, y, steps=5)
    still.mouse.up()
    assert 78 <= _pos(still) <= 82, f"dragging to 80% left the handle at {_pos(still)}"


def test_no_sweep_when_motion_is_reduced(still, site_url):
    """Rule D-2. The hint sweep is driven by script, which the CSS rule cannot
    stop, so this watches the handle itself."""
    still.goto(site_url + REPAIR, wait_until="load")
    still.locator(".gj-ba-stage").scroll_into_view_if_needed()
    seen = still.evaluate("""() => new Promise(done => { const s = document.querySelector('.gj-ba-stage');
        const v = new Set(); const t0 = performance.now();
        (function tick() { v.add(getComputedStyle(s).getPropertyValue('--pos').trim());
          performance.now() - t0 < 1500 ? requestAnimationFrame(tick) : done([...v]); })(); })""")
    assert seen == ["50%"], f"the handle moved by itself under reduced motion: {seen[:6]}"


def test_the_sweep_plays_once_with_motion(page, site_url):
    """The opposite case, so the reduced-motion test cannot pass merely because
    there is no sweep at all."""
    page.goto(site_url + REPAIR, wait_until="load")
    page.locator(".gj-ba-stage").scroll_into_view_if_needed()
    seen = page.evaluate("""() => new Promise(done => { const s = document.querySelector('.gj-ba-stage');
        let lo = 100; const t0 = performance.now();
        (function tick() { lo = Math.min(lo, parseFloat(getComputedStyle(s).getPropertyValue('--pos')));
          performance.now() - t0 < 1800 ? requestAnimationFrame(tick) : done(lo); })(); })""")
    assert seen < 45, f"no sweep with motion allowed (lowest position {seen})"
    assert _pos(page) == 50, "the sweep did not return to the middle"

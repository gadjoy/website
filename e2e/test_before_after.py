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


MISMATCHED = "/2024/01/14/samsung-galaxy-m30-display-glass/"   # 302x604 before, 341x605 after


def test_photos_of_different_shapes_stay_side_by_side(still, site_url):
    """FR-011, from review of #58: stacking photos whose framing differs puts
    the reveal line across mismatched scenes."""
    still.goto(site_url + MISMATCHED, wait_until="load")
    assert still.locator("[data-ba]").count() == 1
    assert still.locator(".gj-ba-stage").count() == 0, "a mismatched pair was stacked"
    assert still.locator(".gj-ba-before img").is_visible() and still.locator(".gj-ba-after img").is_visible()


def test_the_frame_is_sized_to_the_photo(still, site_url):
    """A portrait pair fills its frame instead of sitting in a narrow strip."""
    still.goto(site_url + REPAIR, wait_until="load")
    box = still.locator(".gj-ba-stage").bounding_box()
    ar = still.evaluate("+getComputedStyle(document.querySelector('.gj-ba-stage')).getPropertyValue('--ar')")
    assert abs(box["width"] / box["height"] - ar) < 0.02, f"frame {box['width']}x{box['height']} is not the photo's shape {ar}"
    assert box["height"] <= 0.78 * 900 + 1


def _touch(pg, kind, x, y):
    pg.evaluate("""([kind, x, y]) => document.querySelector('.gj-ba-stage').dispatchEvent(new PointerEvent(kind,
        {pointerId: 7, pointerType: 'touch', isPrimary: true, clientX: x, clientY: y, bubbles: true, button: 0}))""",
                [kind, x, y])


def test_a_vertical_swipe_does_not_move_the_handle(still, site_url):
    """From review of #58: a reader scrolling past with a finger on the photo
    must not move the comparison; a sideways drag must."""
    still.goto(site_url + REPAIR, wait_until="load")
    st = still.locator(".gj-ba-stage")
    st.scroll_into_view_if_needed()
    b = st.bounding_box()
    x, y = b["x"] + b["width"] * 0.2, b["y"] + b["height"] * 0.5
    _touch(still, "pointerdown", x, y)
    _touch(still, "pointermove", x + 2, y - 40)
    _touch(still, "pointercancel", x + 2, y - 40)
    assert _pos(still) == 50, f"a vertical swipe moved the handle to {_pos(still)}"
    _touch(still, "pointerdown", x, y)
    _touch(still, "pointermove", x + 30, y + 2)
    _touch(still, "pointermove", b["x"] + b["width"] * 0.7, y + 2)
    _touch(still, "pointerup", b["x"] + b["width"] * 0.7, y + 2)
    assert 68 <= _pos(still) <= 72, f"a sideways drag left the handle at {_pos(still)}"


def test_a_key_press_ends_the_hint_sweep(page, site_url):
    """From review of #58: input during the sweep must not be overwritten."""
    page.goto(site_url + REPAIR, wait_until="load")
    page.locator(".gj-ba-range").focus()
    page.locator(".gj-ba-stage").scroll_into_view_if_needed()
    page.keyboard.press("ArrowRight")
    chosen = _pos(page)   # wherever the sweep had got to, plus one
    page.evaluate("new Promise(r => setTimeout(r, 1500))")   # longer than the 1.1 s sweep
    assert _pos(page) == chosen, f"the sweep moved the handle after a key press: {chosen} -> {_pos(page)}"


def test_the_frame_shows_keyboard_focus_without_has(still, site_url):
    still.goto(site_url + REPAIR, wait_until="load")
    still.keyboard.press("Tab")
    still.locator(".gj-ba-range").focus()
    assert "is-focus" in still.locator(".gj-ba-stage").get_attribute("class")

"""Drag to see the repair, in a real browser (spec 021, B1)."""
import datetime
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


@pytest.fixture
def clocked(browser):
    """Motion allowed, and the page's clock (requestAnimationFrame, timers,
    performance.now) under the test's control, so the 1.1 s sweep is stopped
    part-way by construction rather than caught by timing (CON-VER-015)."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 900})
    pg = ctx.new_page()
    # install() alone fakes the timers but lets them run at real speed; pausing
    # stops time, so it moves only when the test calls run_for().
    t0 = datetime.datetime(2026, 1, 1, 9, 0, 0)
    pg.clock.install(time=t0)
    pg.clock.pause_at(t0 + datetime.timedelta(seconds=1))
    try:
        yield pg
    finally:
        ctx.close()


def _mid_sweep(pg):
    pg.locator(".gj-ba-stage").scroll_into_view_if_needed()
    pg.clock.run_for(400)                       # part-way through the 1,100 ms sweep
    assert _pos(pg) < 49, f"the sweep is not running part-way: {_pos(pg)}"


def test_a_key_press_ends_the_hint_sweep(clocked, site_url):
    """From review of #58: a value the reader chose mid-sweep is kept."""
    clocked.goto(site_url + REPAIR, wait_until="load")
    _mid_sweep(clocked)
    clocked.evaluate("document.querySelector('.gj-ba-range').focus({preventScroll: true})")
    clocked.keyboard.press("ArrowRight")
    chosen = _pos(clocked)
    clocked.clock.run_for(2000)
    assert _pos(clocked) == chosen, f"the sweep moved the handle after a key press: {chosen} -> {_pos(clocked)}"


def test_tab_passing_through_does_not_end_the_sweep(clocked, site_url):
    """Only a change of value is a choice; Tab moving on is not."""
    clocked.goto(site_url + REPAIR, wait_until="load")
    _mid_sweep(clocked)
    clocked.evaluate("document.querySelector('.gj-ba-range').focus({preventScroll: true})")
    clocked.keyboard.press("Tab")
    clocked.clock.run_for(2000)
    assert _pos(clocked) == 50, f"Tab stopped the sweep part-way, at {_pos(clocked)}"


def test_a_scrolling_finger_does_not_stop_the_sweep(clocked, site_url):
    """From review of #58: a finger that scrolls is not a choice; the sweep
    finishes and the handle returns to the middle."""
    clocked.goto(site_url + REPAIR, wait_until="load")
    _mid_sweep(clocked)
    b = clocked.locator(".gj-ba-stage").bounding_box()
    x, y = b["x"] + b["width"] * 0.3, b["y"] + b["height"] * 0.5
    _touch(clocked, "pointerdown", x, y)
    _touch(clocked, "pointermove", x + 1, y - 40)
    _touch(clocked, "pointercancel", x + 1, y - 40)
    clocked.clock.run_for(2000)
    assert _pos(clocked) == 50, f"a scrolling finger stopped the sweep at {_pos(clocked)}"


def test_a_long_press_is_not_a_tap(still, site_url):
    still.goto(site_url + REPAIR, wait_until="load")
    st = still.locator(".gj-ba-stage")
    st.scroll_into_view_if_needed()
    b = st.bounding_box()
    x, y = b["x"] + b["width"] * 0.8, b["y"] + b["height"] * 0.5
    _touch(still, "pointerdown", x, y)
    still.wait_for_timeout(700)                 # the input itself is a 0.7 s press
    _touch(still, "pointerup", x, y)
    assert _pos(still) == 50, f"a long press moved the handle to {_pos(still)}"


def test_tab_alone_shows_the_ring(still, site_url):
    """Keyboard focus by Tab, no key pressed on the control: the ring shows.
    Starts from the focusable element just before the slider, so the number of
    links above it does not matter."""
    still.goto(site_url + REPAIR, wait_until="load")
    still.evaluate("""() => { const all = [...document.querySelectorAll('a[href], button, input, select, textarea, [tabindex]')]
        .filter(e => e.tabIndex >= 0 && !e.disabled && e.getClientRects().length);
      const i = all.indexOf(document.querySelector('.gj-ba-range'));
      if (i < 1) throw new Error('slider not found among focusable elements (index ' + i + ')');
      all[i - 1].focus(); }""")
    still.keyboard.press("Tab")
    assert still.evaluate("document.activeElement.classList.contains('gj-ba-range')"), "Tab did not land on the slider"
    assert "is-focus" in (still.locator(".gj-ba-stage").get_attribute("class") or "")


def test_a_tap_puts_the_handle_where_the_finger_landed(still, site_url):
    still.goto(site_url + REPAIR, wait_until="load")
    st = still.locator(".gj-ba-stage")
    st.scroll_into_view_if_needed()
    b = st.bounding_box()
    x, y = b["x"] + b["width"] * 0.8, b["y"] + b["height"] * 0.5
    _touch(still, "pointerdown", x, y)
    _touch(still, "pointerup", x, y)
    assert 78 <= _pos(still) <= 82, f"a tap at 80% left the handle at {_pos(still)}"


def test_the_frame_shows_keyboard_focus_without_has(still, site_url):
    """The ring is a class the script sets, not :has(); it also appears when a
    mouse put focus there and the reader then uses the keys."""
    still.goto(site_url + REPAIR, wait_until="load")
    st = still.locator(".gj-ba-stage")
    st.scroll_into_view_if_needed()
    b = st.bounding_box()
    still.mouse.click(b["x"] + b["width"] * 0.5, b["y"] + b["height"] * 0.5)
    still.keyboard.press("ArrowLeft")
    assert "is-focus" in st.get_attribute("class"), "no ring after mouse focus then a key"
    assert st.evaluate("e => getComputedStyle(e).outlineStyle") == "solid"

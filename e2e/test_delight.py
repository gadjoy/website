"""Delight in a real browser (spec 021, foundations).

Measured from computed style and real input, not from the stylesheet: the
question is what the browser does when a thumb presses or a keyboard tabs.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conftest import PAGES  # noqa: E402

pytest.importorskip("playwright.sync_api", reason="playwright not installed")

POST = PAGES["post"]


@pytest.fixture
def phone(browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True)
    pg = ctx.new_page()
    try:
        yield pg
    finally:
        ctx.close()


@pytest.fixture
def still(browser):
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
    # Record every animation or transition that STARTS, from the first byte.
    # Asking what is running after load misses a short entrance animation that
    # has already played, which is exactly the motion a reader asked to be spared.
    ctx.add_init_script("""window.__moved = [];
        for (const t of ['animationstart', 'transitionstart'])
          document.addEventListener(t, e => window.__moved.push(t + ' ' +
            (e.animationName || e.propertyName) + ' on ' + e.target.tagName + '.' + e.target.className), true);""")
    pg = ctx.new_page()
    try:
        yield pg
    finally:
        ctx.close()


def test_long_review_opens_in_place(page, site_url):
    """SC-002 / FR-002. Clamped with script on, opened by its own button."""
    page.goto(site_url + "/", wait_until="load")
    button = page.locator(".gadjoy-review .g-more").first
    assert button.count() == 1, "no 'Read the whole review' button on a long review"
    text = button.locator("xpath=ancestor::*[contains(@class,'gadjoy-review')][1]//*[contains(@class,'g-text')]")
    clamped = text.evaluate("e => e.getBoundingClientRect().height")
    assert button.get_attribute("aria-expanded") == "false"
    button.scroll_into_view_if_needed()
    button.click()
    assert button.get_attribute("aria-expanded") == "true"
    opened = text.evaluate("e => e.getBoundingClientRect().height")
    assert opened > clamped + 20, f"the review did not open: {clamped}px -> {opened}px"


@pytest.mark.parametrize("width", [1440, 390])
def test_every_review_button_works_and_no_review_is_cut_without_one(browser, site_url, width):
    """FR-002. Measured after the web fonts arrive: a review measured in the
    fallback face could get a button that opens nothing, or be cut with none."""
    ctx = browser.new_context(viewport={"width": width, "height": 900})
    pg = ctx.new_page()
    try:
        pg.goto(site_url + "/", wait_until="load")
        # The page marks the measurement it takes once the fonts are in; wait
        # for that state, never for a timer (CON-VER-008).
        pg.wait_for_function("document.documentElement.getAttribute('data-reviews-measured') === 'fonts'")
        state = pg.evaluate("""() => [...document.querySelectorAll('.gadjoy-review .g-text')].map(p => {
            const b = p.nextElementSibling && p.nextElementSibling.classList.contains('g-more') ? p.nextElementSibling : null;
            return {cut: p.scrollHeight > p.clientHeight + 2, button: !!(b && !b.hidden)}; })""")
        assert state, "no reviews measured"
        for i, r in enumerate(state):
            assert r["cut"] == r["button"], f"review {i + 1} at {width}px: cut={r['cut']} but button={r['button']}"
    finally:
        ctx.close()


def test_categories_fold_on_a_phone(phone, page, site_url):
    """SC-004. Closed on a phone, open on a desktop, one tap opens it."""
    phone.goto(site_url + POST, wait_until="load")
    toggle = phone.locator("h3.gj-cats-title > button.gj-cats-toggle")
    assert toggle.count() == 1, "the categories heading holds no toggle button"
    assert toggle.get_attribute("aria-expanded") == "false", "categories start open on a phone"
    assert phone.locator(".gj-cats-list").is_hidden()
    # The whole heading bar is the target, not only the words (review round 2):
    # tap near its right-hand end.
    # Tapped at 60% across: well past the words, and clear of the floating
    # WhatsApp/Call buttons that sit in the right-hand column.
    heading_bar = phone.locator(".gj-cats > .panel-heading")
    heading_bar.scroll_into_view_if_needed()
    bar = heading_bar.bounding_box()
    words = phone.locator("h3.gj-cats-title").bounding_box()
    x = bar["x"] + bar["width"] * 0.6
    assert x > words["x"] + words["width"], "the tap point is on the words, not the rest of the bar"
    phone.touchscreen.tap(x, bar["y"] + bar["height"] / 2)
    assert toggle.get_attribute("aria-expanded") == "true", "tapping the heading bar did not open it"
    assert phone.locator(".gj-cats-list").is_visible()

    page.goto(site_url + POST, wait_until="load")
    assert page.locator("h3.gj-cats-title > button").get_attribute("aria-expanded") == "true", (
        "categories start closed on a desktop")
    assert page.locator(".gj-cats-list").is_visible()


def _first_button(pg, site_url):
    pg.goto(site_url + "/contact/", wait_until="load")
    btn = pg.locator("a.btn, button.btn").filter(has_text="WhatsApp").first
    btn.scroll_into_view_if_needed()
    return btn


def _ty(btn):
    return btn.evaluate("""e => { const t = getComputedStyle(e).transform;
        return t === 'none' ? 0 : new DOMMatrix(t).m42; }""")


def test_buttons_answer_a_press(page, site_url):
    """SC-006 / FR-006. A press moves the button down; under reduced motion
    it changes colour and does not move."""
    btn = _first_button(page, site_url)
    box = btn.bounding_box()
    page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    page.wait_for_timeout(300)
    page.mouse.down()
    page.wait_for_timeout(300)
    pressed = _ty(btn)
    page.mouse.up()
    assert pressed > 0, f"a pressed button should move down; translateY = {pressed}"


def test_buttons_do_not_move_when_motion_is_reduced(still, site_url):
    btn = _first_button(still, site_url)
    box = btn.bounding_box()
    still.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    # Compared with the HOVERED colour, not the resting one: hover and focus
    # already change it, so a test against rest passed with :active deleted.
    btn.focus()
    rest = btn.evaluate("e => getComputedStyle(e).backgroundColor")
    still.mouse.down()
    still.wait_for_timeout(50)
    assert _ty(btn) == 0, "a button moved under reduced motion"
    assert btn.evaluate("e => getComputedStyle(e).backgroundColor") != rest, (
        "under reduced motion a press must still show, as a colour change")
    still.mouse.up()


# Waits for the focused element's own transitions to FINISH before reading:
# the theme animates link colours, and a ring read mid-transition is a timing
# result, not the ring (CON-VER-008).
RING = """async () => { const e = document.activeElement;
    if (!e || e === document.body) return null;
    await Promise.all(e.getAnimations().map(a => a.finished.catch(() => null)));
    const s = getComputedStyle(e);
    return {tag: e.tagName + '.' + e.className, style: s.outlineStyle, width: parseFloat(s.outlineWidth),
            color: s.outlineColor, shadow: s.boxShadow}; }"""
SITE_RING_COLOURS = {"rgb(0, 0, 0)", "rgb(255, 255, 255)"}


@pytest.mark.parametrize("name,path", [("home", "/"), ("contact", "/contact/"), ("post", POST)])
def test_keyboard_focus_is_visible(page, site_url, name, path):
    """SC-007 / FR-007. Tab through the first dozen stops; each must draw the
    site's own ring: solid, at least 3 px, black or white. The theme's default
    (5px auto, the browser's blue) passed a looser test with D3 deleted."""
    page.goto(site_url + path, wait_until="load")
    for i in range(12):
        page.keyboard.press("Tab")
        ring = page.evaluate(RING)
        if ring is None:
            continue
        assert ring["style"] == "solid" and ring["width"] >= 3 and ring["color"] in SITE_RING_COLOURS, (
            f"{path}: tab stop {i + 1} ({ring['tag']}) lacks the site's focus ring: {ring}")


def test_floating_buttons_ring_shows_on_a_light_page(page, site_url):
    """FR-007. The WhatsApp and Call buttons float over the white page body; a
    white ring there is invisible. They carry a black ring with a white gap, so
    it reads over light and dark alike."""
    page.goto(site_url + "/contact/", wait_until="load")
    page.keyboard.press("Tab")  # a keyboard interaction, so focus() below is :focus-visible
    for sel in (".gadjoy-fab .wa", ".gadjoy-fab .call"):
        page.locator(sel).focus()
        ring = page.evaluate(RING)
        assert ring["style"] == "solid" and ring["color"] == "rgb(0, 0, 0)", f"{sel}: {ring}"
        assert "rgb(255, 255, 255)" in ring["shadow"], f"{sel}: no white gap inside the ring: {ring}"


@pytest.mark.parametrize("name,path", sorted(PAGES.items()))
def test_nothing_moves_when_motion_is_reduced(still, site_url, name, path):
    """SC-008 / FR-008, and the check `003` SC-006 and `005` SC-004 have owed
    since June. After load, under reduce, no animation or transition is running
    and every counter shows its final value."""
    still.goto(site_url + path, wait_until="load")
    still.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    still.wait_for_timeout(400)
    running = still.evaluate("""() => document.getAnimations()
        .filter(a => a.playState === 'running')
        .map(a => (a.animationName || a.transitionProperty || a.constructor.name) + ' on ' +
                  (a.effect && a.effect.target ? a.effect.target.tagName + '.' + a.effect.target.className : '?'))""")
    assert not running, f"{path}: {len(running)} animations running under reduced motion: {running[:5]}"
    moved = still.evaluate("window.__moved")
    assert not moved, f"{path}: {len(moved)} animations started under reduced motion: {moved[:5]}"
    unfinished = still.evaluate("""() => [...document.querySelectorAll('[data-count], .counter')]
        .filter(e => e.dataset.count && (e.querySelector('.num-v') || e).textContent.replace(/[^0-9]/g, '') !== String(e.dataset.count).replace(/[^0-9]/g, ''))
        .map(e => (e.querySelector('.num-v') || e).textContent.trim() + ' != ' + e.dataset.count)""")
    assert not unfinished, f"{path}: counters not at their final value: {unfinished}"


def test_a_number_on_screen_at_load_never_snaps_to_zero(browser, site_url):
    """FR-008, from review of #57: with the final figures in the markup, a
    count-up that restarts from 0 flashes "15,000+" -> "0+" for a reader who
    has already seen it. A viewport tall enough to show the band at load, motion
    allowed, sampled every frame for a second."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 4200})
    pg = ctx.new_page()
    try:
        pg.goto(site_url + "/", wait_until="domcontentloaded")
        seen = pg.evaluate("""() => new Promise(done => { const out = new Set(); const t0 = performance.now();
            (function tick() { document.querySelectorAll('.num[data-count] .num-v').forEach(v => out.add(v.textContent.trim()));
              performance.now() - t0 < 1000 ? requestAnimationFrame(tick) : done([...out]); })(); })""")
        assert seen, "no stats numbers found"
        zeros = [v for v in seen if v.replace(",", "").rstrip("+hday-").strip() == "0"]
        assert not zeros, f"a number visible at load showed {zeros}; every value seen: {seen}"
    finally:
        ctx.close()


def test_a_number_below_the_fold_counts_up_and_ends_on_the_markup_figure(browser, site_url):
    """FR-008. A viewport only 400 px tall, so the band is below the fold by
    construction. Scrolled into view with motion allowed, every figure must be
    seen mid-count and must end on the exact markup string."""
    ctx = browser.new_context(viewport={"width": 1440, "height": 400})
    pg = ctx.new_page()
    try:
        pg.goto(site_url + "/", wait_until="load")
        pg.wait_for_function("""() => [...document.querySelectorAll('.num[data-count] .num-v')]
            .every(v => v.dataset.armed === '1')""", timeout=10000)
        pg.evaluate("""() => { window.__counts = new Set();
            (function tick() { document.querySelectorAll('.num[data-count] .num-v').forEach(v => window.__counts.add(v.textContent));
              requestAnimationFrame(tick); })(); }""")
        pg.locator(".gadjoy-stats").scroll_into_view_if_needed()
        pg.wait_for_function("""() => [...document.querySelectorAll('.num[data-count]')].every(n =>
            n.querySelector('.num-v').textContent === n.querySelector('.sr-only').textContent)""", timeout=10000)
        final = pg.evaluate("[...document.querySelectorAll('.num[data-count] .num-v')].map(v => v.textContent)")
        assert final == pg.evaluate("[...document.querySelectorAll('.num[data-count] .sr-only')].map(e => e.textContent)")
        assert all(f and not f.startswith("0") for f in final), f"figures ended on {final}"
        seen = pg.evaluate("[...window.__counts]")
        assert len(set(seen) - set(final)) >= 3, f"no count-up was seen; values: {sorted(seen)[:12]}"
    finally:
        ctx.close()

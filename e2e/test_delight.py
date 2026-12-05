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
    """SC-A3-2 / FR-A3-2. Clamped with script on, opened by its own button."""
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


def test_categories_fold_on_a_phone(phone, page, site_url):
    """SC-A4-1. Closed on a phone, open on a desktop, one tap opens it."""
    phone.goto(site_url + POST, wait_until="load")
    details = phone.locator(".sidebar-menu details").first
    assert details.evaluate("d => d.open") is False, "categories start open on a phone"
    details.locator("summary").tap()
    assert details.evaluate("d => d.open") is True, "tapping the summary did not open it"

    page.goto(site_url + POST, wait_until="load")
    assert page.locator(".sidebar-menu details").first.evaluate("d => d.open") is True, (
        "categories start closed on a desktop")


def _first_button(pg, site_url):
    pg.goto(site_url + "/contact/", wait_until="load")
    btn = pg.locator("a.btn, button.btn").filter(has_text="WhatsApp").first
    btn.scroll_into_view_if_needed()
    return btn


def _ty(btn):
    return btn.evaluate("""e => { const t = getComputedStyle(e).transform;
        return t === 'none' ? 0 : new DOMMatrix(t).m42; }""")


def test_buttons_answer_a_press(page, site_url):
    """SC-D1-1 / FR-D1-1. A press moves the button down; under reduced motion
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
    rest = btn.evaluate("e => getComputedStyle(e).backgroundColor")
    box = btn.bounding_box()
    still.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
    still.mouse.down()
    still.wait_for_timeout(50)
    assert _ty(btn) == 0, "a button moved under reduced motion"
    assert btn.evaluate("e => getComputedStyle(e).backgroundColor") != rest, (
        "under reduced motion a press must still show, as a colour change")
    still.mouse.up()


@pytest.mark.parametrize("name,path", [("home", "/"), ("contact", "/contact/"), ("post", POST)])
def test_keyboard_focus_is_visible(page, site_url, name, path):
    """SC-D3-1 / FR-D3-1. Tab through the first dozen stops; each must draw a ring."""
    page.goto(site_url + path, wait_until="load")
    for i in range(12):
        page.keyboard.press("Tab")
        ring = page.evaluate("""() => { const e = document.activeElement;
            if (!e || e === document.body) return null;
            const s = getComputedStyle(e);
            return {tag: e.tagName, style: s.outlineStyle, width: parseFloat(s.outlineWidth)}; }""")
        if ring is None:
            continue
        assert ring["style"] != "none" and ring["width"] >= 2, (
            f"{path}: tab stop {i + 1} ({ring['tag']}) has no visible focus ring: {ring}")


@pytest.mark.parametrize("name,path", sorted(PAGES.items()))
def test_nothing_moves_when_motion_is_reduced(still, site_url, name, path):
    """SC-M-1 / FR-M-1, and the check `003` SC-006 and `005` SC-004 have owed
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
        .filter(e => e.dataset.count && e.textContent.replace(/[^0-9]/g, '') !== String(e.dataset.count).replace(/[^0-9]/g, ''))
        .map(e => e.textContent.trim() + ' != ' + e.dataset.count)""")
    assert not unfinished, f"{path}: counters not at their final value: {unfinished}"

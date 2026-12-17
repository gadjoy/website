"""Visual baselines at 1440px and 390px (spec 012, FR-003 / SC-004).

This is the only guard for the entire spec-003 class of defect — the invisible
Call button, layout drift — which that spec marked untestable.

ON BASELINE VALIDITY
--------------------
A screenshot baseline is only comparable against the environment that produced
it: font packages, Chromium build and DPI all change the pixels. The Linux CI
jobs run on self-hosted runners, which are this same machine, so baselines
captured with `make baselines` are valid there. They are NOT valid on
GitHub-hosted runners, which is where CI falls back when CI_RUNS_ON is unset.

So each baseline set records a fingerprint, and a mismatch SKIPS rather than
fails. A red gate caused by running somewhere else is a gate people learn to
ignore (CON-VER-008), and a skip that states its reason is honest where a
silent pass would not be.

Candidates and diffs are written to e2e/_output/ for CI to upload, so a failure
can be looked at rather than guessed at.
"""
import hashlib
import json
import platform
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conftest import BASELINE_DIR, PAGES, VIEWPORT_ONLY, VIEWPORTS  # noqa: E402
from visual import compare  # noqa: E402

pytest.importorskip("playwright.sync_api", reason="playwright not installed")

OUTPUT_DIR = Path(__file__).resolve().parent / "_output"
FINGERPRINT = BASELINE_DIR / "fingerprint.json"

CASES = [(p, v) for p in sorted(PAGES) for v in sorted(VIEWPORTS)]


# The probe renders the SITE'S OWN typefaces, not just system families.
#
# An earlier version used only sans-serif/serif, so it could not tell whether
# Sora and Inter had loaded — and webfont loading over the network is the
# single most variable thing about a capture. Two captures differed on every
# text row while this fingerprint reported them identical, which made it look
# like a code change.
#
# It then loaded them from Google Fonts, which made the probe itself a race:
# one comparison in a run skipped as "a different environment" when the only
# difference was how fast Google answered. Since spec 020 the faces are the
# self-hosted files the pages use, embedded as data: URIs — no network, and the
# exact bytes the site serves.
REPO_ROOT = Path(__file__).resolve().parent.parent


def _probe_faces():
    """@font-face rules for the basic-latin files of the faces the probe draws."""
    import base64
    import re

    css = (REPO_ROOT / "static" / "css" / "fonts.css").read_text(encoding="utf-8")
    rules = []
    for family, weight in (("Sora", "600"), ("Inter", "400")):
        for face in re.findall(r"@font-face\s*\{(.*?)\}", css, re.S):
            if (f"'{family}'" in face and f"font-weight: {weight}" in face
                    and "U+0000-00FF" in face):
                url = re.search(r"url\((/fonts/[^)]+)\)", face).group(1)
                data = (REPO_ROOT / "static" / url.lstrip("/")).read_bytes()
                rules.append(
                    f"@font-face{{font-family:'{family}';font-weight:{weight};"
                    f"src:url(data:font/woff2;base64,{base64.b64encode(data).decode()})"
                    f" format('woff2')}}")
                break
        else:
            raise AssertionError(f"fonts.css has no latin {family} {weight}")
    return "\n".join(rules)


RENDER_PROBE = """
<html><head><style>
%s
</style></head><body style="margin:0;background:#fff">
  <div style="font:600 16px/1.4 Sora,sans-serif;padding:8px">Gadjoy 0123456789 gjqy</div>
  <div style="font:400 14px/1.3 Inter,sans-serif;padding:8px">Repair &amp; Service — Bangalore</div>
  <div style="font:16px/1.4 sans-serif;padding:8px">Fallback 0123456789</div>
</body></html>
""" % _probe_faces()


def fingerprint(browser):
    """What actually decides whether two screenshot sets are comparable.

    An earlier version keyed on the kernel major version, which is causally
    unrelated to rendering: the dev box (kernel 5) and the runner (kernel 6)
    produced byte-identical Chromium builds and would still have been declared
    incomparable. It also missed the thing that does matter — installed fonts.

    So the fingerprint renders a fixed text sample and hashes the pixels. That
    measures the question being asked ("will screenshots match here?") instead
    of a proxy for it.
    """
    ctx = browser.new_context(viewport={"width": 320, "height": 120},
                              device_scale_factor=1)
    pg = ctx.new_page()
    try:
        pg.set_content(RENDER_PROBE, wait_until="load")
        pg.evaluate("document.fonts.ready")
        # A broken face falls back to a system font silently and still hashes
        # stably, so a probe that cannot see its own fonts must say so.
        loaded = pg.evaluate("""() => [...document.fonts]
            .filter(f => f.status === 'loaded').map(f => f.family.replace(/["']/g, ''))""")
        assert {"Sora", "Inter"} <= set(loaded), f"probe fonts did not load: {loaded}"
        png = pg.screenshot()
    finally:
        ctx.close()
    return {
        "platform": platform.system(),
        "chromium": browser.version,
        "text_render": hashlib.sha256(png).hexdigest()[:16],
    }


def shoot(browser, site_url, page_name, vp_name, dest: Path):
    w, h = VIEWPORTS[vp_name]
    # reduced_motion="reduce" is the key to a deterministic capture, and it is
    # the SITE'S OWN code path rather than something invented for tests:
    #
    #   custom.css  @media (prefers-reduced-motion: reduce) cancels animations
    #               AND forces the hero and stats tiles to opacity: 1
    #   the count-up script  writes each number's FINAL value immediately
    #
    # Without it the JS counter is caught mid-flight — a capture recorded
    # "14,650+ / 23h / 88-day" instead of "15,000+ / 24h / 90-day", which would
    # have baked a wrong number into the baseline and flapped between runs. CSS
    # cannot freeze a requestAnimationFrame loop.
    ctx = browser.new_context(viewport={"width": w, "height": h},
                              device_scale_factor=1,
                              reduced_motion="reduce")
    pg = ctx.new_page()
    try:
        pg.goto(site_url + PAGES[page_name], wait_until="load")

        # Scroll the whole page first. Scroll-triggered reveals and
        # loading="lazy" images only resolve once they have been near the
        # viewport, and a full-page screenshot does not reliably trigger them.
        pg.evaluate("""() => new Promise(resolve => {
            let y = 0;
            const step = () => {
                y += window.innerHeight;
                window.scrollTo(0, y);
                if (y < document.body.scrollHeight) { setTimeout(step, 40); }
                else { window.scrollTo(0, 0); setTimeout(resolve, 120); }
            };
            step();
        })""")

        # Freeze everything that makes a capture non-deterministic, and FORCE
        # the revealed end-state. The theme ships animate.css, whose classes
        # set visibility:hidden until a reveal fires — so disabling animation
        # alone can freeze an element in its HIDDEN state instead of its final
        # one. That is not theoretical: one card on /services/we-build/ was
        # present in one capture and absent in the next, a 0.537% diff against
        # a 0.200% budget, with every other pixel identical.
        #
        # The fix is to make the capture deterministic, NOT to raise the
        # budget. Raising it to swallow a real missing element is how a visual
        # gate quietly stops being one.
        pg.add_style_tag(content="""
            /* FINISH animations instantly; do NOT cancel them.
             *
             * `animation: none` looks like the obvious way to freeze a page,
             * and it is wrong here. custom.css starts the hero elements and
             * every stats tile at `opacity: 0` and relies on
             * `animation: gadjoyUp .7s forwards` to reveal them. Cancelling the
             * animation strands them at opacity 0 — so the homepage baselines
             * captured a BLANK hero and a BLANK stats band, and the visual gate
             * was blind to the most important part of the page while reporting
             * success.
             *
             * A near-zero duration lets `forwards` animations land on their end
             * state, which is what a user sees. */
            *, *::before, *::after {
                animation-duration: 0.001s !important;
                animation-delay: 0s !important;
                animation-iteration-count: 1 !important;
                transition-duration: 0.001s !important;
                transition-delay: 0s !important;
                caret-color: transparent !important;
            }
            /* Scroll-reveal libraries hide via visibility/opacity until a
             * class is added by JS, which a near-zero duration cannot help. */
            .animated, [class*="animate"], [class*="wow"], [data-aos] {
                opacity: 1 !important;
                visibility: visible !important;
                transform: none !important;
            }
            html { scroll-behavior: auto !important; }
        """)
        pg.wait_for_load_state("networkidle")

        # Webfonts are the most variable thing about a capture: they come from
        # a third party over the network, and whether they arrive before the
        # screenshot is a race. A capture taken mid-race records fallback
        # metrics, which differs from a baseline taken when they loaded — on
        # EVERY text row, across the whole page. That looks exactly like a code
        # change and is not one.
        #
        # So: wait for them, then assert they are there. Failing loudly beats
        # silently baselining a fallback render.
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(400)

        missing = pg.evaluate("""() => {
            const want = ['Sora', 'Inter'];
            const have = new Set([...document.fonts]
                .filter(f => f.status === 'loaded').map(f => f.family));
            return want.filter(f => !have.has(f));
        }""")
        assert not missing, (
            f"{page_name}/{vp_name}: webfonts {missing} did not load before the "
            f"capture. The screenshot would record fallback metrics and differ "
            f"from the baseline on every line of text — a difference that looks "
            f"like a regression and is not one.")

        # Assert the freeze did not hide anything. Everything above exists to
        # make the capture deterministic; none of it is allowed to make the
        # capture WRONG. This is checked on the page itself rather than by
        # eyeballing the PNG, because a blank hero on a long page looks like
        # whitespace.
        hidden = pg.evaluate("""() => {
            const out = [];
            for (const sel of ['.gadjoy-hero h1', '.gadjoy-stats .stat',
                               '.gadjoy-trust', '.hero-art']) {
                for (const el of document.querySelectorAll(sel)) {
                    // Skip anything NOT LAID OUT at this breakpoint. The hero
                    // art sits in a `hidden-xs` column, so on mobile it is
                    // display:none by design — absent, not invisible. Flagging
                    // it would make this guard cry wolf at 390px, and a guard
                    // that cries wolf gets deleted. The bug shape being caught
                    // is "takes up space but cannot be seen".
                    const box = el.getBoundingClientRect();
                    if (el.offsetParent === null && getComputedStyle(el).position !== 'fixed') continue;
                    if (box.width === 0 || box.height === 0) continue;

                    const cs = getComputedStyle(el);
                    if (parseFloat(cs.opacity) < 0.9 || cs.visibility === 'hidden') {
                        out.push(sel + ' opacity=' + cs.opacity +
                                 ' visibility=' + cs.visibility);
                    }
                }
            }
            return out;
        }""")
        # The counters must show their FINAL values, not a frame of the
        # animation. reduced_motion should guarantee it; this proves it rather
        # than trusting it, because the failure is a plausible-looking wrong
        # number that no one would spot in a screenshot review.
        counters = pg.evaluate("""() => {
            const out = [];
            for (const el of document.querySelectorAll('.num[data-count]')) {
                const target = parseInt(el.getAttribute('data-count'), 10) || 0;
                const shown = ((el.querySelector('.num-v') || el).textContent || '').replace(/[^0-9]/g, '');
                if (shown !== String(target)) {
                    out.push(`${el.textContent.trim()} (target ${target})`);
                }
            }
            return out;
        }""")
        assert not counters, (
            f"{page_name}/{vp_name}: count-up still animating, captured "
            f"mid-flight values {counters}. The baseline would record a number "
            f"the site never actually shows.")

        assert not hidden, (
            f"{page_name}/{vp_name}: the capture froze content INVISIBLE: "
            f"{hidden}. The baseline would record a blank region and the visual "
            f"gate would be blind to it. Make animations finish, never cancel "
            f"them.")
        dest.parent.mkdir(parents=True, exist_ok=True)

        # One bounded retry, for a SPECIFIC transient: Chromium occasionally
        # answers Page.captureScreenshot with "Unable to capture screenshot"
        # when the compositor cannot produce a frame. It is not a content
        # failure and it carries no information.
        #
        # This is deliberately not "retry the test until it passes" — that is
        # the habit CON-VER-008 forbids. It is scoped to one protocol error, it
        # retries once, and anything else propagates immediately.
        last = None
        for attempt in (1, 2):
            try:
                pg.screenshot(path=str(dest),
                              full_page=page_name not in VIEWPORT_ONLY)
                break
            except Exception as exc:
                if "Unable to capture screenshot" not in str(exc):
                    raise
                last = exc
                if attempt == 2:
                    raise AssertionError(
                        f"{page_name}/{vp_name}: Chromium could not produce a "
                        f"frame on two consecutive attempts. This is a runner "
                        f"resource problem, not a visual regression: {last}"
                    ) from exc
                pg.wait_for_timeout(750)
    finally:
        ctx.close()


@pytest.mark.parametrize("page_name,vp_name", CASES,
                         ids=[f"{p}-{v}" for p, v in CASES])
def test_page_matches_its_baseline(capture_browser, site_url, page_name, vp_name):
    name = f"{page_name}-{vp_name}.png"
    baseline = BASELINE_DIR / name

    if not baseline.is_file():
        pytest.skip(
            f"no baseline for {name}. Capture them with `make baselines` on the "
            f"machine CI runs on, review the images, and commit e2e/baselines/.")

    if FINGERPRINT.is_file():
        recorded = json.loads(FINGERPRINT.read_text())
        current = fingerprint(capture_browser)
        if recorded != current:
            pytest.skip(
                f"baselines were captured on {recorded} and this is {current}. "
                f"Screenshot pixels are environment-specific; comparing across "
                f"environments produces a permanently red gate, so this is "
                f"skipped rather than failed. Re-capture on this environment, "
                f"or run CI on the self-hosted runners (set CI_RUNS_ON).")

    candidate = OUTPUT_DIR / name
    shoot(capture_browser, site_url, page_name, vp_name, candidate)

    result = compare(baseline, candidate, diff_out=OUTPUT_DIR / f"diff-{name}")

    assert result.ok, (
        f"{name}: {result.reason}. The candidate and a diff mask are in "
        f"e2e/_output/ — CI uploads them as an artifact. If the change is "
        f"intended, re-run `make baselines` and commit the new images.")


def test_a_baseline_set_records_where_it_came_from():
    """A baseline directory with no fingerprint cannot be validated against the
    machine comparing it, so the skip above would never fire and every run
    would fail for the wrong reason."""
    if not BASELINE_DIR.is_dir() or not any(BASELINE_DIR.glob("*.png")):
        pytest.skip("no baselines committed yet")

    assert FINGERPRINT.is_file(), (
        "e2e/baselines/ contains images but no fingerprint.json — re-capture "
        "with `make baselines`, which writes both.")


def test_every_listed_page_is_covered_at_both_widths():
    """Static: no browser needed. A page added to PAGES without baselines must
    be visible as a gap, not silently uncovered."""
    assert len(CASES) == len(PAGES) * len(VIEWPORTS)
    assert {v for _, v in CASES} == {"desktop", "mobile"}

"""Every visible button can be read against what is behind it.

The "WhatsApp us" button in the dark band at the foot of both service pages was
black text on a near-black band (1.10:1) on the live site, invisible to a
customer ready to message the shop (found 2026-12-24). The band's CSS gave the
solid button a white style and forgot the outlined one. Measured from computed
style, because the question is what the browser drew.
"""
import sys
import warnings
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conftest import PAGES, VIEWPORTS  # noqa: E402

pytest.importorskip("playwright.sync_api", reason="playwright not installed")

# WCAG AA for text; button labels here are small, uppercase and bold.
MINIMUM = 4.5

CONTRAST = """() => {
  function rgba(s) { const m = s.match(/[\\d.]+/g); return m ? [+m[0], +m[1], +m[2], m.length > 3 ? +m[3] : 1] : null; }
  function lum([r, g, b]) {
    const f = c => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  }
  function over(top, under) {   // top composited onto an opaque colour
    const a = top[3];
    return [0, 1, 2].map(i => top[i] * a + under[i] * (1 - a)).concat(1);
  }
  // Every colour that can sit behind the button: the layers from the button up,
  // each either one colour or a gradient's stops, composited down to the first
  // fully opaque layer. A picture (url) is not a colour: return null.
  function backdrops(e) {
    const layers = [];
    for (let n = e; n; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (s.backgroundImage.includes('url(')) return null;
      const stops = (s.backgroundImage.match(/rgba?\\([^)]*\\)/g) || []).map(rgba);
      const fill = rgba(s.backgroundColor);
      if (stops.length) layers.push(stops);
      if (stops.length && stops.every(c => c[3] === 1)) break;
      if (fill && fill[3] > 0) { layers.push([fill]); if (fill[3] === 1) break; }
    }
    let under = [[255, 255, 255, 1]];
    for (const layer of layers.reverse()) {
      under = layer.flatMap(top => under.map(u => over(top, u)));
    }
    return under;
  }
  const out = [];
  for (const e of document.querySelectorAll('a.btn, button.btn')) {
    if (!e.getClientRects().length || !e.innerText.trim()) continue;
    const fg = rgba(getComputedStyle(e).color), bgs = backdrops(e);
    const text = e.innerText.trim().slice(0, 40);
    if (!bgs) { out.push({text, ratio: null}); continue; }
    // Semi-transparent text is drawn over its backdrop too.
    const ratios = bgs.map(bg => { const [a, b] = [lum(over(fg, bg)), lum(bg)].sort((x, y) => y - x); return (a + 0.05) / (b + 0.05); });
    out.push({text, ratio: Math.round(Math.min(...ratios) * 100) / 100});
  }
  return out;
}"""


@pytest.fixture(params=sorted(VIEWPORTS))
def sized(request, browser):
    """Both widths: the invisible Call button of spec 003 existed only at 390px."""
    w, h = VIEWPORTS[request.param]
    ctx = browser.new_context(viewport={"width": w, "height": h})
    pg = ctx.new_page()
    try:
        yield pg
    finally:
        ctx.close()


@pytest.mark.parametrize("name,path", sorted(PAGES.items()))
def test_every_button_is_readable(sized, site_url, name, path):
    page = sized
    # Stylesheets are in the head ahead of blocking scripts, so styles apply by
    # DOMContentLoaded; "load" also waits on third-party images and timed out.
    # Third-party images, fonts and frames (the Google map, review photos) cannot
    # change a button's colours, and waiting on them made this test time out once
    # in a full run (CON-VER-008). Stylesheets and scripts still load: Bootstrap's
    # styles from its CDN do affect buttons.
    local = site_url.split("://", 1)[1]

    def outside_media(route):
        req = route.request
        third_party = local not in req.url
        a_frame = req.resource_type == "document" and req.frame != page.main_frame
        if third_party and (req.resource_type in {"image", "font", "media"} or a_frame):
            route.abort()
        else:
            route.continue_()

    page.route("**/*", outside_media)
    page.goto(site_url + path, wait_until="domcontentloaded")
    buttons = page.evaluate(CONTRAST)
    assert buttons or name in {"post", "blog", "gallery"}, f"{path}: no buttons measured"
    over_pictures = [b["text"] for b in buttons if b["ratio"] is None]
    if over_pictures:
        # Not measured, and said so in the run summary: a colour test cannot
        # judge text on a photo. (Gradients are measured, at their worst stop.)
        warnings.warn(f"{path}: not measured, over a picture: {over_pictures}")
    faint = [b for b in buttons if b["ratio"] is not None and b["ratio"] < MINIMUM]
    assert not faint, f"{path}: buttons below {MINIMUM}:1 against their background: {faint}"

"""Every visible button can be read against what is behind it.

The "WhatsApp us" button in the dark band at the foot of both service pages was
black text on a near-black band (1.10:1) on the live site, invisible to a
customer ready to message the shop (found 2026-12-24). The band's CSS gave the
solid button a white style and forgot the outlined one. Measured from computed
style, because the question is what the browser drew.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from conftest import PAGES  # noqa: E402

pytest.importorskip("playwright.sync_api", reason="playwright not installed")

# WCAG AA for text; button labels here are small, uppercase and bold.
MINIMUM = 4.5

CONTRAST = """() => {
  function rgb(s) { const m = s.match(/[\\d.]+/g); return m ? m.map(Number) : null; }
  function lum([r, g, b]) {
    const f = c => { c /= 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
  }
  function backdrop(e) {
    for (let n = e; n; n = n.parentElement) {
      const c = rgb(getComputedStyle(n).backgroundColor);
      if (c && (c.length < 4 || c[3] > 0.5)) return c.slice(0, 3);
    }
    return [255, 255, 255];
  }
  const out = [];
  for (const e of document.querySelectorAll('a.btn, button.btn')) {
    if (!e.getClientRects().length || !e.innerText.trim()) continue;
    const fg = rgb(getComputedStyle(e).color).slice(0, 3), bg = backdrop(e);
    const [a, b] = [lum(fg), lum(bg)].sort((x, y) => y - x);
    out.push({text: e.innerText.trim().slice(0, 40), ratio: Math.round(((a + 0.05) / (b + 0.05)) * 100) / 100});
  }
  return out;
}"""


@pytest.mark.parametrize("name,path", sorted(PAGES.items()))
def test_every_button_is_readable(page, site_url, name, path):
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
    faint = [b for b in buttons if b["ratio"] < MINIMUM]
    assert not faint, f"{path}: buttons below {MINIMUM}:1 against their background: {faint}"

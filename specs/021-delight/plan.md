# Plan: Delight

Ordered so each change is small enough to review and each lands with its own tests.

1. **Foundations** (`feat/delight-foundations`): the rules, the register, A3, A4, D1,
   D3 and the reduced-motion check. Template and stylesheet only; no content changes.
   Baselines move on the homepage (review cards), the post page (categories) and every
   page with a focused or pressed element only if captured that way (they are not).
2. **B1, drag to see the repair**: an extractor reads the column pairing from the
   WordPress dump, tests run against captured rows from that dump, and the 851 posts
   gain a shortcode that renders both figures without scripts and a range slider with.
   The size ceiling (D-5) lands first in that change.
3. **C1, C2**: truthful confirmation after "send"; a not-found page with a search over
   repair titles and the WhatsApp button.
4. **B3, B4** once the owner has answered A1 and approved the symptom list.

Approach for the foundations:

- A3 renders the whole text and lets a few lines of script clamp it and add the button,
  so the no-script page is the complete one.
- A4 uses `<details>`; an inline script immediately after it opens it at desktop width
  before first paint, so the desktop sidebar does not flash closed.
- D1/D3 are stylesheet only, in `custom.css`, each with a reduced-motion form.

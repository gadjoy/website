---
description: "Delight: moments only a repair bench would have, never at the cost of a fact"
status: in-progress
prs: []
---

# Feature Specification: Delight

**Branch**: `feat/delight-foundations` | **Date**: 2026-12-05 | **Constitution**: v2.0.0

## Problem

None of this site's twenty specs says how anything should feel. Two mention motion, and
both only to say when to switch it off (`003` SC-006, `005` SC-004), and both of those
checks are still owed. The visual gate rewards "nothing changed", which kept the site
safe without making it nicer. Meanwhile the shop's best material, 1,508 repair stories
with photos, is presented as a blog: 869 of them open with an empty "Before" heading
directly above an empty "After" heading.

The owner asked for the site to feel as made-for-you as the trip pages built in Claude
(plan reviewed 2026-11-27). This spec carries the rules every delight change obeys, a
register of what each surface does today, and one section per item, **written in the
same change as the item's tests and code**. It does not describe items ahead of their
code: trailward's first delight spec did, ran nine review rounds and never converged,
because a requirement about code that does not exist can only be checked by guessing.

## Rules

Every delight change obeys these. Adapted from trailward spec 44 (D1–D5).

- **D-1 · Never invents a fact.** A moment shows only what the source records. "Before"
  and "After" appear only where the WordPress source puts them; hours, counts and
  promises come from `hugo.yaml` or a named source (Principles III and X).
- **D-2 · Every movement has a still version.** With `prefers-reduced-motion: reduce`
  nothing animates and every counter shows its final value.
- **D-3 · Works without the flourish.** With scripts off, every page shows all its
  content; the flourish is laid on top, never the only way in.
- **D-4 · Keyboard and thumb.** Every control is reachable by keyboard with a visible
  focus ring and answers a press.
- **D-5 · Pays its weight.** A size ceiling on shipped script and style lands before
  group B (the signature moments) does.

## Register of surfaces (2026-12-05)

What each surface does today, read from the built site and the templates. Items are
chosen from here.

| Surface | Today | Item |
|---|---|---|
| Homepage review cards | Text cut at 240 characters with "…"; no way to read the rest on the page | A3 — this change |
| Post sidebar, phone | ~20 category links between the story and the footer | A4 — this change |
| Contact page, wide screen | A tall band below the form. **Not a defect**: it is the lazy Google map, blank only in screenshots; confirmed rendering on the live site 2026-12-05. The plan's A5 is withdrawn | — |
| Buttons | Hover lift for a mouse; no pressed state of the site's own | D1 — this change |
| Keyboard focus | The theme's default; not asserted anywhere | D3 — this change |
| Motion preference | Honoured in CSS; the two checks owed since `003`/`005` | D-2 check — this change |
| Repair posts | Empty "Before"/"After" headings over two photos | B1 — next change |
| Contact hours | Two sources disagree (contact page vs `hugo.yaml`) | A1 — owner to answer |
| "Usually within the hour" | A template literal with no source | A2 — owner to answer |
| Footer template credit | Kept; licence not read | A6 — owner to answer |
| Send confirmation, not-found page | Nothing after "send"; theme's default 404 | C1, C2 — later change |

## Requirements

### A3 · Reviews are shown whole

- **FR-001** — Each homepage review card carries the review's full text as archived in
  `data/reviews.json`. No truncation, no "…". Which reviews are quoted is spec 015
  FR-003 (4★ and up, labelled, since the owner's decision of 2026-12-26).
- **FR-002** — With scripts on, a long review is clamped to a fixed number of lines with
  a "Read the whole review" button (`aria-expanded`) that opens it in place. With scripts
  off, the text is simply whole (D-3).
- **FR-003** — Stars show the rating out of five: filled glyphs for the rating, dimmed
  glyphs for the rest, and `role="img"` with an `aria-label` stating it (a label on a
  plain `div` is not read). `/testimonials/` gets the same role.
  A one-star review drawn as a single star reads as a rendering fault.

### A4 · Categories fold on a phone

- **FR-004** — The categories widget keeps a real `<h3>` heading naming the exact number
  of categories, over the full list; that is what a reader without scripts gets. A script
  run before paint turns the heading's text into a button (`aria-expanded`) that folds the
  list: closed below 768 px, open at 768 px and wider. (A `<details>`/`<summary>` was tried
  first and dropped in review: a heading inside `<summary>` is lost to heading navigation.)
- **FR-005** — Category names and counts are unchanged: the list is the taxonomy as
  stored, including the duplicate-looking names WordPress kept as separate terms
  (Principle III).

### D1 · Buttons answer a press

- **FR-006** — `.btn` elements show a pressed state on `:active`: they move down, not up,
  for the duration of the press. Inside `prefers-reduced-motion: reduce` the state is a
  colour change only, with no movement.

### D3 · A visible focus ring

- **FR-007** — Every link, button and form control shows the site's ring when focused
  from the keyboard (`:focus-visible`): solid, at least 3 px, black on the light page and
  white in the black sections. The floating WhatsApp and Call buttons, which sit over both,
  get a black ring with a white gap.

### D-2 check · Motion is off for anyone who asks

- **FR-008** — With `prefers-reduced-motion: reduce`, no key page has a running CSS
  animation or transition after load, and every counter shows its final value. This is
  the browser check `003` SC-006 and `005` SC-004 have owed since June. The stats figures
  are written in the markup and stand still for every reader. **The count-up animation was
  removed** in review of #57: each of four rounds found a new way for it to show a wrong,
  zero or vanishing figure (timing of the first observer callback, layout settling after
  load, partial visibility, font-dependent formatting). A still, true number is worth more
  than a moving one that is sometimes false (D-1); it can return as its own item with a
  design that does not touch the figure's text.

## Success Criteria

| # | Criterion | Coverage |
|---|---|---|
| SC-001 | Built homepage review texts equal the archive's texts | ✅ `test_homepage_review_cards_carry_the_whole_review` |
| SC-002 | A long review clamps and opens by its button | ✅ `test_long_review_opens_in_place` |
| SC-003 | Stars are out of five with a label | ✅ `test_review_stars_are_out_of_five` |
| SC-004 | Categories are a disclosure, closed on a phone, open on a desktop | ✅ `test_categories_widget_is_a_disclosure`, `test_categories_fold_on_a_phone` |
| SC-005 | Names and counts unchanged | ✅ `test_categories_widget_lists_every_term` |
| SC-006 | A pressed button moves down | ✅ `test_buttons_answer_a_press` |
| SC-007 | Keyboard focus is visible | ✅ `test_keyboard_focus_is_visible` |
| SC-008 | Nothing animates under reduced motion | ✅ `test_nothing_moves_when_motion_is_reduced` |

All OWED when written; tests precede code (CON-PROC-001, CON-PROC-005).

## How it should feel

No machine can tell. Each delight PR links a page the owner opens on a phone before it
merges, and their yes or no is recorded on the PR.

## Out of scope for this change

- B1 (drag to see the repair), which needs the pairing read from the WordPress source:
  measured 2026-12-05, 851 published posts record it as a two-column block under
  "Before | After" column headings. Its own change.
- A1, A2, A6: waiting on the owner. Group E (the look) unless asked.

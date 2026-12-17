# Tasks: Delight

> **Status: foundations in review.** T-7 waits on the CI baseline capture; T-8 on the owner
> looking on a phone. B1 and later items get their own section when their change opens.

## Foundations

- [x] T-1 Tests written and seen red against the unchanged site (SC-001..SC-003, SC-004, SC-005, SC-006, SC-007):
      3 of 4 build-output tests and 6 of 14 browser tests failed. `test_categories_widget_lists_every_term`
      and the reduced-motion button test passed on arrival: they guard what must NOT change.
- [x] T-2 SC-008 red on arrival on `/` (counters at 0 under reduced motion). Strengthened to record every
      animation that starts; removing the reduced-motion rule then failed 4 pages with `gadjoyUp`
- [x] T-3 A3: whole reviews, clamp and button, stars out of five
- [x] T-4 A4: categories disclosure
- [x] T-5 D1, D3: pressed state, focus ring
- [x] T-6 Mutants applied (`git diff --stat` non-empty each time) and failed: `truncate 240` restored;
      dimmed stars removed; desktop-open script removed; reduced-motion `*` rule removed
- [x] T-7 Baselines recaptured on CI (run 50127346154) and inspected; only the intended regions
      moved. gallery-mobile differed 0.014% in a thumbnail, outside this change; kept
- [x] T-7a Review round 1 (8 findings, all valid) fixed; each new guard mutated and seen red,
      except one survivor stated plainly: removing the after-fonts re-measure of reviews fails
      no test, because with today's four archived reviews no line count crosses the clamp in
      either typeface. The re-measure is kept as defence, unproven
- [x] T-7b Review rounds 2–4 (delta reviews of the fix commits) fixed. Round 4 still found count-up
      timing defects, so the count-up was removed rather than patched a fifth time; its guard is
      `test_the_figures_never_change_on_screen`, seen red with a 0 put back in the markup.
      Declined with reasons on the PR: vendoring Bootstrap (its own change); a focus ring the
      width of the categories bar (the ring marks the control; the wider target is for thumbs)
- [ ] T-8 Owner looks on a phone; yes/no recorded on the PR

## B1 — drag to see the repair

- [x] T-9 Pairing measured in the dump: 851 column-layout posts, 318 in the 2021 layout, out of scope
- [x] T-10 **Order, stated rather than back-dated:** `before_after.py` was drafted before its unit
      tests (CON-PROC-005 broken for the tool). Remedy: each guard mutated afterwards and seen red —
      columns swapped; the photo check removed; one post's pair swapped by hand; the sweep's
      reduced-motion gate removed; the keyboard handler removed
- [x] T-11 Content guards seen red before the rewrite (no manifest), green after
- [x] T-12 848 posts rewritten; a line-by-line check found no text lost (the one flagged line was
      WordPress's own "This image has an empty alt attribute" placeholder; its photo is kept)
- [x] T-13 Weight ceilings (FR-012) set from measurement, seen red with a ceiling below today's size
- [x] T-13a Review round 1 on #58 (10 findings) fixed. New guards each seen red alone: shape
      check removed; a finger treated as a mouse; the sweep's cancel on input removed; the focus
      class removed; a pair added in another shortcode spelling. (A first combined run was void:
      the content mutant broke the page the browser mutants used, so they were rerun alone.)
- [x] T-13b Review round 2 on #58 (10 findings): 8 fixed; declined with reasons on the PR — phone
      captions stack (the round-1 fix, intended); the script's `?now.Unix` matches how custom.css
      is already loaded. Mutants red: a scrolling finger ending the sweep; the tap handler removed.
      **Survivor, stated:** removing the keydown ring fallback fails nothing in Chromium, which
      already treats focus from a mouse press as keyboard-visible; kept for other engines, unproven
- [x] T-13c Review rounds 3–5 on #58 fixed (spec gate checks the tested commit and steps aside when
      superseded; tap vs long press; sweep tests on a paused clock; tests pinned to their branches;
      coverage of `before_after.py` 84% -> 97%, which had taken the suite under its 95% floor).
      Round 5 found no correctness defect. Declined with reasons on the PR: `preventDefault` on a
      mouse press (the site's menus close on `click`, which it does not cancel); the spec gate's
      shell has no unit test (review-enforced, run by hand against #58: 883 of 883 files listed)
- [x] T-14 Baselines: `repair` page at both widths captured on CI (run 50152953442) and inspected;
      every existing baseline pixel-identical
- [ ] T-15 Owner looks on a phone; yes/no recorded on the PR

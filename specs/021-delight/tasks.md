# Tasks: Delight

## Foundations

- [x] T-1 Tests written and seen red against the unchanged site (SC-A3-*, SC-A4-*, SC-D1-1, SC-D3-1):
      3 of 4 build-output tests and 6 of 14 browser tests failed. `test_categories_widget_lists_every_term`
      and the reduced-motion button test passed on arrival: they guard what must NOT change.
- [x] T-2 SC-M-1 red on arrival on `/` (counters at 0 under reduced motion). Strengthened to record every
      animation that starts; removing the reduced-motion rule then failed 4 pages with `gadjoyUp`
- [x] T-3 A3: whole reviews, clamp and button, stars out of five
- [x] T-4 A4: categories disclosure
- [x] T-5 D1, D3: pressed state, focus ring
- [x] T-6 Mutants applied (`git diff --stat` non-empty each time) and failed: `truncate 240` restored;
      dimmed stars removed; desktop-open script removed; reduced-motion `*` rule removed
- [ ] T-7 Baselines recaptured on CI and inspected; only the intended regions move
- [ ] T-8 Owner looks on a phone; yes/no recorded on the PR

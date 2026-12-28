# Security posture — gadjoy.in

Spec [012](specs/012-e2e-and-security-gates/). Satisfies CON-SEC-002, CON-SEC-003 and
CON-SEC-004 of the shared engineering constitution.

This file is asserted against reality by `migration/tests/test_security_posture.py`. If a
claim here stops being true, that test fails — a posture document nobody checks becomes
fiction, which is the failure CON-SEC-004 is about.

---

## OWNER DECISION (2026-12-24) — the WordPress backup stays in the public repository

**Found 2026-12-24** in a full-site review. `wordpress/backup/*.wpress_part_*` (18 tracked
parts, about 1.7 GB) is the complete All-in-One WP Migration export the migration was built
from. Its `database.sql` holds, counted without printing any value:

| Table | Rows | What it contains |
|---|---|---|
| `users` | 1 | the WordPress admin account, with its password hash |
| `usermeta` | 37 | that account's settings |
| `comments` | 22 | visitor comments, with commenters' names and email addresses |
| `options` | 442 | site settings |

The database alone holds 26 distinct email-shaped strings and 2 password-hash-shaped
strings; a count across every backup part found up to 99 email-shaped strings. The
repository is public, so all of it is readable by anyone, and has been since the backup
was committed. `.gitleaks.toml` excludes the folder after a check for `wp-config` keys only,
which is why no scan reported it.

**Decision, stated by the owner on 2026-12-24: keep the backup where it is.** It is the
source of truth every migration test and the before/after tool read from (Principle II),
and purging it would rewrite published history for every clone (CON-PROC-010). This is a
decision, not a fix: the data above remains public. Recommended to the owner, not verified
here: change the old WordPress admin password wherever it is still used.

---

## RESOLVED BY OWNER DECISION — credentials in git history

**Found 2026-10-03** while building the secret-scanning gate. **Closed 2026-10-16** by the
repository owner's assessment, recorded here rather than deleted.

This repository is **public** (created 2025-05-30). `.env` was committed in `92157832` on
**2025-06-04** and remained tracked in `HEAD` until 2026-10-03 — roughly **sixteen months
world-readable**. `.gitignore` had listed `.env` since line 13, but `.gitignore` does not
untrack a file that is already tracked, so the rule never took effect.

| Variable | Disposition |
|---|---|
| `OPENAI_API_KEY` | 164-character `sk-` project key. **Owner assessed it as no longer active (2026-10-16); no rotation performed** at that time. **On 2026-11-07 the owner stated that the key has since been rotated.** That is the owner's statement; revocation was not verified from this repository. |
| `MYSQL_ROOT_PASSWORD` | Local Docker WordPress stack, never reachable off-host |
| `WP_DB_PASSWORD` | Local Docker WordPress stack, never reachable off-host |

**What was actually done, stated precisely:** `.env` was untracked, and GitHub secret
scanning and push protection were enabled. As of 2026-10-16 the key was **not** rotated and the history was
**not** purged — the owner judged the credential inactive. That is a decision, not a
verification: this document does not claim the key was revoked, because nobody checked.
The values remain readable in history to anyone.

Recorded rather than removed because a finding that disappears leaves no trace of whether
it was fixed or forgotten (CON-DATA-001: the distinction is the information).

**2026-11-07 — the two statements disagree, and both stay.** The 2026-10-16 decision above
says no rotation; the owner said on 2026-11-07 that the key is rotated. Neither is deleted
in favour of the other (CON-DATA-003: a contradiction is reported, not reconciled). The
nightly full-history scan had failed every day since 2026-10-14 on these same four
findings, so a red scan no longer meant anything. `.gitleaksignore` now silences exactly
those four fingerprints — commit `92157832`, file `.env`, rule, line — and nothing else;
`migration/tests/test_security_posture.py` pins the list and proves a new key on the same
line of `.env` is still caught.

### Why nothing caught it for sixteen months

GitHub's own secret scanning was **disabled** on this repository, as were push protection
and Dependabot security updates — all free for public repos.

And `gitleaks` 8.21.2 with **stock rules reports "no leaks found"** against that exact
file: its `sk-` rule does not match project-scoped keys, which contain `-` and `_`. GitHub's
scanner flagged it within seconds of being switched on.

Both now run. `.gitleaks.toml` carries custom rules for the gap, and the platform scanner
provides an independent second opinion — a single scanner is a single point of failure, and
the free one was off.

## Customer device serial in git history (2026-11-13)

The committed reference deck `migration/wp-export/wp-content/uploads/2022/02/Repair-1.1.7.pptx`
embedded a customer's iPhone 7 *About* screen with the **serial number legible**. The PII
gate scanned only `static/img/uploads`, so a photo inside a document was invisible to it.

- The live site's copy of that photo was already redacted (2022/02 `image-15.webp`).
- The image inside the deck was redacted on 2026-11-13; only that zip member changed.
- A new gate extracts and OCRs images inside every tracked Office document, so this
  class of exposure fails CI from now on.
- **The unredacted version remains in git history** of this public repository. Text secret
  scanning (gitleaks) cannot see it — it is a photo. Removing it requires rewriting history,
  which invalidates every clone, and is the owner's decision. Recorded rather than left
  silent.

## Response headers

**GitHub Pages cannot set response headers.** There is no configuration — no `_headers`
file, no `netlify.toml` equivalent, no edge worker. This is a platform limitation, recorded
rather than left silent (CON-SEC-004 names silence as the failure, not the absence).

| Header | Served | Note |
|---|---|---|
| `Content-Security-Policy` | **no** | Not settable on Pages. A `<meta http-equiv>` CSP is possible but cannot carry `frame-ancestors` or `report-uri`, and would break the theme's inline scripts. Not adopted; reconsider if the site moves to a host that can set headers. |
| `Strict-Transport-Security` | **no** | Corrected 2026-12-24: this row said "yes". `curl -I https://gadjoy.in/` returns no HSTS header although "Enforce HTTPS" is on; GitHub Pages sends HSTS for `*.github.io`, not for custom domains. HTTP still redirects to HTTPS (301). |
| `X-Content-Type-Options` | **no** | Not settable. |
| `Referrer-Policy` | **meta** | Not settable as a header. Set on every page as `<meta name="referrer" content="strict-origin-when-cross-origin">` since 2026-11-14; `test_every_page_sets_a_referrer_policy` checks the built site. The map iframe on /contact/ keeps its own `referrerpolicy`. |
| `X-Frame-Options` | **no** | Not settable. |

**What the platform does allow, and what is therefore relied on:** HTTPS with an
auto-provisioned certificate, an HTTP-to-HTTPS redirect (not HSTS, see above), and the fact that the site is
wholly static — no server-side execution, no database, no session, no authentication. The
attack surface a CSP would normally reduce is correspondingly small: the only third-party
origins the pages talk to are the form endpoint and, when enabled, the analytics and
Google Maps embeds.

## Shipped tree vs build tree (CON-SEC-003)

Reported separately, because a single number misleads.

**Shipped tree (`public/`)** — static HTML, CSS, images and the theme's JavaScript. It carries
**no third-party executable dependency**: there is no `package.json` in this repository and
nothing is bundled at build time. The JavaScript that ships is the vendored theme's own,
pinned at the commit recorded in `themes/`.

**Build tree** — `migration/requirements.txt` (the test and migration toolchain), the pinned
Hugo binary, and the GitHub Actions workflows. **This is where the entire real risk lives.**
It executes in CI with a `GITHUB_TOKEN` and, for the deck pipeline, an `INTAKE_TOKEN`. A
compromised build-time dependency could alter what is published.

That asymmetry is the point of CON-SEC-003: a build-tree advisory must never be waved away
as "not shipped" here, because the build tree is the privileged one.

## Dependency advisories — and why the number depends on the interpreter

Measured 2026-10-03 against `migration/requirements.txt`, which pins only lower bounds:

| Interpreter | Result | Where it is used |
|---|---|---|
| **Python 3.13** | **No known vulnerabilities** | CI, and therefore everything that builds and deploys |
| Python 3.8 | 31 advisories across pillow, urllib3, requests, pytest, soupsieve | `make venv` on the Ubuntu 20.04 dev box only |

Both numbers are true, and reporting only one would mislead (CON-VER-005). The 3.8 figure
is **not** 31 vulnerable dependencies in this project — it is the resolver being unable to
install current releases on an interpreter they no longer support. Pillow 12.x and
urllib3 2.5+ require Python 3.9 or newer.

Nothing vulnerable ships either way: `public/` contains no Python. The 3.8 exposure is real
but narrow — it executes only when a developer runs the suite locally on that box. **The
durable fix is to stop using Python 3.8 for local development**, not to pin the
requirements downward, which would make CI worse to make a local number smaller.

The gate runs on 3.13 because that is the interpreter that actually builds and deploys
(CON-VER-004). A gate run against an environment nothing ships from would be measuring the
wrong thing.

**Exemptions (since 2026-12-24).** The nightly audit went red on 2026-12-22 on
CVE-2026-137940 (Pillow; no fixed release) and stayed red three nights with no alert. It is
exempted in `security/advisory-exemptions.txt` with a reason and a review-by date of
2027-01-31; after that date the gate fails again. The reason, that nothing here uses
Pillow's `ImageMath`, is tested by `migration/tests/test_advisory_exemptions.py`, not
trusted.

**Alerts (since 2026-12-28).** Every scheduled job reports through
`.github/workflows/report-failure.yml`: one issue per job, commented on while it keeps
failing or being cancelled, closed by its next success. Issues here are public, so they
hold only the workflow name, the run link and the time. For a finding in the history scan,
**rotate first**: untracking a file or rewriting history does not undo disclosure.

## The 70 Dependabot alerts — stale, and my trace of them was wrong (CON-SEC-003)

**Corrected 2026-11-13.** This section previously said the 70 open alerts lived in
`migration/wp-export/wp-content/themes/twenty*/package-lock.json`, that those lockfiles
were inert files in the repository, and that "the honest fix is to delete the vendored
WordPress themes".

**That was wrong.** The themes had already been deleted from `main` on **2026-09-19**
(#26, *"Drop vendored WordPress stock themes"*) — two weeks before the trace was written
on 2026-10-03. The trace took the manifest paths the Dependabot API reported and checked
that nothing *referenced* them; it never checked the files still *existed*. It recorded
an inference from the alert, not an observation of the tree (CON-DATA-001).

**What was actually true:** the 70 alerts were **stale**. Dependabot did not auto-close
them when their manifests were removed, and they stayed open for eight weeks against
files that were no longer on the default branch.

**Disposition:** all 70 dismissed on 2026-11-13 as `inaccurate`, each with a comment
citing #26. Dismissal is reversible. Open Dependabot alerts afterwards: **0**.

The shipped-tree conclusion is unchanged and still holds: no root `package.json` exists,
so CI installs no npm packages, and nothing the site ships carries a Node dependency.
`test_no_node_manifest_at_the_repo_root` still guards that.

## Gates

| Gate | Runs | Fails the build |
|---|---|---|
| `pip-audit` over `migration/requirements.txt` | every PR and push | yes, on any known advisory |
| `gitleaks` over the working tree | every PR and push | yes |
| `gitleaks` over **full history** | nightly | yes |
| Scheduled-job reporter | after every nightly Security and Canary run | no; opens or closes one issue per job |
| GitHub secret scanning | continuous, platform-side | alerts; independent of CI |
| GitHub push protection | on every push | yes — blocks the push |
| Coverage floor (95%) | every PR and push | yes |

The full-history scan is nightly rather than per-PR because it takes **6m59s** on this
repository — measured, on a 2.99 GiB pack carrying a `.wpress` backup and 15,554
`wp-export` files. Blocking every PR on a seven-minute scan is how a gate gets bypassed.

Scan reports contain the secret values they find and are therefore **never** uploaded as
CI artifacts.

## Reporting a vulnerability

Email **vivek@gadjoy.in**. This is a small business's website; there is no bug bounty, and a
response may take a few days.

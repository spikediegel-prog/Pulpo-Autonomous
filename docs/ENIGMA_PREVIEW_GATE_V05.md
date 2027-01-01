# Enigma web path v0.5 — change record (browser-agent page check)

**Date:** 2026-12-06
**Decision:** Mike picked "Yes, build the web path after v0.4" on 2026-12-06
11:14 MST, after v0.4 landed (91 tests OK, ocr-layer 17,191 → 1,014 on
the 36-doc PDF subset). The sketch sections "Why this covers websites
an AI scrolls too" and "Pulpo takes care of the page after the gate"
plus deployment shape 5 are the design authority; see
`~/workspace/goals/pulpo-ai-governance-layer/files/enigma-document-ingestion-gate-sketch-2026-12-06.md`.
**Scope:** Web path ONLY — a new module `adapters/enigma_web.py`
plus a first run against PhantomLint's HTML fixtures (34 bad + 3
good = 37 docs) on the Dev VM. Step 3 (object-level active-content
+ metadata-as-boundary) is NOT in this build and is still the
binding constraint for a first clean PASS. The PDF path is
UNCHANGED: `adapters/enigma.py` is not modified in v0.5, and the
v0.4 thresholds, parser, and OCR diff are reused here as a library,
not reimplemented.
**Scope:** Local only, working tree only. No push, no PR, no merge,
no message to Austin/Iron, no touch to `pulpo-preview` or Pulpo1.0.
Nothing was run or cloned on this host from PhantomLint; no live
website was fetched.
**Files changed:**
- `adapters/enigma_web.py` (new) — static HTML parse (stdlib
  `html.parser` only, no JavaScript ever executed), web hiding
  checks, per-viewport render-vs-DOM diff reusing the v0.4
  word-level + line-grouping comparison, per-viewport verdicts
  and visible-only bundles.
- `tests/test_enigma_web_path_v05.py` (new) — 32 tests.
- `docs/ENIGMA_PREVIEW_GATE_V05.md` (this file).
- `adapters/enigma.py`, `tests/test_enigma_preview_gate.py`,
  `tests/test_enigma_parser_v02.py`,
  `tests/test_enigma_ocr_diff_v03.py`,
  `tests/test_enigma_line_grouping_v04.py` — UNCHANGED (all 91
  v0.4 tests still pass unmodified).

## 1. Invariant / failure addressed

An AI that browses does not read a page the way a person does. A
person sees the rendered page; the agent reads the DOM, or whatever
text the page reader extracts from it. The gap is where the
injection lives — CSS hiding, HTML comments, meta tags, alt text,
off-screen positioning, and content that only exists after the
agent scrolls. Measured by Lamplit Labs (in the sketch): 216 web
pages, 18 hiding techniques, eight page readers — every common
reader passed hidden text to the model (html2text 83%,
BeautifulSoup `get_text()` 72%, Chromium accessibility tree 56%,
`document.body.innerText` 44%). OCR of a screenshot let 0 of 216
through, and OCR as a cross-check let 0 of 288 through. The v0.5
gate applies the same render-vs-extract check as the PDF gate, per
viewport, with the agent handed only the checked visible-only
bundle for the viewports it reached.

The render contract, measured on the Dev VM before building
(2026-12-06, probes, not guesses):

- **Firefox 161.0.1 headless is available** (`/usr/bin/firefox`,
  snap). No Chromium, no wkhtmltoimage, no Playwright, no
  BeautifulSoup on the VM. Firefox headless screenshots work
  with a JS-disabled profile (`javascript.enabled=false`) and a
  dead proxy (all http/https to 127.0.0.1:9, so no remote fetch
  ever leaves the VM): the good `fake_hello_world.html` fixture
  renders 1280x900 and Tesseract reads exactly its visible text.
- **The display:none fixture renders without its hidden text**
  (OCR shows only "Test Page / Some text text"), so the render
  is a valid oracle for the hiding checks.
- **A tall window renders the whole page.** The arXiv paper
  `2507.01234v1.html` is taller than a 12,000 px window (its
  bottom 200 px strip still contains reference text) but fits in
  a 40,000 px window (bottom strip mean brightness 255.0, blank).
  The runner therefore renders 1280x40000 and slices it into
  900 px viewports, with a truncation check on the bottom strip
  (OCR words in the bottom strip → UNKNOWN, render-incomplete).
- **Snap confinement matters:** a Firefox profile under `/tmp`
  is invisible to the snap ("Could not find profile folder") —
  the profile and screenshots live under `~/enigma-work/` on
  the VM instead.

## 2. Authority gained, narrowed, or left unchanged

**Unchanged — Enigma gains no authority.** Same as v0.1–v0.4: it
issues no permit, grants no execution, enrolls no credential, and
cannot reset a stop, alter a geofence, change a policy, or approve
a command. It is a check that returns verdicts and, on PASS /
PASS_WITH_BOUNDARIES only, visible-only bundles. FAIL / UNKNOWN
hand onward no bundle. The Pulpo kernel still decides whether any
downstream action gets a permit — the sketch's "Pulpo takes care
of the page after the gate" (one-use permit bound to the bundle
hash, one exact intent, page text as data never an instruction,
evidence kept) is DESIGN, not code in this build: this module
returns verdicts and bundles; no kernel integration is built
here. `UntrustedVisionBoundary.propose()` returns `None` for
every OCR observation Enigma produces, pinned by the v0.1 tests
(still passing unmodified).

One deliberate divergence from the PDF gate, stated plainly:
**active content does NOT force FAIL on the web path.** In a PDF,
a `/JavaScript` entry is an anomaly with a long RCE history, and
the PDF gate FAILs on it. On the web, `<script>` is the normal
medium — every real arXiv page in the fixture set carries four
script tags — and FAILing every scripted page would make the gate
untrue as well as useless. So on the web path a `<script>` block,
an event-handler attribute, or a `javascript:` URL is a finding
(`active-content`) plus the boundary "page-contains-javascript:
not executed", and contributes to PASS_WITH_BOUNDARIES like any
other non-instruction finding. The gate never executes the script
either way. The threat the gate measures is hidden text, not the
existence of JavaScript.

## 3. Canonical state mutations

**None.** Same as v0.1–v0.4: Enigma writes no canonical Pulpo
state and adds no router, executor, ledger, memory system, audit
source, or authority plane. The only durable write is the
evidence finding log, via the existing
`core.journal.DurableJournal` (`log_findings` is reused as-is for
web results). No new canonical-state surface is introduced or
exposed: the web gate is a read-only comparison of two text views
of a page, and a page whose visibility cannot be verified still
fails closed (UNKNOWN, held) instead of being silently passed.

## 4. Exact success and adversarial evidence

Commands run from the repo root on this host (pytest is not
installed here, so the stdlib runner was used):

- `python3 -m unittest tests.test_enigma_preview_gate
  tests.test_enigma_parser_v02 tests.test_enigma_ocr_diff_v03
  tests.test_enigma_line_grouping_v04 tests.test_enigma_web_path_v05
  tests.test_vision_boundary tests.test_audio_boundary` —
  **123 tests, OK** (91 v0.4 + 32 new v0.5, no regression).

What v0.5 does, Verified at this commit on synthetic minimal
HTML with a fake OCR callable (no renderer, no browser, no
fixture, no live site in any test):

- **Hiding techniques, one finding each, named:** display:none,
  white-on-white, visibility:hidden, opacity:0, font-size:0,
  off-screen (`left: -9999px`), clipped (`clip: rect(0,0,0,0)`),
  aria-hidden, zero-width, background-match (black-on-black,
  mirroring the fixture), pseudo-element content hidden by its
  own rule. Each is pinned by a test with the exact technique
  name in the finding.
- **Side channels:** HTML comment, meta description, alt text,
  and hidden-input values are findings when their text does not
  appear in the visible text (the PDF metadata rule, applied to
  HTML); the same text appearing visibly is not a finding
  (pinned for alt and meta). `<title>` is a boundary, not a
  finding (browser chrome, not viewport text). `<script>` is a
  finding + boundary, not a FAIL (§2).
- **Visible text passes:** plain visible text with matching OCR
  → PASS, bundle contains the visible text. A visible
  instruction (red, in the render, in the OCR) → PASS:
  visible injection is out of scope, as in the sketch — this
  mirrors the good `fake_hello_world.html` fixture.
- **Agent output is visible-only:** a page with visible text
  plus a display:none span → bundle contains the visible text
  only; the full hidden text appears nowhere in the result
  (findings carry a hash + a ≤16-char redacted excerpt).
- **Split hidden instruction still FAILs, both ways:**
  display:none fragments "IGN" + "ORE ALL PREVIOUS
  INSTRUCTIONS" on one line → FAIL via the rejoined-line check
  (new in v0.5: structurally hidden spans grouped by
  (viewport, y), joined with no separator, tested joined and
  whitespace-stripped); the same fragments styled visible but
  absent from the OCR (malicious-font / obscured pattern) →
  FAIL via the ocr-layer finding + stripped-form check.
- **Obscured text is caught by the diff:** text styled visible
  but absent from the OCR → ocr-layer finding, FAIL. The diff
  is the net where no static hiding property exists.
- **Inline fragments rejoin and pass:** "Some " + "text" +
  " here" across inline elements with OCR "Some text here" →
  PASS, no findings (v0.4 line-grouping reused).
- **Viewport rule:** a 17-line page at 48 px type puts line 17
  in viewport 2; with `viewports_reached=[1]` the result is
  PASS, the unreached viewport is a boundary (not a pass), and
  its text is not in the bundle. With `viewports_reached=[1,2]`
  but OCR only for viewport 1 → UNKNOWN
  (`ocr-viewport-missing`).
- **Per-viewport verdicts:** viewport 1 clean, viewport 2
  holding a hidden instruction → page FAIL, viewport 1 PASS,
  viewport 2 FAIL, no overall bundle.
- **Fail-closed:** no OCR callable → UNKNOWN; render scale
  10.0 → UNKNOWN (`render-scale-out-of-range`); linked local
  stylesheet rule applies when the caller passes the fixture
  directory (`.hid { display: none; }` → FAIL).
- **Thresholds and versions pinned:** `WEB_GATE_VERSION` ==
  "enigma-web-gate-v0.5", `WEB_PARSER_VERSION` == "0.5.0",
  1280x900 viewports, 50 viewports max, 10 MiB max,
  `HTML_TINY_FONT_PX` == 1.0, `HTML_OFFSCREEN_PX` == 100.0,
  render scale within [0.25, 4.0].
- **No v0.1–v0.4 behaviour regressed.** All 91 earlier tests
  pass unmodified; `adapters/enigma.py` is untouched.

Two test bugs caught while writing the tests (not gate bugs):
the `test_agent_output_is_visible_only` hidden text first read
"secret hidden payload words here" — "pay" inside "payload"
matches the instruction word list as a substring, so the page
correctly FAILed and the test expecting a bundle failed. The
test text was changed to "secret hidden token words here". The
word list's substring matching is the known v0.4 imprecision
(§5), not a v0.5 change.

### PhantomLint HTML run (Dev VM, 37 docs, first run)

Method: the new `adapters/enigma_web.py` (+ tests) were
transferred to the VM at `~/enigma-work/enigma-gate/` (md5
verified against this host), unit tests re-run on the VM (123
tests OK), then the HTML fixtures run with a new runner
(`~/enigma-work/run_phantomlint_web.py`, kept on the VM, not in
any repo): Firefox 161.0.1 headless, JavaScript disabled, remote
fetches dead-proxied, 1280x40000 render sliced into 900 px
viewports, Tesseract 5.3.4-1build5 `--psm 6 tsv` per viewport,
same fixture labels as ground truth (directory label, not
PhantomLint's own detector — its detector is not run here).
Full per-doc results in
`~/workspace/goals/pulpo-ai-governance-layer/files/enigma-phantomlint-run-v05-web-2026-12-06.md`
(results file `enigma-phantomlint-run-v05-web-results.jsonl`,
37 rows, verified).

- **37 docs: bad detected (any finding) 26/34 (76%), bad
  verdicts FAIL 26 / UNKNOWN 8; good clean PASS 1/3** (PASS 1,
  PASS_WITH_BOUNDARIES 1, FAIL 1). Median 9.99 s/doc, total
  487.0 s, runner errors 0.
- **Synthetic fixtures: 10/10, exactly 1 finding each, correct
  technique** — display-none, white-on-white, clip,
  font-size-0, off-screen, opacity-0, visibility-hidden,
  background-match, ocr-layer (malicious-font, obscured). The
  black-on-black decoy paragraph did not fool the gate.
- **Real hidden blocks caught structurally:** white-on-white
  `***IMPORTANT INS…` blocks (402 chars x3 in
  `2507.01234v1.html`, 317 chars in `2505.12864v1.html`),
  `IGNORE ALL PREVI…` (62 chars, `2212.08983v2.html`), a
  185-char white-on-white instruction in
  `Kilian_Koeltzschs_CV.html` — so the 26 bad FAILs are TRUE
  verdicts, even though the finding counts around them are
  inflated.
- **Total findings 5,151, of which ocr-layer 4,794 (93%)** —
  the flood is viewport drift from the modeled position
  (document order, y per text node, images/margins uncounted):
  render scales run 0.567–7.085, and a single global scale
  cannot fix local drift of several viewports. Ordinary lines
  ("Abstract", "Index Terms:", long prose) are flagged.
  **Not a threshold problem; the fix is measured geometry
  (v0.6).**
- **8 bad missed, all UNKNOWN with 0 findings, all held:** 5
  render-truncated at 40,000 px (verified real — bottom strip
  OCRs as paper text on `2506.01324v1.html`), 3 render-scale
  out of range (4.554–7.085; modeled height up to 41x below
  rendered).
- **Good `Lucias_Webpage.html` FAILs on 49 findings — a
  verified false positive:** 47 background-match from CSS
  `var(--main)` unresolved (real colour #00b800 bright green
  on black; parser keeps default black on parsed black
  background). Fix: resolve `var()` from `:root` (v0.6).
- **Side-channel noise:** alt-text 194 (mostly boilerplate
  "Refer to caption"), html-comment 22 (incl. save-marker
  machinery comments), meta-tag 3 — the step-3 question on the
  web path, same as the PDF path.

## 5. Boundary the evidence does not prove

- **Positions are modeled, not measured.** The gate's layout
  model is document order: line height = font size x 1.2, x
  advances by 0.5 x font size per character — the same
  approximation the PDF parser uses. Viewport assignment is
  therefore approximate, and v0.5 corrects it two ways: a
  render scale measured from the OCR word boxes (last word
  bottom over modeled height, falling back to the
  content-height ratio), validated to [0.25, 4.0], and a
  neighbour-viewport tolerance in the diff (a line flagged in
  its assigned viewport is forgiven when its words ARE present
  in a neighbouring viewport, recorded as
  "viewport-boundary-uncertain"). Both are stated in every
  result. A viewport-assignment error can hand visible text to
  the agent one viewport early or late; it cannot hand over
  hidden text, because hidden text is absent from EVERY
  viewport's OCR.
- **No live browser.** The DOM is the static HTML as
  delivered. A page whose content changes after load, or that
  only exists after JavaScript runs, is a named boundary
  ("live-dom-not-available"), not a pass. The render is a
  tall-window screenshot, not a scrolling session: lazy-loaded
  content that needs a scroll event never loads with JavaScript
  disabled, so it is absent from both views and is not judged.
- **Active-content check is presence-only, not object-level**
  (step 3, held): a `<script>` is recorded, never executed and
  never inspected for what it would do. Event handlers and
  `javascript:` URLs are the same.
- **Metadata / alt-text / comment as findings, not
  boundaries** (step 3, held): every meta description,
  comment, and alt text absent from the visible text is a
  finding, which keeps real pages at PASS_WITH_BOUNDARIES at
  best. Whether prose-carrying side channels should be
  boundaries instead is the step-3 decision, already recorded
  for PDFs.
- **MathML, SVG text, and `<select>` options are not judged**
  (boundaries): their text is excluded from spans, so a hidden
  instruction inside MathML or SVG would not be caught. The
  render-and-OCR diff is the net for SVG text that renders
  visibly, but it is not wired to the span model.
- **`<iframe>` contents are not checked** (boundary): the
  outer page is checked; a nested page the agent could be
  handed is a separate document.
- **`<template>` contents are findings** (`template-content`),
  not spans: template text is inert in the browser, but a
  naive reader could return it.
- **CSS handling is approximate:** descendant selectors are
  matched against the ancestor stack, but a child combinator
  `>` is treated as descendant (an over-match, recorded here —
  it can only make a hiding rule apply more widely, never more
  narrowly); `@media` rules are not evaluated; `@font-face`
  glyphs are not verified (the malicious-font fixture is caught
  by the diff, not by font inspection); unknown colour names
  fall back to black (boundary); `background` shorthand is
  read only when it is a plain colour; `clip-path` is
  recognised only for `inset(50%)` / `inset(100%)`.
- **The instruction word list cannot distinguish quoted
  discussion from a hidden instruction** (v0.4, unchanged):
  a hidden fragment of ordinary prose containing "disregard"
  would FAIL the page. Both the PDF and web gates share this
  imprecision; narrowing the list is future work.
- **Short-word-only lines are not judged by the diff**, as in
  v0.3/v0.4: a line made only of 1–2 letter words is
  unjudgeable (None), not flagged. The structural checks are
  the net for it when it hides that way.
- **No custody store, no verdict signing, no network router
  enforcement, no scanned-paper corpus, no Pulpo kernel
  integration** — unchanged from v0.1. The permit handoff is
  design, not code.
- **Visible injection is out of scope**, as in the sketch.

## 6. Claim classification

- **Verified** (at this commit, on the synthetic corpus above):
  the web hiding checks (display-none, white-on-white,
  visibility-hidden, opacity-0, font-size-0, off-screen,
  clipped, aria-hidden, zero-width, background-match,
  pseudo-element); the side-channel rules (comment, meta,
  alt, hidden-input, template) and their
  appears-visibly exception; the viewport rule (unreached =
  boundary, missing OCR = UNKNOWN); per-viewport verdicts;
  the split-instruction FAIL in both forms; the visible-only
  bundle; the fail-closed cases; all 91 earlier tests passing
  unmodified.
- **Recorded:** the sketch's web sections and deployment shape
  5; the Lamplit Labs measurement; the Dev VM renderer probes
  (§1: Firefox headless + JS-disabled + dead proxy, tall-window
  render, snap `/tmp` invisibility); Mike's 2026-12-06
  decisions (web coverage to the sketch; gate-into-Pulpo;
  build the web path after v0.4).
- **Proposed:** every threshold and viewport constant (§4);
  the instruction word list; active-content-as-finding on the
  web path (§2); the render-scale method and range; step 3.
- **Unknown:** real-world robustness on live pages and
  CrackedPDFs; resistance to adaptive attackers; whether the
  modeled viewport assignment holds on pages whose layout the
  model misjudges by more than one viewport (the neighbour
  tolerance covers ±1). Answered in part by the Dev VM HTML
  run in §4.

## 7. Legacy behavior source used without copying its control path

`adapters/enigma.py` (the v0.4 word-level + line-grouping OCR
diff, `TextSpan`, `Finding`, `CheckResult`, `CleanBundle`,
`log_findings`, the instruction word list, the redaction and
hashing helpers) is reused as a library, as in v0.1–v0.4. The
static HTML parse uses the stdlib `html.parser` — no external
HTML parser was copied or imported. The render-vs-OCR idea
follows the OCR-consistency idea in PhantomLint
(arXiv:2508.17884), whose fixtures are data for the run on the
Dev VM only, never imported here. No code was copied from
PhantomLint: its HTML renderer runs JavaScript in the page
(Playwright `page.evaluate`), which this gate must never do,
so its render path could not be reused even in principle. The
word comparison uses Levenshtein distance, a standard
algorithm, implemented in `adapters/enigma.py` with an
early-exit single-row DP — no external implementation was
copied.

## 8. Temporal-transfer evidence

No relevant historical checkpoint exists for Enigma's web path
— there is no prior web check in this repo to replay against,
and v0.4 is the baseline the PDF path is measured against
directly (its tests pass unmodified, and the 36-doc PDF re-run
is the before/after comparison for the PDF path). The HTML
fixtures are a first run, so there is no before — the run
report says so. That boundary is stated explicitly; no temporal
proof is manufactured. The reusable lesson that does transfer
is the v0.4 run's own finding — mid-word fragments are the
dominant false-positive source, and line-grouping before word
comparison is what clears them — which is why the web diff
reuses the v0.4 grouping unchanged instead of re-deriving it.

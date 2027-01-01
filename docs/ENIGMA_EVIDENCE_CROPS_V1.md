# Enigma evidence crops v1.0 — showing the auditor where the injection is

Date: 2026-12-06. Crop format `enigma-evidence-crop` 1.0.0, module
`adapters/enigma_crops.py`. This is NOT a gate version bump: the gate
stays v0.9 (PDF parser 0.3.0, web 0.9). The v0.9 report already names
v0.10 as Form XObject descent, a separate unapproved build — this
build is versioned separately so the two do not collide. No push, no
PR, no message to Austin/Iron.

## 1. Invariant / failure addressed

A finding that says "white-on-white, page 7, x=72, y=650" is a
receipt a person can check, but it is not something a person can
*see*. An auditor who has to explain to someone else why a document
was held needs to point at the place, not just quote the coordinates.
The failure this build addresses: the gate's evidence was text-only
— coordinates, a technique name, a redacted excerpt — and a person
could not verify with their own eyes that the hidden text was really
there, where the gate said it was, and that small.

The sketch section "Evidence crops — showing the auditor where the
injection is" (2026-12-06) is the design authority. It names two
jobs for the crop: (1) show the auditor where the injection is,
circled and magnified, with a reveal layer showing what the machine
would have read; (2) be a visual record of the cause — the micro
text sitting in the white space, and, where a document is handwritten
or typed, the strokes, spacing, typeface and rendering quirks as
provenance a text extraction cannot carry.

## 2. Authority gained / narrowed / unchanged

Unchanged. The crop module never issues a permit, never changes a
verdict, never writes to canonical state. It reads a rendered image
and a finding and returns bytes + a sidecar dict. Crop generation is
evidence production, not a governance decision. The only gate change
is additive metadata on `Finding` (see §4c) and an optional
`crops` argument on `log_findings` (see §4d) — neither changes any
verdict, finding count, or bundle.

## 3. Canonical state mutations

None. No new ledger, router, executor, memory system, audit source,
or authority plane. The finding log (`DurableJournal`) gains one
optional field per finding record (`crop_sha256`, None when a
finding has no crop) — an append to the existing evidence journal,
not a new store. The custody store is not built in this step; the
hook point is a named event (see §4e).

## 4. What changed

### 4a. Crop module (`adapters/enigma_crops.py`, new, 1.0.0)

- `parse_position`: "x=72.0,y=700.0" → (72.0, 700.0); "document",
  "metadata", "viewport-N", "" → None, so the caller records a
  boundary instead of guessing a crop location.
- `magnification_for`: `clamp(ceil(10 / text_height_px), 4, 8)`.
  The legibility rule (PROPOSED): the magnified text height in the
  crop must be at least 10 px. A 1 pt glyph at 200 dpi is 2.78 px,
  so 4x gives 11.1 px; a 0.5 pt glyph is 1.39 px, so 8x gives
  11.1 px. A glyph under ~0.45 pt at 200 dpi hits the 8x cap below
  10 px — the reveal strip then carries the legible reading. A
  non-positive height (no font size recorded) falls back to 4x and
  the sidecar records `magnification_defaulted_no_font_size: true`.
- `pdf_point_to_pixel`: PDF user space (origin bottom-left, y up)
  to render pixels (origin top-left, y down): the y axis flips.
  Pinned by test: (72, 700) pt on a 792 pt page at 200 dpi →
  (200.0, 255.6) px.
- `make_crop(image, *, centre_px, text_height_px, redacted_excerpt)`:
  cuts a window centred on the finding, sized 480/mag × 360/mag
  source pixels, clamped into the image bounds; resizes to a fixed
  480×360 with NEAREST (a smoothing filter would invent pixels
  between the rendered ones — the crop is evidence); draws a red
  circle at the finding's position (radius 0.6× the magnified glyph
  height, minimum 12 px — the ring says "here", it does not pretend
  to ring the whole line, whose width the module does not know);
  appends a 72 px reveal strip: "REVEAL — what the machine read:"
  plus the redacted excerpt in red, plus "ANNOTATED EVIDENCE — not
  the original render". The source image is only read, never
  modified. Raises ValueError when the centre lies outside the
  image — no crop at a guessed position, ever.
- `build_sidecar` / `write_crop`: the sidecar carries format name
  and version, label "annotated-evidence", technique, page/viewport,
  position and `position_source` (see §4f), circle centre/radius in
  crop pixels, magnification, magnified text height, crop window,
  redacted excerpt, original + rendered-image hashes, the rendered
  image's file name, `unannotated_original_kept: true`, verdict,
  checks run, font size + unit, the custody hook event name, and a
  note stating the circle and reveal were added by Enigma.
  `write_crop` computes the crop hash from the PNG bytes and inserts
  it into the sidecar before writing, so the sidecar always matches
  the file on disk.

### 4b. Finding-log linkage (`adapters/enigma.py`, `log_findings`)

`log_findings(result, journal, *, source, crops=None)` accepts an
optional map from finding index to crop SHA-256. Each finding's
record gains `crop_sha256` (None when the finding has no crop — a
missing crop is a gap in the evidence, stated, not smoothed over).
Without `crops` the behaviour is identical to v0.9.

### 4c. Finding carries font size (`adapters/enigma.py`, `adapters/enigma_web.py`)

`Finding` gains two additive fields with defaults, so no existing
construction breaks: `font_size: float = 0.0` and
`font_size_unit: str = ""`. `_finding_for_span` and
`_finding_for_line` (PDF) populate them from the span (pt);
`_finding_for_web_span` and `_finding_for_web_line` (web) populate
them from the span (px — a web span's font size is already pixels).
Findings with no drawn text (active-content, metadata) record 0.0
and "" — the crop module then falls back to 4x. No verdict, finding
count, bundle, or threshold changes. The gate version is NOT bumped.

### 4d. Custody hook (design, not a store)

Opening the full hidden text behind a crop is a logged custody
event. The event name is `enigma.crop.full_text_opened`
(`CUSTODY_EVENT_CROP_FULL_TEXT_OPENED`), pinned by test so the
custody store, when built, has one name to listen for. No store is
built in this step.

### 4e. What this build does NOT do

- No Form XObject descent — that is v0.10, a separate unapproved
  build. Cover-letter is still missed by the gate (v0.9 report).
- No custody store, no verdict signing, no threshold or verdict-rule
  change, no parser change, no OCR-diff change, no geometry change.
- The web path is untouched except for the additive `font_size`
  fields on its findings (§4c). Web circles are placed from the
  finding's modeled position × render scale (see §4f), not from a
  matched OCR word box.
- A crop shows what the mark looks like, not who made it.
  Authorship is a separate judgment; the crop preserves the
  evidence, it does not decide the cause.

### 4f. Position sources, stated honestly

- PDF: `pdf-points` — the parser's position from the content
  stream, in PDF user space, flipped to render pixels. This is the
  finding's measured position; the circle lands on it.
- Web: `web-gate-scaled-position` — the finding's position exactly
  as the gate recorded it. The gate already scales modeled y by
  the render scale when it builds its spans (`y=span.y*scale`,
  viewport from scaled y), so the finding's y is already in render
  coordinates and finding.page is already the scaled viewport; the
  runner uses them as recorded and never scales again. The x stays
  modeled — the gate does not scale x — so a web circle's x is the
  modeled line start, which can be off where the model misplaces
  it (long unbroken spans accumulate modeled x past the viewport
  edge; those findings get no crop and a named boundary instead of
  a guessed one). A circle is never placed from a matched OCR word
  box: ocr-layer findings, by definition, matched no rendered
  line, so there is no measured box to use. A future build can pin
  web circles to measured geometry only by recording candidate
  match information on the finding; that is a gate change and was
  not folded into this build.
- CORRECTION found by the VM smoke spot-checks (2026-12-06): the
  first version of the web runner multiplied the finding's
  position by the render scale a second time. The gate had already
  scaled y, so the second scaling put circles 2+ viewports off and
  pushed 10/12 findings on one doc (scale 3.346) outside the
  render entirely. Fixed in the runner before the full run: no
  second scaling; viewport and local y come from the finding as
  recorded. The smoke run's web crops were cut with the double
  scaling and are discarded, not reported as evidence.
- SECOND CORRECTION, same file, found by the full web run
  (2026-12-06): the "no second scaling" rule is only half true.
  The gate's two finding constructors carry DIFFERENT y's:
  `_finding_for_web_line` (ocr-layer) records y from the grouped
  spans, which the gate built with `y=span.y*scale` — already
  scaled, page already the scaled viewport. But
  `_finding_for_web_span` (structural: white-on-white,
  visibility-hidden, ...) records the raw modeled `(span.x,
  span.y)` while its page is the SCALED viewport. Using
  finding.page with the raw y misplaced all 18 structural crops
  the first full web run generated and pushed 40 structural
  findings outside the render (Kilian's white-on-white: page 6,
  y=1934.4 — local y negative). The runner now applies the rule
  per technique: ocr-layer uses the gate's scaled y and
  finding.page (`web-gate-scaled-position`); structural findings
  scale the modeled y by the full-precision render scale and take
  the viewport from the scaled y
  (`web-modeled-y-times-render-scale`, exact scale recorded in the
  sidecar so an auditor can reproduce the placement). The first
  full web run's crops are discarded as evidence and the web run
  was repeated with the corrected runner. The spot-check that
  passed the first run only verified internal consistency (it
  recomputed from the same inconsistent pair) — the corrected
  spot-check applies the same per-technique rule independently,
  and one structural crop was also checked by eye against its
  viewport slice.
- RUNNER DEFECT found by the full PDF run (2026-12-06, fixed in
  the runner only — no gate code touched):
  `DurableJournal.append()` re-reads and re-verifies the whole
  journal on every append (`core/journal.py`: `records =
  self.read(verify=True)`), so logging N findings costs O(N²).
  The crops full run stalled on EricBrownResume (10,683 findings)
  after ~30k records were already logged: each append re-read ~9
  MB of journal, ~145 GB read in total before the run was killed,
  the runner burning a full core in pure Python with no child
  process and no file open. The fix is a `BatchedJournal` in both
  runners (VM-only): it computes the same hash chain in memory —
  same record format, same sha256 over the same canonical JSON —
  and flushes once per document. Proved on the VM before the
  re-run: seeding 30,000 records 0.27 s, appending 10,683 more on
  top 0.10 s, full-chain verification of 40,683 records with the
  real `DurableJournal.read(verify=True)` 0.30 s, first-record hash
  identical to `DurableJournal.append`'s formula. The only
  difference is fsync granularity (once per document, not once per
  record); the chain and the bytes do not differ. The upstream fix
  — caching the journal head inside `DurableJournal.append` itself
  — is NOT done here; it is a repo change to the shared journal
  and belongs to a separate step with its own tests. The first
  (stalled) full run's partial results (62 rows) were discarded
  with the out dir; the re-run starts fresh.

### 4g. Versions

- Crop format: `enigma-evidence-crop` 1.0.0 (`CROP_FORMAT_NAME` /
  `CROP_FORMAT_VERSION` in `adapters/enigma_crops.py`).
- Gate: unchanged v0.9 (PDF parser 0.3.0, web 0.9).
- This module needs PIL (Pillow), which the runner environment has
  (10.2.0 verified on this host and on the Dev VM, 2026-12-06). The
  gate itself stays stdlib-only; only the evidence-crop step uses
  PIL.

## 5. Evidence

Tests: `tests/test_enigma_evidence_crops.py`, 21 tests, all passing
on this host (full Enigma suite 227 OK: 206 v0.9 + 21 new; full repo
suite 1,165 OK, skipped=15). Acceptance criteria from the build
brief, each pinned:

- (a) A white-on-white finding produces a crop whose circle lands
  on the finding's measured position: synthetic letter page at
  200 dpi, mark at the finding's pixel position, circle centre
  computed from the position — red outline pixels found on the
  ring, the black mark surviving magnification at the centre, output
  the fixed 480×432 evidence size.
- (b) A tiny-1pt finding's crop is magnified enough to be legible:
  0.5 pt at 200 dpi (1.39 px) → 8x, magnified height 11.1 px ≥ the
  10 px rule; 1 pt (2.78 px) → 4x, 11.1 px ≥ 10.
- (c) The sidecar hashes match: original and rendered-image hashes
  recomputed and compared; `write_crop` inserts the crop hash from
  the PNG bytes and the written JSON matches the file on disk.
- (d) The unannotated original is unchanged: source image bytes
  hash-identical before and after `make_crop` + `write_crop`, and
  the crop is written to a different path from the source.
- (e) A finding with no measurable position produces NO crop and a
  named boundary: `parse_position` returns None for "document",
  "metadata", "viewport-3", ""; `make_crop` raises ValueError for a
  centre outside the render.
- (f) The reveal never carries the full payload: a 200-char hidden
  string yields a sidecar whose excerpt is the 16-char redacted
  form (≤17 chars with ellipsis); the full string appears nowhere
  in the sidecar JSON.
- Also pinned: the y-axis flip (PDF bottom-origin → render
  top-origin), the magnification table (1 pt→4x, 0.5 pt→8x,
  12 pt→4x, 2 px→5x, no font size→4x), the finding carrying its
  font size through the real gate (synthetic 1 pt PDF → finding
  `font_size` 1.0, unit "pt"), the crop hash joining the finding
  log record (`log_findings(..., crops={0: ...})` → record carries
  it; without crops → None, not a fake hash), and the custody hook
  event name.

VM re-run evidence is in the run report (see §5 of that report):
`enigma-evidence-crops-2026-12-06.md`.

## 6. Boundary the evidence does not prove

- The synthetic tests prove the crop machinery (geometry, circle,
  reveal, hashes, no-mutation, no-guess). They do not prove the
  circle lands on the mark on real documents — that is the VM
  re-run's spot-checks (3 crops, circle centre vs the finding's
  recorded position, plus red-pixel checks on the ring).
- Web circles are modeled, not measured (see §4f). The VM re-run
  measures how far off they sit on real pages; a circle that misses
  its mark on a real page is reported, not hidden.
- A crop is evidence of what the render showed at check time. It
  does not prove the document has not changed since, and for a
  website it is only as good as the viewport render — a page that
  changes after the check needs a fresh crop, same as a fresh check.
- The reveal strip shows the redacted excerpt. It does not prove
  what the full hidden text said — that stays under custody, and
  opening it is a logged event the store does not yet implement.
- The crop does not prove authorship. Handwriting or typing in a
  crop is provenance a text extraction cannot carry; saying a
  particular person wrote or typed it is a separate judgment.

## 7. Claim classification

- Verified: the magnification rule and legibility numbers (unit
  tests with exact pixel arithmetic); the y-flip; the circle landing
  on the recorded position in the synthetic tests; the sidecar
  hashes matching recomputed hashes; the source image byte-identical
  after crop generation; no crop without a measurable position;
  the reveal carrying at most the redacted excerpt; the finding
  carrying its font size through the real gate; the crop hash
  joining the finding log record.
- Recorded: test counts (21 new, 227 Enigma, 1,165 full suite),
  PIL 10.2.0 on both hosts, the VM re-run numbers in the run report.
- Proposed: the 4–8x range, the 10 px legibility rule, the fixed
  480×360 + 72 px output size, the circle radius rule (0.6× the
  magnified glyph height, minimum 12 px), the crop format 1.0.0.
- Unknown: everything in §6, plus the VM re-run's findings before
  it lands (crop counts, no-position boundaries, spot-checks).

## 8. Legacy behaviour source used without copying its control path

None. The crop module is new code; it reuses only the finding
record shape (`Finding`, `log_findings`) and the redaction rule
(`_redact`, 16 chars) from the gate it evidences.

## 9. Temporal transfer

No relevant historical checkpoint exists for this build: evidence
crops are a new surface with no prior implementation in this
repository (or in the PhantomLint/CrackedPDFs detectors, which
produce verdicts, not auditor crops). This is stated explicitly
rather than manufacturing a temporal proof. The design source is
the sketch section written 2026-12-06, not a historical commit.

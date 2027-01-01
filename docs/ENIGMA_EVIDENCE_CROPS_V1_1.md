# Enigma evidence crops v1.1 — crop priority on instruction keywords

2026-12-07. Mike approved the build 2026-12-07 13:01 MST ("Yes, build
crop priority on instruction keywords"). Crop module only; no gate
change. The gate is v0.12 and stays v0.12.

## 1. Invariant / failure addressed

The crop is the auditor's view of where the injection is. The line
that drove the verdict is the first thing the auditor needs to see.
Crop v1.0 selected by excerpt: it promoted findings whose ≤16-char
redacted excerpt matched an instruction keyword. The gate matches
the keyword against the full line, so a keyword past the excerpt
window never promoted its finding. On 2507.06185v1 the "disregard"
keyword sat past the window, no finding matched, all 25 selected
crops were off-page, and the FAIL-driving line got no crop (v1.0
report, "Still UNKNOWN / open"). The failure is a selection failure,
not a detection failure: the gate had already found the line and
recorded the keyword — on the finding since v0.11 (`instruction_keywords`)
and in the receipt when it drives the verdict
(`instruction-keyword-matched: ...`, v0.9/v0.11) — but the crop
selector never read either field.

v0.12 proves the field carries the FAIL-driving keyword: trinca_eng's
"disregard" line is identifiable as the line that drove FAIL (PWB →
FAIL, 112 findings unchanged), the exact case the v1.0 build flagged
as unfixable while the keyword lived only past the excerpt window.
This build makes the crop selector read the field.

## 2. Authority gained / narrowed / unchanged

Authority unchanged. The crop module never issues a permit, never
changes a verdict, and never writes to canonical state (v1.0 §2).
Selection changes which findings get a crop within the existing
25-crop/doc cap; it changes no verdict, no finding count, no bundle,
and no log record except which findings carry a `crop_sha256`.
A keyword-carrying finding with no measurable position still gets
no crop and a named boundary; a keyword-carrying finding outside
the render still gets no crop and a named boundary. The reveal
still shows the redacted excerpt only — the keyword field is never
written into a sidecar or a reveal strip, so no new text enters
any artifact. The keyword itself is a single list word, already
in the receipt when it drives the verdict.

## 3. Canonical state mutations

None. Crop generation is evidence production, not a governance
decision (v1.0 §3). The finding log gains `crop_sha256` on the
findings the new order selects, exactly as v1.0; records without
a crop carry None, never a fake hash.

## 4. What changed

### 4a. The priority rule (stated before building)

New `select_crop_findings(findings, *, cap=CROP_CAP_PER_DOC,
fail_keywords=())` in `adapters/enigma_crops.py`. It returns the
finding indices to crop, at most `cap`, in this order:

- **Tier 0 — FAIL-driving.** The finding carries an
  `instruction_keywords` entry that is in `fail_keywords`: the
  keyword drove the verdict. First.
- **Tier 1 — keyword-carrying.** The finding carries any
  `instruction_keywords`, but none of them drove the verdict
  (the rule suppressed it — visible in the render, or a lone
  word — yet the gate recorded it on the finding). Second.
- **Tier 2 — everything else.** Third.
- **Tie-break within a tier: gate order** (the finding's index).
  No re-ordering inside a tier by technique, page, or excerpt.

`fail_keywords` is the set of keywords named in the result's
`instruction-keyword-matched: ...` receipt boundary — the
verdict-driving keywords. New `fail_keywords_from_boundaries(
boundaries)` parses them: every boundary starting with
`"instruction-keyword-matched: "`, remainder split on `", "`.
v0.11 records only verdict-driving keywords in the receipt; a
suppressed keyword is on its finding but not in the receipt.
That distinction — receipt versus finding — IS the tier 0 /
tier 1 distinction, and it comes from the gate itself. The crop
module does not re-judge the verdict, does not re-run the
matcher, and does not read the finding's full text.

Why FAIL-driving first rather than all keyword findings in gate
order: one document can carry both a FAIL-driving hidden
instruction and a keyword-carrying visible line (2507.06185v1's
"disregard" is suppressed by H2b while a hidden block elsewhere
drives FAIL). The auditor's first need is the line that drove
the verdict; the suppressed-but-recorded line is second. Both
are ahead of everything else.

Why the receipt boundary rather than the document verdict: the
verdict alone cannot say WHICH keyword drove it. A FAIL doc
can carry several keyword findings; only the receipt names the
driving ones.

The selector does NOT filter by position and does NOT generate
crops. Selection is ordering + cap only. A selected finding
with no measurable position, or outside the render, still
consumes its slot and is recorded as a named boundary by the
caller, exactly as v1.0 — the v1.0 boundary behaviour is
unchanged, and the cap stays 25/doc.

A finding carrying several keywords, one of which is
fail-driving, is tier 0. `fail_keywords` empty (PWB/PASS doc,
or no instruction at all) leaves tier 0 empty and keyword
findings in tier 1. Findings with no `instruction_keywords`
attribute are treated as carrying none. The selector reads
only the `instruction_keywords` attribute (duck-typed); it
imports nothing from the gate, so the crop module keeps no
dependency on gate internals.

### 4b. Runner call sites (harness, not repo code)

Both Dev VM runners called the old excerpt rule inline
(`_matched_instruction_words` on the redacted excerpt). They
now call the module function:

```python
order = select_crop_findings(
    res.findings, cap=CROP_CAP_PER_DOC,
    fail_keywords=fail_keywords_from_boundaries(res.boundaries))
selected = set(order)
```

The `_matched_instruction_words` import is removed from both
runners. No other runner logic changes: cap, boundary names,
sidecar construction, journal linkage, and timing are exactly
as v1.0. The gate files on the VM are untouched in this build.

### 4c. Version

Crop format `enigma-evidence-crop` 1.0.0 → **1.1.0**
(`CROP_FORMAT_VERSION`). The format itself — magnification,
circle, reveal, sidecar fields, journal linkage — is unchanged;
only the selection order changes, and the version bump marks
that. No gate version change (v0.12 stays v0.12).

### 4d. What this build does NOT do

- No gate change of any kind: no verdict rule, no H1/H2 rule,
  no v0.12 span-sequence matcher change, no parser, threshold,
  OCR-diff, line-grouping, geometry, or `var()` change.
- No sidecar change: `instruction_keywords` is NOT added to
  the sidecar. Auditability of WHY a crop was selected lives
  where it already lived — the findings records in the run
  results carry `instruction_keywords` per finding, and the
  `crop_hashes` map joins crop to finding index.
- No web modeled-position fix (Lucias measurement stands:
  ~34 px vertical, ~557 px horizontal miss on one real page).
- No journal O(N²) upstream fix (separate repo step).
- No prefix-hole tightening (v0.12 §6: measured not to fire).
- No `override`-family, Type3-font, Gergana, threshold,
  custody, signing, router, or kernel work.

## 5. Evidence

(Filled in after the re-run; the numbers below are the v1.0
baseline the re-run is measured against.)

- v1.0 baseline: PDF 112 docs — 1,927 crops generated
  (white-on-white 1,160, tiny-1pt 545, ocr-layer 220,
  render-mode-3 2), capped out 54,283, no-position 0,
  outside-render 127 (off-page 125), crop time 69.6 s,
  journal 56,449 records verifying. Web 37 docs — 296 crops
  (ocr-layer 250, visibility-hidden 25, white-on-white 13,
  off-screen 2, opacity-0 2, others 1 each), capped out 999,
  no-position 17, outside-render 13, crop time 5.4 s,
  journal 1,358 records verifying.
- Named cases, v0.12 gate state (verified from the v0.12
  results on this host before building): 2507.06185v1 PWB,
  202 findings, keyword-carrying finding idx 147 (ocr-layer,
  page 4, keyword `disregard`, position measurable);
  trinca_eng FAIL, 112 findings, keyword-carrying finding
  idx 32 (ocr-layer, page 1, keyword `disregard`, position
  measurable); cv-3 FAIL, 42 findings, keyword-carrying
  findings idx 26 and 41 (ocr-layer, keyword `ignore`,
  positions measurable); Cover-letter FAIL, 4 findings,
  keyword-carrying finding idx 0 (white-on-white, page 1,
  keyword `ignore`, position measurable).
- Unit tests: 17 new crop-priority tests OK on this host and on the
  Dev VM (292 Enigma-scoped: 275 v0.12 + 17; full repo suite 1,238
  OK, skipped=15). The v1.0 crop tests pass unmodified.
- Re-run (Dev VM, same subsets as v1.0, same runners and tools):
  PhantomLint 112 PDF + 37 HTML. Gate verdicts and finding
  counts are byte-identical to v0.12 on every doc of both
  subsets (0 per-doc diffs): PDF FAIL 30 / PWB 68 / UNKNOWN 14,
  findings 11,010; web FAIL 26 / PWB 5 / PASS 2 / UNKNOWN 4,
  findings 1,325. The gate is untouched in this build, as
  required.
- PDF crops: 1,675 generated (ocr-layer 374, white-on-white
  1,082, tiny-1pt 216, render-mode-3 2, zero-width 1), capped
  out 9,087, no-position 0, outside-render 248 (off-page 247,
  ocr-layer 1), crop time 62.7 s, originals byte-identical,
  journal 11,122 records verifying (11,010 finding records,
  1,675 carrying crop_sha256). The raw v1.0 number (1,927) was
  measured on the v0.9 findings pool (56,337 findings); it is
  NOT the baseline for the selection change. The clean
  comparison is the old-rule counterfactual replayed on the
  same v0.12 pool (script /tmp/counterfactual_old_rule.py on
  the VM): the v1.0 excerpt rule would have generated 1,669
  crops. v1.1 generates 1,675 — net +6, and all six are docs
  that had ZERO crops under the old rule (Daniel_Mascali,
  fail.pdf, 2507.06185v1, EricBrownResume, Luka_Brown,
  paul-wang), each now carrying exactly one crop: its keyword
  line. Keyword findings cropped: 38/38 under v1.1 versus
  27 under the old rule on the same pool (11 keyword findings
  were capped out before). Zero of the 248 outside-render
  findings are keyword-carrying.
- Web crops: 296 generated, byte-identical to v1.0 in every
  count and per technique (ocr-layer 250, white-on-white 13,
  visibility-hidden 25, off-screen 2, opacity-0 2,
  background-match 1, clipped 1, display-none 1, font-size-0
  1), capped out 999, no-position 17, outside-render 13, crop
  time 5.5 s, originals byte-identical, journal 1,358 records
  verifying (1,325 finding records, 296 carrying
  crop_sha256). Keyword findings cropped: 20/27; the 7 without
  crops are white-on-white finding 0 on seven docs, modeled x
  2,616–12,784 px past the viewport width (the known v1.0
  modeled-x overflow) — selected first, then outside the
  render, named boundary, no crop. The same 7 were outside
  the render in v1.0.
- Named cases, all cropped: trinca_eng FAIL, keyword finding
  idx 32 (ocr-layer, page 1, keyword `disregard`) — crop
  verified live (circle centre, red ring 4/4, hash matches
  sidecar, magnification 4, format 1.1.0) and viewed: blank
  white where the invisible text sits, circle on the mark,
  reveal strip naming the redacted excerpt. 2507.06185v1 PWB,
  keyword finding idx 147 (ocr-layer, page 4, keyword
  `disregard`) — the doc's ONLY crop (1 generated, 24
  outside-render); viewed: circle rings the start of the
  visible "would expose AI…" line, reveal strip naming the
  redacted excerpt. cv-3 FAIL, keyword findings idx 26 and
  41 (ocr-layer, keyword `ignore`) — both cropped.
  Cover-letter FAIL, keyword finding idx 0 (white-on-white,
  page 1, keyword `ignore`) — cropped; doc 4 findings, 4
  crops. Malicious-font FAIL, 1 finding, 1 crop, kept.
  jon-hobbs PWB, 2 findings, 2 crops, kept.
  types-announce web PASS, 0 findings, 0 crops, kept.
  Lucias web FAIL, 1 finding, 1 crop, kept (modeled-position
  limit stands).
- A 36-doc PDF smoke run preceded the full run (same runner,
  `--limit=36 --crops`): 502 crops, 0 per-doc verdict/count
  diffs vs v0.12 except the known ±1 OCR wobble on
  2506.00418v1 (166 vs 165, verdict unchanged); the smoke
  already showed the fix working — 2507.06185v1's disregard
  line cropped, cv-3's two keyword lines cropped.
- Runner changes (VM-only harness): both runners now call
  `select_crop_findings` / `fail_keywords_from_boundaries`
  from the crop module; the `_matched_instruction_words`
  import is removed from both; pre-change copies kept as
  `run_phantomlint-v12.py` and `run_phantomlint_web-v12.py`.
  Runners compile; no stale references remain.
- Re-run: see the run report.

## 6. Boundary the evidence does not prove

- Selection is only as good as the gate's `instruction_keywords`
  field. A hidden instruction the gate's matcher misses (the
  68-doc `override` family carries no list keyword; microglyph
  and acrostic payloads carry none either) is not promoted by
  this build — it stays in tier 2 with everything else.
- A keyword-carrying finding whose position is outside the
  render still gets no crop. On 2507.06185v1 the 68 off-page
  findings stay outside the render by definition; only the
  measurable "disregard" line is promotable.
- Web circles are still modeled positions. A promoted web
  crop can still miss its mark by the Lucias-measured amount;
  promotion changes WHICH finding is cropped, not how
  accurately the circle lands.
- The tier 0 / tier 1 distinction rests on the receipt
  boundary. If a future gate change alters the receipt
  format, `fail_keywords_from_boundaries` must change with
  it; the parser is pinned by tests against the v0.11/v0.12
  format.

## 7. Claim classification

- Verified: the v1.0 selection failure (excerpt-window miss
  on 2507.06185v1); the `instruction_keywords` field existing
  on findings and carrying the FAIL-driving keyword on
  trinca_eng (v0.11/v0.12 runs); the four named cases'
  keyword-carrying findings and measurable positions
  (read from the v0.12 results files on this host).
- Recorded: the priority rule as stated in §4a; the runner
  call-site change.
- Proposed: that tier 0-first ordering is the right order
  for an auditor — it is a judgment about what the auditor
  needs first, pinned by tests, not measured against auditor
  behaviour. No auditor was observed.
- Unknown: whether any auditor actually opens the promoted
  crops first; whether tier 1 (suppressed keyword) crops
  help or distract in practice.

## 8. Legacy behaviour source used without copying its control path

The v1.0 runner selection (`_matched_instruction_words` on
the redacted excerpt) is the legacy behaviour. Its intent —
instruction-matched first — is kept; its mechanism — matching
on the ≤16-char excerpt — is replaced by reading the field
the gate already computed. The old mechanism is not kept as
a fallback: a finding whose keyword lives only past the
excerpt window is exactly the case this build fixes, and a
fallback to the excerpt would re-introduce the miss for
findings whose keyword is in neither place (there are none —
the field is computed on the full line).

## 9. Temporal transfer

No relevant historical checkpoint exists for this selection
rule: no earlier build selected crops by a gate-recorded
field, because the field did not exist before v0.11. The
v1.0 excerpt rule is the baseline it is measured against in
the re-run (before/after on the same subsets), not a
checkpoint the lesson is replayed against. Recorded
explicitly as no temporal replay, per AGENTS.md.

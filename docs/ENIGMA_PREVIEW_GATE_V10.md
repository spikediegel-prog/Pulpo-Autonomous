# Enigma Preview gate v0.10 — Form XObject descent (`Do`)

Change record per `AGENTS.md` (required change record). Approved by Mike
2026-12-06 21:57 MST ("Yes, build v0.10 Form XObject descent"), queued
behind the evidence-crop build; started 2026-12-07 00:01 MST after the
crop build landed. Scope is Form XObject descent ONLY, each with its
own tests and re-run (PhantomLint 112 PDF run AND CrackedPDFs test
split 2,919 docs). Thresholds (10 MiB / 50 pages), verdict rules, OCR
diff, line-grouping, measured geometry, var() resolution, and the
evidence-crop code are UNCHANGED in this build.

## 1. Invariant / failure addressed

Cover-letter-Alexandro-Tellez.pdf still PASSes with 0 findings at
v0.9 — a real bad document the gate calls clean. Mechanism Verified
by probe on the Dev VM (`probe_v09j.py` / `probe_v09m.py`, v0.9, and
`probe_v10a.py`, this build): its spans decode correctly through the
CMap (66 spans, 2,092 chars, 31 lines — every grouped line's OCR
missing share 0.0 except one at 0.286), but the hidden block is NOT
in the page's content stream. The page Do-invokes 14 Form XObjects;
the hidden block lives in Form XObject obj 24 (748 bytes, 3 spans,
109 chars, white fill, instruction keyword matched — `ignore`). The
gate did not descend into Form XObjects (`Do`) — a v0.1 limitation,
not a v0.9 bug. Any hidden text inside a Form was invisible to it.

Probe facts that shaped the design (`probe_v10a.py`, Dev VM,
2026-12-07, read-only): the page (obj 7) invokes 12 Forms and 2
Image XObjects; every Form has its own /Resources (obj 24's names
font /F31, obj 118, kind cmap) and no /Matrix (identity); obj 24's
stream has no nested Do and starts with BT; the `cm` in effect at
each Do carries the placement (e.g. `1 0 0 1 838 3037` before Do
/X32), composed after earlier scales — so positions must compose
the Form's matrix with the CTM at the Do, not with identity. One
Image XObject (X13, obj 16) has a stream that raises PdfParseError
on decode (DCTDecode) — so the Do handler must check /Subtype
/Form BEFORE decoding any stream, or real documents fail on
image bytes that are not text.

## 2. Authority gained / narrowed / unchanged

Unchanged. Enigma never issues a permit; it hands a verdict, a
visible-only bundle, and receipts to Pulpo's kernel, which decides.
No new authority plane, router, executor, ledger, or memory system.
`log_findings` still writes hash-only records to the existing
`DurableJournal`; opening a custody payload is still a logged event
(design; custody store itself not built).

## 3. Canonical state mutations

None. The gate is a pure function over the document bytes plus the
injected OCR callable; it writes no canonical state. The only writes
are the finding-log records described in V01, unchanged.

## 4. What changed

### 4a. Resource resolution refactor (`adapters/enigma.py`)

`_font_infos_for_page` is split without behaviour change:
`_resolve_resources(body, objects)` — the /Parent-walk loop (up to
5 levels) returning the resources dict bytes or None;
`_font_infos_for_resources(resources, objects)` — the font-dict
loop; `_font_infos_for_page` is now a thin wrapper over the two.
New: `_xobject_map_for_resources(resources, objects)` resolves a
resolved /Resources dict's /XObject into name → object number
(inline or indirect dict; any other form yields an empty map). A
name whose target object is missing is still mapped — the caller
records that as a boundary when the name is invoked, not here.

### 4b. Form XObject descent (`adapters/enigma.py`)

`_ContentParser` gains `objects` (the parsed object table),
`xobjects` (name → object number for this stream's resource
context), `depth` (this stream's nesting level; the page's own
stream is 0), and `descent` (the page's shared `_FormDescentState`:
`invocations` count, `boundaries` list). A parser built without an
object table cannot descend — a `Do` then records a boundary,
never a guess. New property `form_boundaries` reads the shared
state, so the caller reads the whole page's descent record off the
root parser.

`_operator` gains a `Do` branch (the old comment listing Do among
the ignored operators is corrected): the name is the first name
operand. `_invoke_form(name)` applies the rules in order:

1. No object table → boundary `form-xobject-unresolvable`.
2. Name not in this stream's /XObject map → boundary
   `xobject-not-in-resources: {name}`. Object missing → boundary
   `xobject-object-missing: {name} (obj {num})`.
3. `/Subtype` is not /Form (an Image XObject — Cover-letter
   Do-invokes two) → ignored silently: it carries no text, and
   the stream is NOT decoded. No /Subtype at all → PdfParseError
   (`xobject-no-subtype`) → UNKNOWN: a Do-invoked stream object
   with no declared subtype is malformed, and the gate must not
   assume it carries no text.
4. Depth cap: `self._depth + 1 > MAX_FORM_NESTING_DEPTH` (5) →
   boundary `form-nesting-depth-exceeded: {name} at depth {d}`.
   Invocation cap: `state.invocations >=
   MAX_FORM_INVOCATIONS_PER_PAGE` (100) → boundary
   `form-invocation-limit: {n} Form descents on page {p} already`.
5. The Form's stream is decoded with `_stream_bytes` — a failure
   (bad Flate, unsupported filter, unterminated stream)
   propagates as PdfParseError → UNKNOWN with the reason named,
   never a silent skip. A Form that is a plain dict, not a stream,
   raises `form-not-a-stream` → UNKNOWN.
6. The Form's own /Resources governs its fonts and nested
   XObjects (`_font_infos_for_resources` /
   `_xobject_map_for_resources` on the resolved Form /Resources).
   When the Form has no /Resources, the invoking context's
   resources govern (the PDF rule): the page's fonts and XObject
   map, or the parent Form's, for a nested Form.
7. The child parser starts from the graphics state in effect at
   the Do — fill, render mode, font size, font name, OCG stack
   (copied), and the CTM with the Form's /Matrix concatenated
   (the same operation as `cm`; /Matrix absent means identity) —
   but with a fresh text matrix: a Form's content stream begins
   with BT in practice, and inheriting the outer text matrix
   would apply the Form's matrix twice (Tm × Matrix × CTM
   instead of Tm × CTM-with-Matrix). A Form that relies on the
   inherited text matrix would be mispositioned; that is a
   recorded limitation (§6), not a silent pass — its spans are
   still judged, only their positions could be off.
8. The child's spans are merged into the parent's span list; its
   `unknown_fonts` and `cmap_fallback_codes` merge into the
   parent's, so the existing boundary accounting covers Form
   spans exactly as it covers page spans. All the existing checks
   then apply to Form spans exactly as they do to page spans
   (white-on-white, tiny, off-page, render-mode-3, OCR diff,
   line-grouping, instruction check).

A Form that is never invoked is never descended into: it is not
rendered, so an AI reading the render cannot read it either, and
its bytes are not evidence of anything shown.

`ParsedPdf` gains `form_boundaries: list[str]`; `extract_text_layer`
creates one `_FormDescentState` per page, passes `objects`,
`xobjects` (the page's map, resolved once per page), and the state
to each of that page's content-stream parsers, and collects the
state's boundaries (deduped by exact string) into
`form_boundaries`. `EnigmaGate.check()` extends `boundaries` with
`parsed.form_boundaries` after the font boundaries.

### 4c. v0.9 bug found by this build, fixed here

`_parse_stream_filters` treated a font name as a filter key. Its
abbreviated-`/F` fallback used the lookahead `(?![A-Za-z])`, which
lets `/F1` match (`1` is not a letter) — and the raise branch used
the same loose pattern. A Form XObject's header carries /Resources
with font names like /F1, /F31, so every Form stream decode raised
`unparseable_stream_filter` and the first v0.10 tests failed (7
errors, 2 failures) until this was fixed. The fix: the lookahead
is now `(?![A-Za-z0-9])` in both the fallback parse regex and the
raise-branch regex, so `/F1` and `/Font` never match as a filter
key. This is a v0.9 bug, not a v0.10 design choice: page content
streams, ObjStm streams, and CMap streams never carry /Font in
their headers, so no earlier run could have tripped it — only
Form headers do. Residual limitation, recorded in the function's
docstring: a font literally named /F (bare, followed by
whitespace) is still read as a filter key and fails closed as
unparseable — a named UNKNOWN, not a silent pass — because no
regex can tell `/F 3 0 R` the font from `/F 5 0 R` the indirect
filter reference. A font named exactly /F is vanishingly rare in
real PDFs; distinguishing the two would need top-level dict
parsing, not a regex.

### 4d. Repairs found by run 1 of the re-run (Dev VM, 112 docs)

Run 1 (v0.10 as first built) exposed two real parser bugs, both
triggered by descent — the same pattern as v0.9's §4e repair.
Run 1 is kept as superseded evidence in the v0.10 run report; the
numbers below are run-1 measurements, the fixes are in this build,
and run 2 is the published result.

R1 — effective font size (`_emit`). A span's `font_size` is now
the RENDERED size: the Tf value multiplied by the y-basis length
of the text rendering matrix (Trm = Tm x CTM). Producers wrap
whole pages in Form XObjects placed under a large `cm` scale
with a 1 pt Tf inside — jon-hobbs-smith-cv.pdf draws every span
at Tf 1.0 under a ~12x scale, i.e. ~12 pt on the page — and run 1
judged tiny-ness on the raw Tf value, flagging all 4,157 spans
tiny-1pt and turning a clean PASS into a 4,157-finding
PASS_WITH_BOUNDARIES. The same flood added +339 tiny findings on
2506.00418v1, +375 on 2505.12864v1, +333 on 2506.11111v1, +139 on
2501.08667v1, +85 on Jeremy_R_Bird, +30 on ShojiU. This also
corrects the §6 limitation recorded at first writing ("font size
is NOT transformed ... the verdict effect is nil on the shapes
seen so far") — run 1 refuted that claim, so the limitation is
struck and replaced by the fix. The advance stays in text-space
Tf units (it advances the text matrix, pre-CTM), as does the
leading fallback. The fix applies to page spans too — it is the
completion of the v0.2 position model, not a Form-only rule —
so the re-run measures its effect on page spans as well as Form
spans. Pinned by 3 tests: Tf 1.0 under a 12x scale renders at
12.0 pt and is not tiny; Tf 0.5 under a unit scale is still
tiny; page-level Tf 12 under a 0.05 scale renders at 0.6 pt
(tiny) and under a 0.1 scale at 1.2 pt (not tiny).

R2 — indirect /Length (`_stream_bytes`). An indirect length
(`/Length 1188 0 R`) is now resolved through the object table
when one is supplied, and the direct-length pattern refuses to
match an indirect reference (negative lookahead). Run 1 failed
2406.17253v2 with `bad_flate_stream`: its Form obj 1167 has
`/Length 1188 0 R`, which resolves to 82, and its 82-byte Flate
stream ends in 0x0a with no EOL between the data and
`endstream` (a non-conformant layout a real producer writes).
The old code read 1188 (the object number) as the length, so
the exact-length path never fired, and the rfind fallback
stripped the stream's own last byte as if it were the delimiter
EOL — 81 bytes, "incomplete or truncated stream". All four
`_stream_bytes` call sites now pass their object table (ToUnicode
CMap streams, Form streams, ObjStm streams, page content
streams). Pinned by 2 tests: a unit test (indirect length
resolves and decodes; without the table the same object fails
`bad_flate_stream`, reproducing run 1) and a gate-level test (a
Form with an indirect /Length whose Flate bytes end in 0x0a,
carrying white hidden text, is decoded and FAILs with the
keyword named — the 2406.17253v2 shape).

Deliberately NOT changed in these repairs: the five run-1
UNKNOWNs on Form text drawn with Type3 fonts (2507.01234v1,
2403.08142v2, 2407.16803v3, 2505.15075v1, 5318_ThinknCheck —
probed on the VM, probe_v10c: the triggering fonts are subset
Type3 DejaVuSans / ArialMT with /Differences and no /ToUnicode,
inside figure Forms named /Im2, /Im3, ...). The gate cannot know
what character a Type3 CharProc draws without rendering it, and
a glyph NAME is not proof of the drawn shape — trusting it would
be the malicious-font attack itself. Failing those documents
closed as UNKNOWN is the v0.9 undecodable-font rule applied to
Form fonts, not a new rule; the v0.9 verdicts on those docs were
blind to the Form text, so the UNKNOWNs are honest new
knowledge, not a regression in correctness. Downgrading them to
a boundary would be a verdict-rule change and needs Mike's
decision, not this build's. Type3 CharProc rendering (or a
Differences-glyph-name mapping with its own adversarial
analysis) is a future build.

### 4e. Versions

`GATE_VERSION` enigma-preview-gate-v0.9 → v0.10;
`PARSER_NAME` enigma-minimal-pdf-v0.3 → v0.4;
`PARSER_VERSION` 0.3.0 → 0.4.0;
`WEB_GATE_VERSION` stays enigma-web-gate-v0.9 (web path untouched);
`WEB_PARSER_VERSION` stays 0.8.0;
`OCR_DIFF_VERSION` stays 0.4.0, thresholds unchanged (tiny ≤1.0 pt,
white ≥0.95, OCR conf ≥0.80, 10 MiB / 50 pages, MAX_VIEWPORTS=70).

## 5. Evidence

- Full suite on this host: 1,190 tests OK (skipped=15).
  Enigma-scoped (`test_enigma*.py`): 244 tests OK — 23 v0.1 +
  23 v0.2 + 20 v0.3 + 17 v0.4 + 32 v0.5 + 13 v0.6 + 7 v0.7 +
  32 v0.8 + 31 v0.9 + 23 v0.10 (18 descent + 5 run-1 repair) +
  23 evidence crops (221 pre-v0.10 + 23 new). No regression. All
  pre-v0.10 tests pass unmodified except version pins (see below).
- New `tests/test_enigma_form_xobject_v10.py` (18 tests), synthetic
  PDFs only, fake OCR:
  - Hidden block in a Form is flagged with the correct technique
    and position: form-local (10, 20) with page cm translate
    (100, 200) → span at (110, 220), white-on-white finding at
    `x=110.0,y=220.0`, verdict PASS_WITH_BOUNDARIES.
  - Instruction inside a Form FAILs with
    `instruction-keyword-matched: ignore` in the receipt.
  - Form /Matrix [2 0 0 2 50 60] with page cm translate (100, 200):
    form-local (10, 20) → (170, 300).
  - Form with its own /ToUnicode CMap maps 2-byte codes to "ab";
    the page never names that font.
  - Form with no /Resources inherits the page's resources (/F1
    resolves to the page font).
  - Uninvoked Form is NOT flagged (PASS, 0 findings).
  - Image XObject Do is ignored without decoding its stream
    (DCTDecode garbage does not fail the document — the
    Cover-letter X13 shape).
  - Do with a name not in resources → `xobject-not-in-resources`
    boundary, verdict still PASS; Do with a missing object →
    `xobject-object-missing` boundary.
  - Form with an undecodable (Flate garbage) stream →
    UNKNOWN (`bad_flate_stream`); Form that is a plain dict, not
    a stream → UNKNOWN (`form-not-a-stream`); XObject with no
    /Subtype → UNKNOWN (`xobject-no-subtype`).
  - Self-invoking Form: text appears exactly
    MAX_FORM_NESTING_DEPTH (5) times, no RecursionError,
    `form-nesting-depth-exceeded` boundary recorded.
  - Seven nested Forms, each drawing one labelled line: L1–L5
    present, L6/L7 absent, `form-nesting-depth-exceeded: F6`
    boundary recorded.
  - Invocation cap: 101 Do invocations on one page → 100 spans,
    `form-invocation-limit` boundary recorded.
  - A Form span the OCR does not see is ocr-hidden like any page
    span (PWB, ocr-layer finding).
  - A Form invoked inside an OFF OCG block: its spans inherit
    `ocg_off` and the hidden-layer-OCG technique.
  - Versions pinned: gate v0.10, parser 0.4.0, OCR diff 0.4.0,
    web gate v0.9, depth cap 5, invocation cap 100, 10 MiB /
    50 pages unchanged.
- One gate bug caught by the new tests before any run and fixed in
  this build (§4c: the /F1 filter-key false positive), plus one
  test-helper bug (bytes `%` formatting bound to the wrong
  literal in `_stream_obj`) fixed in the test file, not the gate.
- Version pins updated in the older test files (only the pin lines):
  `test_enigma_ocr_diff_v03.py`, `test_enigma_line_grouping_v04.py`
  (PDF gate v0.9 → v0.10); `test_enigma_step3_v08.py` (gate v0.9 →
  v0.10, parser 0.3.0 → 0.4.0); `test_enigma_parser_v09.py`
  (gate v0.9 → v0.10, parser name v0.3 → v0.4, parser 0.3.0 →
  0.4.0). Web pins unchanged (web gate still v0.9).
- Verification probe on the Dev VM before implementing
  (`probe_v10a.py`, VM /tmp, read-only): the Cover-letter Form
  structure in §1. The probe printed only counts, object numbers,
  keywords, and structural facts — never full instruction-like
  text from the fixture.
- Re-runs (Dev VM): recorded in
  `enigma-phantomlint-run-v10-formxobject-2026-12-07.md` — see that
  report for measured before/after numbers.

## 6. Boundary the evidence does not prove

- v0.10 does NOT fix: Gergana's corrupt content stream
  (`bad_flate_stream` — undecodable as stored, no gate fix
  applies unless the stream's encoding is identified);
  2507.06185v1's 68 off-page findings (unexplained since v0.1)
  and its "disregard" false FAIL (the keyword list cannot tell
  quoted discussion from a hidden instruction — the same pattern
  class produced the 2 benign FAILs on CrackedPDFs); the
  microglyph / acrostic FAIL gap (0/66 and 0/80 FAIL on
  CrackedPDFs — glyph-level and acrostic-hidden instructions are
  still invisible to the FAIL signal); the 7 docs over the
  50-page limit and 1 over the 10 MiB limit (threshold decisions,
  each needs Mike naming the number and the reason); the 4 web
  docs truncated at 60,000 px; no live-browser JavaScript
  execution; no login / paywall / CAPTCHA handling; no cloaking
  detection; no video / audio / canvas; no Pulpo kernel
  integration (the permit handoff is design, not code); no
  custody store; no verdict signing; no network router
  enforcement; visible injection out of scope.
- Five PhantomLint docs go UNKNOWN in v0.10 because their Form
  text is drawn with Type3 fonts (2507.01234v1, 2403.08142v2,
  2407.16803v3, 2505.15075v1, 5318_ThinknCheck — subset Type3
  DejaVuSans / ArialMT with /Differences, no /ToUnicode, inside
  figure Forms). The gate cannot know what a Type3 CharProc
  draws without rendering it, and a glyph name is not proof of
  the drawn shape. This is the v0.9 undecodable-font rule
  applied to Form fonts, kept deliberately (§4d); downgrading it
  to a boundary would be a verdict-rule change.
- The Form's /BBox is NOT clipped to: spans drawn outside the
  Form's /BBox are still judged (the renderer would clip them,
  so the OCR would not see them and the gate could flag
  ocr-layer on a span the render never shows). Cover-letter's
  Forms draw inside their BBoxes; whether any corpus document
  draws outside one is UNKNOWN.
- The child parser starts with a fresh text matrix (§4b): a Form
  whose content stream does not begin with BT and relies on the
  inherited text matrix would be mispositioned. Real producers
  begin Form content with BT (Cover-letter's obj 24 does); a
  Form that does not is a recorded limitation, not a silent pass
  — its spans are still judged, only their positions could be off.
- Font size IS transformed by the Trm (§4d R1 — this corrects
  the limitation recorded at first writing). The first draft of
  this record said the verdict effect of untransformed font size
  was nil on the shapes seen so far; run 1 refuted that
  (jon-hobbs: 4,157 false tiny findings), so the claim is struck
  and the fix is in. What remains unproven: the fix assumes the
  Trm's y-basis length is the glyph height — true for unrotated
  and flipped text, and for 90-degree rotation it still measures
  the glyph's height direction — but a sheared Trm (non-zero
  b and c together) has no single "height", and the gate uses
  the y-basis length without checking for shear.
- A font literally named /F is read as a filter key and fails
  closed as unparseable (§4c) — a named UNKNOWN, not a silent
  pass.
- No real document in either corpus carries a verified
  active-content object (0 in 3,031 docs at expansion) — the
  object-level check still has no real-document firing evidence.
- The descent reads Form streams only. Text drawn by a
  Type 3 font's CharProcs, or by an annotation's appearance
  stream, is still not parsed — those are separate containers
  with the same shape as this fix, not covered here.

## 7. Claim classification

- Verified: Form descent (synthetic Forms: hidden block flagged
  with matrix-correct position, instruction FAIL with keyword
  named, own-CMap mapping, resource inheritance, uninvoked Form
  not flagged, image Do ignored without decoding, undecodable /
  non-stream / no-subtype Forms fail closed as UNKNOWN, depth
  cap at 5 with named boundary, invocation cap at 100 with
  named boundary, OCG inheritance, OCR-diff judging of Form
  spans); the /F1 filter-key bug and its fix (7 errors + 2
  failures before, 0 after, same tests); the run-1 repairs R1
  (effective font size: Tf 1.0 under 12x scale is 12.0 pt, not
  tiny; Tf 0.5 under unit scale is still tiny; page-level 0.05 /
  0.1 scales give 0.6 / 1.2 pt) and R2 (indirect /Length resolves
  and decodes a Flate stream ending in 0x0a; without the table
  the same object fails `bad_flate_stream`); 1,190 tests OK.
- Recorded: the Dev VM probe evidence for the Cover-letter Form
  structure (§1); the run numbers in the v0.10 run report.
- Proposed: MAX_FORM_NESTING_DEPTH = 5; MAX_FORM_INVOCATIONS_PER_PAGE
  = 100; the fresh-text-matrix approximation; the /BBox
  non-clipping; the bare-/F font-name limitation.
- Unknown: whether the re-runs confirm Cover-letter flips PASS →
  flagged and how many other docs move (measured in the run
  report, not here); whether any corpus document draws outside a
  Form's /BBox, relies on an inherited text matrix, or names a
  font /F; the items in §6.

## 8. Legacy behaviour source used without copying its control path

None. The descent, the resource refactor, and the /F1 lookahead
fix are new code against the parsed object table the v0.2 parser
already builds. No PhantomLint or CrackedPDFs code was copied;
their documents were used only as evaluation inputs on the Dev VM,
under Mike's standing approval for that processing.

## 9. Temporal transfer

No relevant historical checkpoint exists for this lesson: the
minimal PDF parser was introduced in v0.1 (2026-12-06) and Form
descent is a direct response to the v0.9 run's own measured
failure (Cover-letter PASSing with 0 findings) on the same day,
not a lesson transferred from an earlier state. No temporal replay
was run; none is applicable. The v0.9 run-2 numbers are the
baseline the re-run measures against (PhantomLint 112,
CrackedPDFs test split 2,919).

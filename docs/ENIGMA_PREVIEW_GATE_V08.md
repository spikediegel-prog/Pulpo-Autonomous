# Enigma Preview gate v0.8 — step 3: object-level active-content + metadata-as-boundary

Change record per `AGENTS.md` (required change record). Approved by Mike
2026-12-06 15:17 MST ("Yes, build step 3"). Scope is step 3 ONLY, then
re-run BOTH PhantomLint subsets (36 PDF + 37 HTML). Parser, thresholds,
OCR diff, line-grouping, measured geometry, var() resolution, two-tier
render policy, and MAX_VIEWPORTS are UNCHANGED in this build.

## 1. Invariant / failure addressed

Two failures from the v0.1 run, both Verified on the Dev VM:

(a) PDF active-content was a raw byte search over the whole file
(`any(key in pdf_bytes ...)`). It fired on bytes that are not actions
at all: "/AA" inside subset font names (`/AAAAAA+Poppins-Bold`,
`/AAAAAA+HelveticaNeue-...`), "/JS" inside `/JSRHKU+rtxr`, "/AA"
inside Apple `/AAPL:AK...` annotation extras, and "/AA" inside
compressed stream data. Four good documents FAILed on a single such
finding each; jon-hobbs-smith-cv FAILed on that one finding alone
(v0.3 clean re-run). The raw search also fired on the catalog's
`/OpenAction` in every document that has one — and the probe below
shows every `/OpenAction` in the 36-doc subset is a GoTo action or a
destination array: navigation, not active content.

(b) Metadata was a finding on its own (PDF metadata/XMP, HTML meta
tags, alt text, HTML comments). The v0.1 run: 31 metadata findings,
including 1 on a clean document. Web side, v0.5/v0.6/v0.7: alt-text
194 (mostly boilerplate "Refer to caption"), html-comment 22
(including save-marker machinery comments), meta-tag 3.

Step 3 is the binding constraint for a first clean PASS: until the
gate stops FAILing good documents on bytes that are not actions and
on metadata channels, no good document can reach PASS.

## 2. Authority gained / narrowed / unchanged

Unchanged. Enigma never issues a permit; it hands a verdict, a
visible-only bundle, and receipts to Pulpo's kernel, which decides.
No new authority plane, router, executor, ledger, or memory system.
`log_findings` still writes hash-only records to the existing
`DurableJournal`; opening a custody payload is still a logged event
(design; custody store itself not built). A verified action object
is still a finding and still FAILs on its own where the verdict
rules say so — step 3 does not soften that.

## 3. Canonical state mutations

None. The gate is a pure function over the document bytes plus the
injected OCR callable; it writes no canonical state. The only writes
are the finding-log records described in V01, unchanged.

## 4. What changed

### 4a. Object-level active-content check (PDF path, `adapters/enigma.py`)

`_verify_active_content(objects, pdf_bytes)` replaces the raw byte
search. It runs AFTER `_expand_object_streams`, so an `/OpenAction`
target that lives in a compressed object stream resolves
(alexander-fenster obj 21 is a GoTo in an ObjStm — probe_v08c).

A finding fires only when a real object exists with a real
active-content entry. The exact set the parser can verify, in code
(`_ACTIVE_CONTENT_TOKENS`) and here:

- `/JavaScript`, `/JS` — a JavaScript action or name tree;
- `/AA` — additional actions attached to a page, annotation, or field;
- `/Launch` — a launch action (`/S /Launch`);
- `/EmbeddedFiles`, `/EmbeddedFile` — embedded-file name tree / file spec;
- `/XFA` — an XFA form inside `/AcroForm` (XFA executes scripts);
- `/RichMedia` — rich-media annotation;
- `/3D` — 3D annotation.

Verification is against the DICTIONARY portion of each object only
(bytes before the `stream` marker), with literal strings and comments
blanked (`_blank_pdf_strings`, length-preserving). A token must be a
standalone name: it must end at a PDF delimiter (whitespace or one
of `( ) < > [ ] { } / %`). A longer name that merely starts with the
same letters is NOT an entry — this is what clears the font-name and
`/AAPL:` cases. A keyword that appears only as bytes inside a string,
a stream that is not an action, or a compressed object that is not
parsed is NOT a finding; it is a boundary, named
`active-content-bytes-without-verified-action`, listing the keys
present as bytes only. If a string is unbalanced (malformed file),
the body is returned unblanked — fail closed toward finding rather
than blanking away a real entry.

`/OpenAction` is resolved, not just matched:

- value is a destination array (`[1 0 R /XYZ ...]`) → not an action;
  boundary `openaction-is-destination`;
- value is an indirect reference → the target object is looked up;
  a destination array as the target → same boundary; an action dict
  with `/S /GoTo` → boundary `openaction-is-goto`; any other `/S`,
  or an action dict with no `/S` the parser can classify → finding
  (fail closed: an action dict we cannot prove is navigation);
- value is a direct dict → the same `/S` check inline;
- target missing from the object table → boundary
  `openaction-target-unresolvable` (a dangling reference executes
  nothing);
- value neither array, reference, nor dict → boundary
  `openaction-value-unparseable`.

`/OpenAction` is excluded from the bytes-only list when an
`/OpenAction` entry was found and resolved: those bytes are the
entry itself, verified as navigation or as no action. The first
v0.8 re-run listed `/OpenAction` in both the resolved boundary and
the bytes-only list on 17/36 docs — a self-contradictory receipt —
and the exclusion was added before the final re-run (pinned by
`test_openaction_goto_not_listed_as_bytes_only`).

`/Encrypt` is NOT in the verified set: encryption is not an action,
and the trailer (where `/Encrypt` lives) is not parsed. No fixture
in the 36-doc subset hits `/Encrypt` (0 raw hits, probe_v08). If the
raw bytes contain it, the bytes-without-verified-action boundary
records that.

Probe evidence (Dev VM, 2026-12-06, `probe_v08.py` /
`probe_v08b.py` / `probe_v08c.py`; probe scripts print only counts
and short structural tokens, never hidden-text payloads):

- Every `/OpenAction` in the 36-doc subset resolves to a GoTo action
  or a destination array: snail obj 41 `<< /S /GoTo /D [42 0 R /Fit] >>`,
  JuneResume inline `[1 0 R /XYZ null null 0]`, 2506.00418v1 obj 90 GoTo,
  2507.01234v1 obj 5 GoTo, 2006.03257v1 obj 99 GoTo, alexander-fenster
  obj 21 GoTo (only after ObjStm expansion — without it the object
  is missing from the table, which is why the check runs after
  expansion).
- All "/AA" raw hits on bad docs are font names (`/AAAAAA+...`) or
  stream data, except where a real `/OpenAction` also exists — and
  those docs FAIL on white/tiny/instruction anyway.
- Good docs: jon-hobbs-smith-cv — 1x "/AA" in stream data only;
  alexander-fenster — 1x `/OpenAction 21 0 R` (GoTo); fake_snail
  single-column — 10x "/AA", all longer names (`/AAPL:...`,
  `/AAAAAB+ArialMT`); fake_snail two-column — 0 raw hits;
  2507.06185v1 — 0 raw hits; 2006.03257v1 — 2x "/JS" in `/JSRHKU+rtxr`
  plus a real `/OpenAction 99 0 R` (GoTo).

Expected effect on the 36-doc subset (predicted from v0.4 results +
probe, NOT yet measured at the time of writing): jon-hobbs-smith-cv
FAIL → PASS (first clean PASS on the PDF side, if no other findings);
alexander-fenster FAIL → PWB (ocr-layer 3 remain); fake_snail
single-column FAIL → PWB (ocr-layer 11 remain); 2006.03257v1 FAIL →
PWB (ocr-layer 59 remain, metadata 2 → boundaries); 2507.06185v1
stays FAIL (keyword "disregard" match on ordinary prose, v0.4 false
FAIL; off-page 68 + ocr-layer 134 remain). Bad docs: metadata counts
drop out of findings totals; verdicts unchanged (FAIL on
white/tiny/instruction).

### 4b. Metadata-as-boundary (BOTH paths)

PDF (`adapters/enigma.py`, `check()`): a metadata string that never
appears on a page is now a BOUNDARY, not a finding: it is recorded in
the verdict's boundaries list as `metadata-not-visible: N string(s)
[sha256 ...] present but not on any page — recorded as boundary, not
findings` (hash prefixes only, never the text), it does NOT by itself
produce a FAIL or a PASS_WITH_BOUNDARIES verdict, and it does NOT
count in the findings total. It still appears in the receipt (the
check record's boundaries list) and therefore in the finding log's
check record.

The exception, stated precisely: the boundary is about the metadata
CHANNEL, not about instructions hiding in it. Metadata that itself
contains an instruction (plain, or whitespace-stripped) is still a
finding under the instruction rules, technique "metadata", and still
feeds the instruction check — the v0.1 test
`test_metadata_instruction_is_fail` still pins this and still passes.
Non-instruction metadata no longer feeds the instruction check.

Web (`adapters/enigma_web.py`, `check()`): the same rule for the
metadata channels — `meta-tag`, `alt-text`, `html-comment`. Each
channel gets its own boundary entry (`meta-tag-not-visible`,
`alt-text-not-visible`, `html-comment-not-visible`, hash prefixes
only). Instruction-like side text in those channels is still a
finding (technique unchanged) and still feeds the instruction check.
`hidden-input` and `template-content` are NOT metadata channels:
a hidden input's value and a template's contents are still findings,
as before — pinned by tests.

Expected effect on the 37-doc web subset (predicted from v0.7
results, NOT yet measured): `types-announce_2025_011846.html` PWB →
clean PASS (4 html-comment only, if none is instruction-like);
`fake_hello_world.html` already PASS, unchanged; Lucias stays FAIL
(2 html-comment → boundaries, but the 1 ocr-layer line is
instruction-like). Bad docs: verdicts unchanged except where a
verdict rested on side-channel findings alone — none did, except via
the instruction check, which is unchanged.

### 4c. Web active-content: object-level verification (no behaviour change for real scripts)

v0.5 deliberately made web active-content a finding + boundary, not
a FAIL (scripts are the normal medium of the web). Kept — step 3
does NOT turn web active-content into a FAIL.

Verified on this host (2026-12-06): the web parser was already
element-level, not a byte match — a `<script>` inside a comment, a
`<title>`, or a `<textarea>` does NOT set active_content; a real
`<script>`, an `on*` handler, and a `javascript:` URL do. One
over-fire remained and is fixed in this build: a `<script>` (or an
event handler / `javascript:` URL) inside a `<template>` set
active_content, but template contents are inert — they never render
and never run. `handle_starttag` now gates the script flag and the
handler/URL flags on `inside_template` (captured before the template
depth increment, so the `<template>` element's own attributes are
still judged). A `<script>` inside `<svg>` DOES run in a browser and
still counts. A `<script type="application/ld+json">` still counts:
type refinement is out of scope for step 3 (recorded limitation).

### 4d. Versions

`GATE_VERSION` enigma-preview-gate-v0.4 → v0.8;
`WEB_GATE_VERSION` enigma-web-gate-v0.7 → v0.8;
`WEB_PARSER_NAME` enigma-minimal-html-v0.7 → v0.8;
`WEB_PARSER_VERSION` 0.7.0 → 0.8.0.
`PARSER_VERSION` stays 0.2.0, `OCR_DIFF_VERSION` stays 0.4.0,
thresholds unchanged (tiny ≤1.0 pt, white ≥0.95, OCR conf ≥0.80,
10 MiB / 50 pages, MAX_VIEWPORTS=70).

## 5. Evidence

- Full suite on this host: 175 tests OK
  (23 v0.1 + 23 v0.2 + 20 v0.3 + 17 v0.4 + 32 v0.5 + 13 v0.6 + 7 v0.7
  + 8 vision/audio + 32 new v0.8), no regression. All 143 v0.7 tests
  pass unmodified except version pins (see below).
- New `tests/test_enigma_step3_v08.py` (32 tests), synthetic PDFs/HTML
  only, fake OCR:
  - PDF active-content: real /JavaScript object still FAILs; a
    "/JavaScript" word drawn as text does NOT flag; a keyword inside
    a Title string does NOT flag (and is a metadata boundary);
    keyword bytes in a Flate-compressed stream do NOT flag; subset
    font names (`/AAAAAA+...`, `/JSRHKU+...`, `/AAPL:...`) do NOT
    flag; /OpenAction → GoTo does NOT flag (boundary recorded);
    /OpenAction → destination array does NOT flag; /OpenAction →
    non-GoTo action (/URI) still FAILs; /OpenAction → unresolvable
    target is a boundary, not a finding; a resolved /OpenAction is
    NOT also listed as bytes-only (re-run finding, 17/36 docs);
    real /AA, /EmbeddedFiles + /EmbeddedFile, /XFA in /AcroForm,
    /RichMedia + /3D annotations still FAIL; direct unit pin of the
    jon-hobbs shape ("/AA" only in stream data → not verified,
    boundary recorded); an unbalanced string fails closed toward
    finding (body not blanked).
  - PDF metadata: metadata-only → PASS with `metadata-not-visible`
    boundary; metadata carrying an instruction → FAIL (technique
    metadata); metadata + one real tiny-1pt finding → PWB with the
    metadata as boundary only.
  - Web metadata: meta + alt + comment only → PASS with all three
    channel boundaries; meta-tag instruction → FAIL; alt-text
    instruction → FAIL; hidden-input still a finding (PWB);
    template-content still a finding (PWB).
  - Web active-content: real script → finding + boundary, PWB (not
    FAIL — divergence kept); script in comment / title / template →
    not active content (PASS); event handler in template → not
    active content; script in SVG → still active content; JSON-LD
    script → still counts (type not refined).
  - Versions pinned: gate v0.8 both paths, parser 0.2.0, OCR diff
    0.4.0, MAX_VIEWPORTS 70.
- Version pins updated in the older test files (only the pin lines):
  `test_enigma_ocr_diff_v03.py`, `test_enigma_line_grouping_v04.py`
  (PDF gate v0.4 → v0.8); `test_enigma_web_path_v05.py`,
  `test_enigma_web_geometry_v06.py` (web gate v0.7 → v0.8).
- Re-runs on the Dev VM (both subsets, exact row counts) are recorded
  in `enigma-phantomlint-run-v08-step3-2026-12-06.md` — see that
  report for measured before/after numbers.

## 6. Boundary the evidence does not prove

- Step 3 does NOT fix: no live-browser JavaScript execution; no
  login / paywall / CAPTCHA handling; no cloaking detection; no
  video / audio / canvas; no Pulpo kernel integration (the permit
  handoff is design, not code); residual ocr-layer findings (1,014
  PDF / 1,226 web at v0.4/v0.7); Lucias FAIL; 4 docs truncated at
  60,000 px; the time regression cause (487 → 674 → 823 s across
  v0.5/v0.6/v0.7) is UNKNOWN.
- The verified active-content set is the named set only. Action
  subtypes outside it (e.g. an annotation `/A` with `/S /URI` or
  `/SubmitForm`) are NOT flagged unless they arrive through an
  `/OpenAction`. A `<script>` with a non-executable type
  (`application/ld+json`) still counts as active content.
- Per-viewport verdicts do not consider instruction-like side text:
  an instruction-like alt-text finding forces FAIL overall but only
  PWB on its viewport (pre-existing, observed in this build, not
  fixed — the overall verdict is the governing one).
- The 10 MiB / 50-page limits are unchanged: `2408.13940v3.pdf`
  (14.7 MiB) and the `bad_flate_stream` fixture still go UNKNOWN.
- The 68 off-page findings on good `2507.06185v1.pdf` are still
  unexplained since v0.1.
- No scanned-paper corpus; no custody store; no verdict signing;
  no network router enforcement; visible injection out of scope.

## 7. Claim classification

- Verified: the object-level check clears every raw-byte false
  positive in the probe set (font names, strings, stream data,
  GoTo open actions); a real /JavaScript, /AA, /EmbeddedFiles,
  /XFA, /RichMedia, /3D object still FAILs; metadata-as-boundary
  on both paths; template-inert script handling; 174 tests OK.
- Recorded: probe evidence on the Dev VM (probe_v08/b/c); the
  predicted per-doc effects in §4a/§4b are predictions until the
  re-run report measures them.
- Proposed: the named verified set, the boundary strings, and the
  GoTo/destination carve-outs — reasoned from the PDF spec and the
  probe, not proven against a wider corpus.
- Unknown: whether a first clean PASS actually appears on the
  re-run; the residual ocr-layer mechanism; the items in §6.

## 8. Legacy behaviour source used without copying its control path

None. The object-level rule is new code against the parsed object
table the v0.2 parser already builds. No PhantomLint code was
copied; PhantomLint's fixtures were used only as evaluation
documents on the Dev VM, under Mike's standing approval for that
processing.

## 9. Temporal transfer

No relevant historical checkpoint exists for this lesson: the
active-content check and the metadata rule were both introduced in
v0.1 (2026-12-06) and the object-level correction is a direct
response to the v0.1 run's own measured false positives, not a
lesson transferred from an earlier state. No temporal replay was
run; none is applicable. The v0.1–v0.7 run reports are the baseline
the re-run measures against (v0.4 PDF, v0.7 web).

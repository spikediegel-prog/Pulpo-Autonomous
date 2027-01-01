# Enigma Preview gate v0.15 — Type3 /Differences glyph-name decoding

Change record per `AGENTS.md` (required change record). Approved by Mike
2026-12-08 12:06 MST ("Lets do this lets do all on the list in the order
you think they should go") — this is item 1 of 5 in that ordered run:
(1) Type3 build, (2) 2507 off-page probe, (3) join-bug fix,
(4) microglyph/acrostic/override detector, (5) (d) raw-index probe.
Scope is the PDF font-decoding path ONLY, then a re-run of all three
corpora (PhantomLint 112 PDF + CrackedPDFs test split 2,919 docs + the
web 37-doc subset, since the web verdict code shares the instruction
check and the version constant). Thresholds (10 MiB / 50 pages), verdict
rules, OCR diff, line-grouping, measured geometry, `var()` resolution,
evidence-crop code, and the verdict set (PASS / PASS_WITH_BOUNDARIES /
FAIL / UNKNOWN) are UNCHANGED in this build. The H1/H2 rule stays as
is — this build fixes how a custom-encoded font's text is READ, not
when a match drives FAIL.

## 1. Invariant / failure addressed

Five PhantomLint PDFs sat UNKNOWN on `font-encoding-undecodable` —
spans drawn with Type3 subset fonts the gate could not decode, so the
documents were held without a verdict. The gate's rule (v0.9) marked
ANY font with /Differences and no /ToUnicode undecodable, without
asking whether the /Differences array itself says what each code
means. The v0.15 acceptance test is those five docs moving from
UNKNOWN to judged verdicts, with no other doc changing verdict.

Probe facts that shaped the design (Dev VM, 2026-12-08, read-only
probes `/tmp/probe_type3.py`, `/tmp/probe_type3b.py`,
`/tmp/probe_type3c.py`, `/tmp/probe_809.py`; each printed only
counts, sizes, glyph names, and short text fragments already
visible in the renders — short fragments of at most 16 characters,
never full instruction-like text from a fixture):

- The five docs (all in `tests/bad`): 2507.01234v1.pdf,
  2403.08142v2.pdf, 2407.16803v3.pdf, 2505.15075v1.pdf,
  5318_ThinknCheck_Advancing_Cla.pdf. Their UNKNOWN reasons in the
  v0.14 results are all `parse-failed: font-encoding-undecodable`.
  The other nine UNKNOWNs are untouched by this build: seven
  `too_many_pages`, one `pdf_too_large` (2408.13940v3, 14.7 MiB),
  one `bad_flate_stream` (Gergana, genuinely corrupt stream).
- The failing fonts are all /Subtype /Type3 subset fonts
  (matplotlib-generated: ArialMT, DejaVuSans, DejaVuSans-Bold):
  5 in 2507.01234v1, 1 in 2403.08142v2, 1 in 2407.16803v3, 1 in
  2505.15075v1, 13 in 5318 — 21 decoding-target fonts, 546
  CharProc streams. Every one has /Differences and no
  /ToUnicode. (Correction, found by run 1: 2407.16803v3
  carries a SECOND Type3 font, obj 558, that the probe
  inventory missed — a single-glyph font whose only CharProc
  draws a bitmap image, reached through an indirect /Encoding
  dict. It is not a decoding target: the Differences branch
  never triggers for it (§4a step 2), and it reads as latin-1
  exactly as v0.12 read it. See §6.)
- Every decoding-target Type3 /Encoding dict is
  `<< /Differences [...] /Type /Encoding >>` with NO
  /BaseEncoding in any of them. Codes outside /Differences
  therefore have no base to fall back to — the gate's own
  latin-1 fallback (with a boundary count) is the only reading
  for them, the same precedent as the v0.9 CMap partial
  fallback.
- Every Differences glyph name is a standard Adobe Glyph List
  name: 68 distinct names across the five docs (single letters,
  digit words, space, period, colon, hyphen, slash, percent,
  ampersand, parenleft/parenright, at, equal). No custom
  subset names (/g123-style) anywhere.
- Every CharProc in every one of the 546 decoding-target
  streams is a pure vector path: operators d1, m, l, c, h, f
  only. No text (Tj), no XObject (Do), no image (BI), no
  shading operator anywhere. (The probe's first scan reported
  a lone `d` per stream — a regex artifact of matching `d`
  inside `d1`, corrected before building; the gate's tokenizer
  keeps `d1` whole.) The one CharProc outside the 546 —
  2407 obj 558's — is a bitmap image, not a path; see §6.
- The raw Tj strings are plain ASCII, and the Differences
  decoding reproduces the visible text exactly: '0.2', '0.1',
  '0.0' (2507 figure captions), 'Before Erasure' / 'After
  Erasure' (2507), '0.05' / '0.00' (2403), '2048' / '1024' /
  '512' (2407), 'en' / 'de' / 'fr' (2505), 'Word Count' /
  'Stopword Count' / 'Sentence Count' / '0' / '100' / '200' /
  '(F)' / '(E)' / '(D)' (5318). 735 spans total are drawn with
  these fonts (59 + 51 + 46 + 269 + 310).
- The drawn spans live in Form XObjects (matplotlib figures),
  which is why page-level font resolution showed nothing in
  v0.1: the Type3 fonts are named in the Forms' own /Resources
  and resolved at descent time (v0.10). The fix therefore has
  to work through the Form-descent font resolution, not only
  the page-level one — pinned by a test (§5).
- One probe join was a false alarm, corrected before building:
  probe 3 joined resource name F1 to objects globally and
  reported a second object (809) with zero Differences entries
  in 2407.16803v3. Object 809 is a /Subtype /Type0 CambriaMath
  font WITH /ToUnicode (kind "cmap", already decoded) — it
  shares the name F1 in a different Form's resources, and no
  drawn span uses it. The per-scope resolution the gate
  already does is what disambiguates it; the global join was
  the probe's error, not a gate error.

Two candidate directions from the task were evaluated against
this evidence:

- (a) Type3 CharProc rendering — interpret the CharProc drawing
  operators to recover glyph shapes/text — NOT adopted. The
  CharProcs draw vector outlines, not characters: recovering
  text from outlines would need outline recognition (a shape
  classifier), which is a new subsystem with its own error
  model, and the evidence shows it is unnecessary — the
  /Differences arrays already name every drawn glyph.
- (b) Differences-glyph-name mapping — ADOPTED. The array names
  the glyph each code draws; the Adobe Glyph List says which
  Unicode character that name means. The mapping is additive:
  fonts that decoded before still decode the same way, and a
  font the mapping cannot read stays undecodable (§4a).

## 2. Authority gained / narrowed / unchanged

Unchanged. Enigma never issues a permit; it hands a verdict, a
visible-only bundle, and receipts to Pulpo's kernel, which decides.
No new authority plane, router, executor, ledger, or memory system.
The rule change can only move a verdict UNKNOWN → PASS / PWB / FAIL
on a document whose text the gate can now read — and only through
the unchanged H1/H2 rule and the unchanged OCR diff, so a decoded
line still stays out of the clean bundle when it is flagged (§4c).
Run 1 proved the property needs the §4a step-2 trigger to hold:
resolving indirect /Encoding dicts moved two FAIL docs to UNKNOWN,
and the trigger restores the property (see §5).

## 3. Canonical state mutations

None. The gate is a pure function over the document bytes plus the
injected OCR callable; it writes no canonical state. The only writes
are the finding-log records described in V01, unchanged. The
`differences_fallback_codes` count is a new ParsedPdf field
surfaced as one boundary string, in the same shape as the v0.9
`cmap_fallback_codes` field.

## 4. What changed

### 4a. The Differences rule (`adapters/enigma.py`)

New kind "differences" on `_FontInfo`, resolved in
`_font_infos_for_resources` when a font has no /ToUnicode:

1. Composite fonts stay undecodable first: /Identity-H,
   /Identity-V, or /Subtype /Type0 with no /ToUnicode is
   undecodable with the existing reason — their codes are CIDs,
   not glyph indexes, and the Differences path does not apply.
2. The Differences branch triggers ONLY when the raw font body
   itself contains "/Differences" — the v0.12 trigger. A font
   whose /Encoding dict is indirect ("/Encoding 77 0 R") never
   triggers it and keeps its v0.12 "standard" (latin-1) reading,
   whatever the indirect dict says. This is a correction to
   the rule as first written (run 1 resolved indirect dicts
   and wrongly expanded the undecodable class — see §5): the
   v0.15 rule is a strict relaxation of v0.12's undecodable
   set, never an expansion. Decoding an indirect /Differences
   array is a future build, not this one (§6).
3. Once triggered, the /Encoding dict is resolved (inline or
   indirect). If it carries a /Differences array AND a
   /BaseEncoding, the font stays undecodable with the existing
   reason: codes outside /Differences fall back to the base
   encoding, whose tables this build does not carry, and the
   gate fails closed rather than guessing the base. No
   triggered font in the v0.15 corpus has a /BaseEncoding;
   the boundary is recorded in §6.
4. `_parse_differences` parses `/Differences [ code /name ... ]`
   (the array may span lines). No parseable array — including
   the bare `/Encoding /Differences` name of the v0.9 shape —
   stays undecodable with the existing reason.
5. A /Subtype /Type3 font's CharProcs are verified path-only by
   `_type3_charprocs_path_only` BEFORE the font is trusted:
   every CharProc stream is decoded and its operator tokens
   checked against `_TYPE3_PATH_OPERATORS` (path construction
   and painting, clipping, graphics state, colour — d0/d1
   included). A missing or empty /CharProcs dict, a missing or
   undecodable CharProc stream, more than 512 CharProcs, more
   than 1 MiB of decoded CharProc bytes, or any operator
   outside the allowlist (in particular Tj, TJ, Do, BI, sh)
   keeps the font undecodable with the reason named
   (`type3-charprocs-missing`, `type3-charproc-unreadable`,
   `type3-charproc-too-large`, `type3-charproc-not-path-only`).
   The caps are PROPOSED: the five docs' largest font has 55
   CharProcs and ~30 KiB of CharProc bytes, so both sit far
   above real input.
6. The code→character mapping is built through
   `_glyph_name_to_unicode`: the curated AGL table (letters,
   digit words, punctuation, Latin-1 accented letters,
   ligatures, common symbols), dotted-suffix stripping
   (`A.swash` still means A), and the /uniXXXX and /uXXXX
   conventions (4–6 hex digits; a lone surrogate is never
   returned). `.notdef` maps to "" — the glyph is undefined
   and renders nothing, so the decoded text contains nothing
   for it. If NO glyph name resolves at all, the font stays
   undecodable: there is no evidence the encoding is
   name-readable, so it is unjudgeable, not latin-1 by default.
7. At use (`_ContentParser._emit`), a "differences" span is
   mapped from the RAW code bytes through
   `_map_codes_via_differences` (1-byte codes; a BOM-marked
   UTF-16BE string skips the mapping, as with the CMap path).
   A code the array does not name falls back to the latin-1
   reading of its byte and counts once in
   `differences_fallback_codes` — the v0.9 CMap precedent: a
   partial mapping is normal (a subset font names only its
   glyphs), and the fallback is recorded as one boundary
   (`differences-unmapped: N code(s) not in /Differences, read
   as latin-1`), never a silent skip. For the v0.15 corpus the
   fallback is exact anyway: the subset fonts draw ASCII codes,
   and latin-1 of an ASCII byte is that ASCII character.
   The count merges from Form-descent child parsers exactly
   like `cmap_fallback_codes` (v0.10).

### 4b. Adversarial analysis — why the name can be trusted this far

The glyph NAME is untrusted input: a hostile font can name a
CharProc /A while drawing a 'B' shape, or name a code /ignore
while drawing a harmless shape. The mapping trusts the name,
so the analysis states what bounds the lie:

- The render-vs-OCR diff is the bound. Decoded text that
  disagrees with the render produces OCR-layer findings: the
  words the gate decoded are not in the OCR word set, so the
  line is flagged and the doc is PWB (held), never a clean
  PASS. The worst case is a FAIL degrading to PWB — a lying
  font hiding an instruction keyword (decoded 'hello' vs
  rendered 'ignore') — never a PASS, because the decoded words
  will not be in the OCR words. Pinned by a test (§5): decoded
  text absent from the render is flagged, verdict PWB.
- The CharProc allowlist bounds the second lie. A CharProc
  that draws text, an image, or an XObject draws content the
  name mapping cannot see — and the OCR diff is
  one-directional (it flags decoded text missing from the
  render, not rendered text missing from the decoded layer),
  so an unvalidated CharProc could hide an instruction
  entirely, with no finding at all. That is why the path-only
  check is a precondition, not an optimisation: any CharProc
  with a text/image/XObject operator keeps the whole font
  undecodable, so the doc is UNKNOWN (held) rather than judged
  on a partial reading.
- A decoded instruction keyword is judged by the unchanged
  H1/H2 rule: a structurally hidden Differences span drives
  FAIL (H1); a flagged ocr-layer line drives FAIL only when
  the keyword is not shown as a whole word in the page's OCR
  words (H2b) and the line has ≥2 counted words (H2c). A
  keyword the names invent (decoded 'ignore' while the render
  shows something else) can false-FAIL — the safe direction
  for a gate (held, not passed) — and the OCR diff is what
  makes that visible in the receipt as an ocr-layer line.
- The fix strictly improves over UNKNOWN: every outcome is a
  judged verdict or a named UNKNOWN; no undecodable text is
  treated as clean, and no font is decoded on a guess the
  evidence does not support.

### 4c. What the rule does NOT change

- A font with /ToUnicode still uses the CMap path, unchanged
  (the v0.9 tests still pass untouched).
- A font with a bare `/Encoding /Differences` name (no array)
  stays UNKNOWN with `font-encoding-undecodable` — the v0.9
  test still pins it.
- Type0 / CID fonts without /ToUnicode stay UNKNOWN.
- A triggered font with /BaseEncoding stays UNKNOWN (§4a step 3).
- A font whose /Encoding dict is indirect keeps its v0.12
  "standard" reading (§4a step 2) — its Differences array is
  never resolved, including the /BaseEncoding + single-entry
  shape (cv-3's `/Differences [27 /ff]`, Erick-Kassab's
  `/Differences [31 /f_i]`).
- A font whose CharProcs are not path-only stays UNKNOWN with
  the reason named — the CharProc check can only refuse, never
  admit, a font the old rule already refused.
- The OCR diff, line-grouping, H1/H2 rule, verdict set, and
  thresholds are untouched. A decoded line goes through the
  same diff as a CMap-mapped line; the Differences path changes
  what the text IS, not how it is judged.

### 4d. Versions

PDF gate `enigma-preview-gate-v0.12` → `v0.15`; web gate stays
`enigma-web-gate-v0.14` (no web code change — the web gate does
not import the font code; its tests' PDF-gate pin lines move
to v0.15 as pins only). Parser 0.4.0, OCR diff 0.4.0, crop
format 1.3.0 unchanged. Thresholds unchanged: 10 MiB,
50 pages, tiny ≤1.0 pt, white ≥0.95, OCR confidence ≥0.80,
`OCR_WORD_MIN_LEN` == 3, `LINE_Y_TOLERANCE_PT` == 1.0,
`LINE_COLUMN_GAP_FACTOR` == 1.0, `MAX_VIEWPORTS` == 70.
New PROPOSED constants: `_TYPE3_CHARPROC_MAX_GLYPHS` = 512,
`_TYPE3_CHARPROC_MAX_BYTES` = 1,048,576.

## 5. Evidence

- Full suite on this host: **1,313 tests OK, skipped=15**
  (1,282 v1.3 + 31 new v0.15). Enigma-scoped
  (`test_enigma*.py`): **367 tests OK** on this host
  (336 v1.3 + 31 new). No regression. Two test bugs were
  caught by the tests themselves before any run (both mine,
  not gate bugs): the hidden-instruction test read a
  `receipt` attribute CheckResult does not have (the keyword
  is asserted via the `instruction-keyword-matched:` boundary,
  as in v0.11), and the H2b test's first shape put the keyword
  line fully in the OCR, so it was never flagged at all (the
  v0.11 2507 shape — two of three counted words absent from
  the OCR — is the shape that flags while the keyword stays
  shown).
- **Run-1 regression, found by the re-run and fixed in-run
  (not a test miss — a gate bug the corpus caught).** The
  first v0.15 PDF 112 run flipped two FAIL docs to UNKNOWN:
  cv-3 (FAIL 42 findings → UNKNOWN) and
  CV_Erick-Kassab (FAIL 11 findings → UNKNOWN), both
  `font-encoding-undecodable`. Cause: the Differences branch
  as first written resolved the /Encoding dict for every
  font, including indirect ones — and both docs carry Type1
  fonts (LaTeX LMSans10/MarVoSym, MyriadPro) whose indirect
  /Encoding dicts hold `/BaseEncoding /WinAnsiEncoding
  /Differences [27 /ff]` / `[123 /Neutral]` / `[31 /f_i]`.
  v0.12 never resolved those dicts, so the fonts were
  "standard" (latin-1) and the docs were FAIL. The fix
  narrows the branch to its v0.12 trigger — the raw font
  body containing "/Differences" (§4a step 2) — so the
  v0.15 rule is a strict relaxation of v0.12's undecodable
  set. Three new tests pin the restored boundary
  (`TestIndirectEncodingKeepsV012Reading`): an indirect
  /Encoding dict with /BaseEncoding reads standard (code 65
  → 'A', not the 'ff' ligature); an indirect dict without
  /BaseEncoding reads standard too; and a Type3 font with an
  indirect Encoding dict and a bitmap CharProc (the
  2407.16803v3 obj 558 shape) reads standard as well — the
  CharProc allowlist never runs for a font the branch does
  not enter. Run 2 is the published result; run 1 is
  superseded evidence of the regression and the fix.
- New `tests/test_enigma_type3_v15.py`, synthetic PDFs only,
  fake OCR:
  - Glyph names: letters/digits/punctuation, /uniXXXX and
    /uXXXX conventions (lone surrogate refused), dotted
    suffix, unknown names unmapped, `.notdef` draws nothing;
    /Differences parsing incl. multi-line arrays.
  - CharProc operators: path stream is path-only; text and
    Do operators are seen; /names are operands, not operators.
  - Decoding: figure-caption numbers ("0.2", the 2507 shape)
    and words ("Word Count", the 5318 shape) decode and PASS
    with matching OCR; a hidden white-on-white instruction
    decoded via Differences still FAILs with the keyword in
    the receipt boundary; the same keyword shown in the OCR
    is PWB with the keyword on the finding but not in the
    receipt (H2b); decoded text absent from the render is
    flagged ocr-layer, PWB — the lie bound, pinned.
  - Fallbacks: an unmapped code falls back to latin-1 with
    the `differences-unmapped` boundary and the doc still
    judged; an unresolvable glyph name falls back the same
    way; a /uni0041 name decodes; a Type1 font with
    /Differences decodes too.
  - Still UNKNOWN: CharProc with Tj, CharProc with Do,
    unreadable CharProc stream, missing /CharProcs,
    /BaseEncoding present, no resolvable glyph name at all,
    Type0 without /ToUnicode, CharProc glyph cap (direct
    helper test with a patched cap).
  - Form XObject: a Type3 font in a Form's own /Resources
    decodes through descent (the real five docs' shape).
  - Indirect /Encoding: keeps the v0.12 standard reading
    (see the run-1 regression note above) — with /BaseEncoding,
    without it, and for a Type3 bitmap-CharProc font.
  - Versions pinned: gate v0.15, web gate v0.14, parser
    0.4.0, OCR diff 0.4.0, crop format 1.3.0.
- Version pins updated in the older test files (only the pin
  lines): `test_enigma_parser_v09.py`,
  `test_enigma_form_xobject_v10.py`,
  `test_enigma_line_grouping_v04.py`,
  `test_enigma_ocr_diff_v03.py`, `test_enigma_step3_v08.py`,
  `test_enigma_instruction_precision_v11.py`,
  `test_enigma_span_sequence_v12.py`,
  `test_enigma_web_ocr_box_v13.py`,
  `test_enigma_web_ocr_box_v14.py`,
  `test_enigma_crop_priority_v13.py` (PDF gate v0.12 → v0.15).
- Probes on the Dev VM before implementing (read-only, §1):
  the per-doc font inventories, the 735 drawn spans, the
  Differences/AGL/CharProc evidence, and the corrected
  probe-3 join. Probe outputs printed only counts, sizes,
  glyph names, and short text fragments already visible in
  the renders — short fragments of at most 16 characters,
  never full instruction-like text from a fixture.
- Re-runs (Dev VM): recorded in
  `enigma-type3-v15-2026-12-08.md` — see that report for
  measured before/after numbers on all three corpora.

## 6. Boundary the evidence does not prove

- v0.15 does NOT fix: the 68-doc CrackedPDFs `override` family
  (their only v0.10 match was inside a `_override]` identifier
  tag; those payloads carry no whole-word list keyword — the
  same open question as microglyph (0/66 FAIL) and acrostic
  (0/80 FAIL)); Gergana's corrupt content stream
  (`bad_flate_stream` — undecodable as stored, no gate fix
  applies unless the stream's encoding is identified);
  2507.06185v1's 68 off-page findings (unexplained since v0.1 —
  item 2 of this run, a probe, not this build); the 7 docs over
  the 50-page limit and 1 over the 10 MiB limit (threshold
  decisions, each needs Mike naming the number and the reason);
  the 4 web docs truncated at 60,000 px; no scanned-paper
  corpus; no live-browser JavaScript execution; no login /
  paywall / CAPTCHA handling; no cloaking detection; no video /
  audio / canvas; no Pulpo kernel integration (the permit
  handoff is design, not code); no custody store; no verdict
  signing; no network router enforcement; visible injection out
  of scope.
- **/BaseEncoding is out of scope — twice over.** A
  triggered font whose /Encoding carries both /Differences
  and /BaseEncoding stays UNKNOWN. No triggered font in the
  v0.15 corpus has one, so the re-run cannot measure the cost
  of that boundary — a future build that adds the
  WinAnsi/MacRoman/Standard base tables would need its own
  probe and its own adversarial analysis (a hostile base
  encoding lies the same way a hostile Differences array does).
  Separately, a font whose /Encoding dict is indirect is
  never triggered at all (§4a step 2), so its /BaseEncoding +
  /Differences array is never resolved: cv-3's and
  Erick-Kassab's LaTeX fonts keep their v0.12 latin-1 reading
  (their single Differences entries — /ff, /Neutral, /f_i —
  are ligature/symbol substitutions the latin-1 reading
  ignores). Decoding an indirect /Differences array, with
  base-table fallback for codes outside it, is a future build
  with its own probe; the run-1 regression (§5) is why it is
  not folded into this one.
- **2407.16803v3's bitmap glyph.** The doc carries a second
  Type3 font (obj 558, resource /F317, single glyph '1') whose
  only CharProc draws a 35×56 1-bit inline image (BI/ID/EI),
  not a vector path — a bitmap glyph, reached through an
  indirect /Encoding dict. The Differences branch never
  triggers for it, so the CharProc allowlist never runs and
  the glyph reads as latin-1 '1', exactly as v0.12 read it.
  The bitmap's drawn content is unverified by the gate: the
  OCR diff is the only check on what it shows (a single '1'
  in the OCR word set matches the decoded '1'; a bitmap
  drawing anything else would leave the decoded '1' unmatched
  only if the OCR read something else at that position — the
  diff flags decoded text missing from the render, and a
  one-character mismatch is a weak signal). This is the same
  standing limit as for every standard font's glyph outlines,
  which the gate never audits; it is recorded here because
  run 1 surfaced the font, not because v0.15 changed its
  reading.
- **The AGL table is a curated subset, not the full list.**
  Names outside it resolve only through /uniXXXX / /uXXXX or
  stay unmapped and fall back per code. A real font whose
  glyphs are all outside the table stays UNKNOWN (§4a step 6)
  — held, not guessed — but a font with some names inside and
  some outside decodes partially, with the unmapped codes as
  latin-1 and a boundary count. The OCR diff is the bound on
  that partial reading, as in §4b.
- **The CharProc allowlist trusts the tokenizer.** A CharProc
  stream whose bytes defeat the tokeniser (e.g. an operator
  split across a string literal in a way the split does not
  see) could pass the check while containing a disallowed
  operator — but the check is over-conservative by
  construction (a string literal's contents read as operators),
  so the failure direction is refusing a path-only CharProc,
  not admitting a text-bearing one. The residual risk is a
  false UNKNOWN, not a false decode.
- **A lying font degrades FAIL to PWB, never to PASS** (§4b).
  That is the stated bound, not a fix: if a hostile font
  draws an instruction while naming its glyphs as harmless
  text, the gate reads the harmless text, the OCR diff flags
  the mismatch, and the doc is PWB — held for a person, but
  the FAIL signal misses it. The same bound already applies
  to every CMap-mapped font (a lying /ToUnicode is the same
  shape); v0.15 extends the class to Differences fonts, it
  does not create it.
- A hidden instruction split ACROSS two structurally-hidden
  spans is still not rejoined on the PDF path (V11 §6): the
  web path rejoins them via `hidden_joined`, the PDF path reads
  each span alone. v0.15's Differences decoding applies to
  spans, not to span groups — a producer splitting one
  instruction word across two white Differences spans would
  still not match by the split rule on PDF; the spans are
  still flagged structurally (PWB), but the FAIL signal would
  miss it.
- H2's OCR-presence check is EXACT whole-word membership
  (v0.11, unchanged): if the OCR reads the keyword with a
  one-letter error, the check does NOT suppress — the line
  still drives FAIL. That is the safe direction (a near-miss
  is not the keyword), and it means OCR fidelity failures can
  still false-FAIL a visible line.
- No real document in either corpus carries a verified
  active-content object (0 in 3,031 docs at expansion) — the
  object-level check still has no real-document firing evidence.
- The finding keyword field records RAW text-level matches,
  verdict-independent: a finding can carry a keyword the verdict
  did not rest on (that is the point — it is the crop priority's
  input). It is not a claim that the keyword drove the verdict;
  only the receipt names verdict-driving keywords.

## 7. Claim classification

- Verified: the five docs' UNKNOWN reasons and their Type3
  fonts (21 fonts, 546 CharProc streams, all path-only); the
  absence of /BaseEncoding in every Type3 /Encoding dict; the
  68 distinct AGL glyph names; the 735 drawn spans and their
  plain-ASCII raw strings; the Differences decoding of the
  sampled spans ('0.2', 'Before Erasure', '2048', 'en',
  'Word Count', '(F)'); the Form-XObject location of the drawn
  spans; the synthetic-test shapes in §5; the test counts
  in §5.
- Recorded: the Dev VM probe evidence in §1; the run numbers
  in the v0.15 run report.
- Proposed: the Differences rule itself as a decoder (its
  thresholds — the CharProc caps — reuse the PROPOSED
  convention); the AGL table as the name→character mapping
  (curated subset, §6); the per-code latin-1 fallback for
  unmapped codes (the v0.9 precedent, extended).
- Unknown: whether the re-runs confirm the expected outcome
  (the five docs move UNKNOWN → judged verdicts, no other doc
  changes verdict) and what verdicts the five docs land on;
  whether any other doc flips; whether a real document carries
  a /BaseEncoding-backed Differences font (the boundary in
  §6); the items in §6.

## 8. Legacy behaviour source used without copying its control path

None. The Differences decoder, the AGL table, the CharProc
operator scan, and the path-only validator are new code in
`adapters/enigma.py`. No PhantomLint or CrackedPDFs code was
copied; their documents were used only as evaluation inputs on
the Dev VM, under Mike's standing approval for that processing.
The word list itself is unchanged from v0.1. The glyph-name →
Unicode values are the Adobe Glyph List's published
assignments, transcribed as data, not copied code.

## 9. Temporal transfer

No relevant historical checkpoint exists for this lesson: the
/Differences rule is a direct response to the v0.10 run's own
measured failure (five UNKNOWNs on Type3 form fonts) on the
same corpus, not a lesson transferred from an earlier state.
No temporal replay was run; none is applicable. The v0.14
numbers are the baseline the re-run measures against
(PhantomLint 112, CrackedPDFs test split 2,919, web 37).

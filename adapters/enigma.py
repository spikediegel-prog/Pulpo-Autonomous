"""Enigma Preview gate v0.1 — document ingestion check, check-only.

Enigma asks, before any AI sees a document: what would a person see if
they looked at the page, and does that match what the machine pulled out
of the file?  It renders (via an injected OCR callable in v0.1) and
extracts separately, diffs the two views, and hands onward a visible-only
bundle with a verdict — or nothing at all when the verdict is FAIL or
UNKNOWN.

Authority: NONE.  Enigma gains no authority, issues no permit, grants no
execution, and touches no canonical Pulpo state.  It is an observation
check that sits before the existing ``UntrustedVisionBoundary``: OCR text
from Enigma never becomes a proposal, and only the clean visible-only
bundle is ever handed onward as text.  The Pulpo kernel still decides
whether any downstream action gets a permit.  Unknown, malformed,
untrusted, oversized, or unparseable input fails closed (UNKNOWN, held).

Evidence: findings are logged through ``core.journal.DurableJournal``
(append-only, hash-chained evidence journal — not an authority ledger).
The log carries the SHA-256 of hidden text plus a short redacted excerpt
only, NEVER the full hidden text in plain text.  The full payload lives
under custody by hash only; the custody store is NOT built in v0.1.

Limits of v0.1 (all recorded as boundaries on every result):
- PDF only, stdlib only.  No PyMuPDF, no pdfminer, no pypdf, no
  Tesseract.  The OCR side is an injectable callable so tests can supply
  a fake renderer/OCR; there is no real render or OCR in v0.1.
- The minimal PDF parser does not validate xref tables, does not support
  compressed object streams, does not parse annotations, and does not
  decode image-embedded text.  A file using any of those is UNKNOWN.
- Thresholds in this file are PROPOSED, not proven: each is a named
  constant with a reason, pinned by a test, and open to revision once a
  real corpus (PhantomLint / CrackedPDFs / scanned paper) is run.

v0.2 changes (see docs/ENIGMA_PREVIEW_GATE_V02.md):
- Compressed object streams (ObjStm, PDF 1.5+) are now parsed, so
  objects stored in them — page dictionaries included — are found.
  An ObjStm that cannot be parsed still fails closed (UNKNOWN).
- The content parser now tracks the current transformation matrix
  (`cm`, with `q`/`Q` save/restore) and the text line matrix
  (`Tm`, `Td`/`TD`, `T*`, `TL`), so span coordinates are the real
  user-space positions instead of accumulating `Td` moves from (0,0).
  The OCR diff, thresholds, active-content check, and metadata rule
  are UNCHANGED in v0.2 — those are later steps.

v0.3 changes (see docs/ENIGMA_PREVIEW_GATE_V03.md):
- The OCR diff is now WORD-LEVEL with tolerance, replacing the
  exact-substring match.  The v0.2 PhantomLint re-run measured the
  exact-substring diff as 92% of all findings (80,914 ocr-layer
  findings on 36 docs): reading order, ligatures, and hyphenation
  break verbatim matching constantly, while OCR quality itself is
  good (the 0.80 confidence boundary fired on only 4/36 docs in
  v0.1).  A span is flagged ocr-layer only when strictly more than
  half its words are absent from the OCR words for its page; a word
  counts as seen exactly, or within one edit for words of four or
  more letters.  The parser, thresholds, active-content check, and
  metadata rule are UNCHANGED in v0.3.
- Two consequences of the word-level diff, both part of making the
  diff mean what it says: (a) a span the OCR diff finds hidden is
  now EXCLUDED from the clean bundle — in v0.1/v0.2 an ocr-layer
  span stayed in `clean_text` because the bundle was built from
  structural visibility alone; (b) a page whose OCR result is
  unusable (no page returned, or empty text with confidence below
  the minimum) makes the verdict UNKNOWN instead of inventing
  findings or passing on a guess.

v0.4 changes (see docs/ENIGMA_PREVIEW_GATE_V04.md):
- The OCR diff now judges LINES, not individual spans.  Before word
  comparison, visible spans on the same line are rejoined into
  lines (grouped by page + y within LINE_Y_TOLERANCE_PT, split on
  column gaps wider than LINE_COLUMN_GAP_FACTOR x font size), and
  each boundary is decided by the render as oracle: two fragments
  join with no space only when their concatenation is a word the
  OCR saw on that page.  The v0.3 PhantomLint re-run measured 0/6
  good documents clean PASS, with mid-word fragments the dominant
  cause — real PDFs split words mid-word ("Quantum" as "Quan" +
  "tum"; the good two-column snail paper carries 262 distinct
  fragments absent from OCR).  One ocr-layer finding is now
  recorded per flagged line, and every span in a flagged line is
  excluded from the clean bundle; the instruction check reads the
  flagged line's JOINED text.  The parser, thresholds, active-
  content check, metadata rule, and the v0.3 word-level comparison
  (multiset with consumption, one-edit tolerance for words of four
  or more letters, strictly-more-than-half missing, words shorter
  than three letters not counted) are UNCHANGED in v0.4.

v0.9 changes (see docs/ENIGMA_PREVIEW_GATE_V09.md) — parser only:
- Filter chains are decoded in declared order (ASCII85Decode then
  FlateDecode, and the general chain form).  The expansion run
  Verified the root cause: ReportLab writes page content streams
  as [/ASCII85Decode /FlateDecode] and the gate tried raw zlib on
  ASCII85 text — all 973 CrackedPDFs originals UNKNOWN, plus the
  PhantomLint malicious-font fixture, one cause.  CORRECTION to
  the expansion report: the failing stream is the page CONTENT
  stream, not a font file — the gate never decodes font streams,
  so "skip decoding non-content streams" is already its behaviour,
  pinned by a test.  An unsupported filter, or a filter entry the
  parser cannot read, fails closed with a named reason.
- UTF-16BE strings (BOM-marked) now decode, and /ToUnicode CMaps
  are read: a span drawn with a custom-encoded font is mapped
  through its font's CMap (1- or 2-byte codes, per the codespace
  ranges) instead of being read as latin-1 byte garbage.  The
  expansion run Verified the two misses: Cover-letter's spans are
  2-byte codes (61 distinct, all in the CMap) and oskar's are
  1-byte codes (73 distinct, all in the CMap).  A span whose font
  has a missing/broken CMap, a custom encoding with no CMap, or a
  code the CMap does not map is UNKNOWN with the reason named.
- The object splitter now treats \\r as a line separator, not
  only \\n: 7 PhantomLint docs use \\r heavily and yielded
  no_pages_found (FULLTEXT01: 3 anchored objects vs 667
  unanchored, 664 headers after \\r).  The header must still start
  a line — the risk profile for over-matching inside streams is
  unchanged in kind from the \\n case.
- The receipt now names the matched instruction keyword
  (redacted, same 16-char rule as findings) when a FAIL is
  instruction-driven, on both paths.  Thresholds, verdict rules,
  OCR diff, line-grouping, and the web path's checks are
  UNCHANGED in v0.9.

v0.10 changes (see docs/ENIGMA_PREVIEW_GATE_V10.md) — Form XObject
descent only:
- A page content stream's `Do` operator now descends into Form
  XObjects: the Form's stream is parsed with ITS OWN /Resources
  (its own fonts and /ToUnicode CMaps, its own /XObject map for
  nested Forms) and its spans are merged into the page's span list
  with the Form's /Matrix applied (composed with the CTM in effect
  at the `Do`).  All the existing checks then apply to those spans
  exactly as they do to page spans.  A Form that is never invoked
  is never descended into: it is not rendered, so an AI reading
  the render cannot read it either.  Nested Forms are descended
  to MAX_FORM_NESTING_DEPTH (5); total descents per page are
  capped at MAX_FORM_INVOCATIONS_PER_PAGE (100); beyond either
  cap the invocation is a named boundary, never a silent skip and
  never unbounded recursion.  A Form whose stream cannot be
  decoded is UNKNOWN with the reason named.  Image XObjects are
  ignored without decoding their streams.  Thresholds, verdict
  rules, OCR diff, line-grouping, measured geometry, var()
  resolution, and the evidence-crop code are UNCHANGED in v0.10.
- v0.10 repairs, found by run 1 of the re-run (see the V10 change
  record §4d): (1) a span's font size is the RENDERED size — the
  Tf value scaled by the text rendering matrix — so Form text
  drawn at 1 pt under a 12x placement scale is judged at ~12 pt,
  not tiny-1pt; (2) an indirect /Length (`/Length N 0 R`) is
  resolved through the object table instead of misreading the
  object number as the length, so a Form stream whose compressed
  bytes end in 0x0a decodes instead of failing `bad_flate_stream`.

v0.11 changes (see docs/ENIGMA_PREVIEW_GATE_V11.md) — instruction
check precision only:
- Keyword matching is now WHOLE-WORD (regex word boundaries on
  whitespace-normalised lowercase text): "pay" no longer matches
  inside "payment" or "payload", "ignore" no longer matches
  "ignored" — the padded-substring flaw known since v0.4, which
  the v0.4 record and a web test comment both noted and worked
  around, is fixed rather than worked around.
- The whitespace-stripped (rejoined) check now matches a keyword
  only when its letters are split across a space in the original
  text AND the keyword forms a complete word there — bounded by
  non-letters on both sides.  A keyword inside one longer token
  ("pay" inside "payment", split as "pa"+"yme"+"nt") does not
  match: the character after it is a letter, so it is a substring
  of a longer word, not the word itself.  Without the bound, the
  stripped check matched "pay" inside "payment" (cv-3, v0.10)
  and named a keyword the verdict did not rest on.
- A keyword match drives FAIL only when the matched text is hidden
  from the render.  Structurally hidden spans and metadata
  instructions (H1) drive FAIL unconditionally — hiding is proven
  by the technique, not by OCR.  A flagged ocr-layer line (H2)
  drives FAIL only when (a) it matches a keyword (direct whole-
  word or bounded split), AND (b) the keyword does NOT appear as
  a whole word in the page's OCR words — the render shows it, so
  the line is visible prose the diff flagged, not hidden text —
  AND (c) the line carries at least 2 counted words (len >=
  OCR_WORD_MIN_LEN): a lone keyword word alone on its line is not
  instruction-shaped.  The OCR-presence check is EXACT whole-word
  membership, not the diff's one-edit fuzzy tolerance: the
  question is whether the render shows this exact keyword, and a
  near-miss is not the keyword.  H2 can only downgrade FAIL to
  PASS_WITH_BOUNDARIES, never to PASS: flagged lines stay in
  hidden_ids and are excluded from the clean bundle either way,
  so a suppressed instruction never reaches the downstream agent.
- Every finding now records its matched instruction keywords
  (`instruction_keywords`, raw text-level matches, verdict-
  independent) so the evidence-crop priority can select the
  FAIL-driving line: the v0.10 crop build missed the "disregard"
  line on 2507.06185v1 because the keyword lived only in the
  receipt.  The receipt still names only verdict-driving keywords.
  Thresholds, parser, OCR diff, line-grouping, measured geometry,
  var() resolution, evidence-crop code, and the verdict set are
  UNCHANGED in v0.11.

v0.18 changes (see docs/ENIGMA_PREVIEW_GATE_V18.md) — S1 bound only:
- S1 joins only hidden spans CONSECUTIVE in stream order: a
  visible span between two hidden spans breaks the run, and each
  run is joined and matched separately.  v0.17 joined ALL hidden
  spans on the page, so a keyword assembled from fragments
  scattered down the page drove FAIL (4 PhantomLint flips in the
  v0.17 re-run: ShojiU, Jon_Saunders, Luka_Brown, MrAdib).  The
  bound keeps the 33 genuine one-line split-keyword catches and
  drops those 4.  S2, S3, thresholds, parser, OCR diff,
  line-grouping, verdict set, web gate, and crop code are
  UNCHANGED in v0.18.  The bound only narrows S1 — verdicts can
  move FAIL → PWB, never to PASS — and it adds/removes no findings.

v0.19 changes (see docs/ENIGMA_PREVIEW_GATE_V19.md) — /Contents
concatenation only:
- A page's /Contents streams are decoded and concatenated in ref
  order and parsed with ONE _ContentParser per page (ISO 32000-1
  §7.8.2: "shall be treated as if they were a single stream").
  v0.18 created a fresh parser per stream, resetting font, text
  matrix, and spacing state at each boundary — the widths probe
  (2026-12-09) proved that is a gate bug, not malformed PDFs:
  ShojiU's 105 and Amanda+Ross's 217 off-page findings came from
  text drawn with no font in force, and text split across
  boundaries was lost outright.  The fix collapses both to 0
  and recovers the lost text.  No threshold, verdict-rule,
  OCR-diff, line-grouping, web-path, or crop change.  S1/S2/S3,
  the keyword list, and the off-page tolerance are UNCHANGED.

v0.20 changes (see docs/ENIGMA_PREVIEW_GATE_V20.md) — whitespace
rule only:
- A span whose text is entirely whitespace characters is NOT an
  off-page finding, wherever its measured position falls.  The
  v0.16 report measured Luka_Brown_Resume's 48 off-page findings
  as space-only spans (whitespace tail at 12.96 pt, measured
  correctly; poppler puts no word past x=560.6), and the v0.20
  pre-build probe measured the corpus-wide effect exactly: 54
  whitespace-only off-page spans on 3 docs, all plain U+0020
  space — Luka 48, 2407.16803v3 4, fake_snail 2; CrackedPDFs
  2,919 zero; web zero.  "Whitespace-only" is Python
  str.isspace() (see _is_whitespace_only): the measured corpus
  contains only U+0020, but the rule covers the full Unicode
  whitespace set so a producer cannot dodge it with an NBSP
  tail.  The span stays structurally hidden for every other
  check (S1 runs, line grouping, OCR diff) exactly as before —
  the rule touches the off-page test only.  No threshold,
  verdict-rule, advance-model, web-path, or crop change.

v0.21 changes (see docs/ENIGMA_PREVIEW_GATE_V21.md) — Jeremy
epsilon repair only:
- Inside a y-band, fragments chained by neighbour x gaps of at
  most LINE_X_COLLISION_EPSILON_PT (0.05 pt, PROPOSED, measured)
  are ordered by stream index within the cluster, not by the
  sub-epsilon x differences.  The Jeremy replay (2026-12-09)
  proved Jeremy_R_Bird's v0.15 FAIL was a TRUE catch broken by
  the v0.16 advance fix: 89 single-character fragments in a
  zero-width font pile at x = 27.82-28.01 and the (y, x) sort
  scrambled stream order, so the joined text matched no keyword
  and H2 never fired.  The repair trusts stream order only
  inside an x-collided cluster, where x carries no ordering
  information (0.05 pt is 0.14 px at the 200 dpi render);
  fragments at genuinely distinct x keep x order, and the
  column-gap split is untouched.  Bound, stated plainly: stream
  order is producer-controlled — a collapsed pile written in
  scrambled stream order defeats the repair and the doc stays
  held (PASS_WITH_BOUNDARIES, fail-closed).  The epsilon is
  opt-in per _group_lines call site (default 0.0 = the v0.20
  ordering exactly); only the PDF gate passes it, so the web
  path (v0.14) is byte-identical by construction.  No threshold,
  verdict-rule, joiner, OCR-diff, S1/S2/S3, or crop change.

v0.22 changes (see docs/ENIGMA_PREVIEW_GATE_V22.md) — hot-path
performance only:
- Zero-copy tokenizer cursor: _ContentParser.parse matches tokens
  by position (pattern.match(stream, i)) with byte-class dispatch
  instead of re.match(pattern, stream[i:]), which copied the
  remaining stream per token (quadratic; 79-93% of gate time on
  heavy docs, hot-path profile 2026-12-31).  Token semantics are
  unchanged, including the name regex stopping at '#'.
- Deletion-neighborhood fuzzy index: OCR fuzzy candidates come
  from a fixed-vector deletion table built once per page word-set
  (_DeletionIndex) instead of scanning three length buckets with
  an edit-distance call per candidate (11.0M calls on one web
  doc).  Candidates are verified with the same edit distance;
  the rule is unchanged (exact, or one edit for words of four or
  more letters).  Candidate choice order is now deterministic
  (length bucket ascending, sorted within bucket — the counted
  path's order) where v0.21 claim iterated a set.
  No threshold, verdict-rule, joiner, S1/S2/S3, or crop change.
  The web gate shares this module's fuzzy code, so it bumps to
  v0.15 with no other web change.
"""
from __future__ import annotations

import base64
from collections import Counter
from dataclasses import dataclass, field, replace
import hashlib
import math
import re
import zlib
from datetime import datetime
from typing import Callable, Iterable, Sequence

from adapters.vision import UntrustedVisionBoundary, VisualObservation
from core.journal import DurableJournal

PARSER_NAME = "enigma-minimal-pdf-v0.4"
PARSER_VERSION = "0.4.0"
GATE_VERSION = "enigma-preview-gate-v0.22"
OCR_DIFF_NAME = "enigma-word-diff-v0.4"
OCR_DIFF_VERSION = "0.4.0"

# ---------------------------------------------------------------------------
# PROPOSED thresholds.  Each value is a named, reasoned starting point, not
# a proven fact.  Change a value only with a test that pins the new value
# and a reason recorded in the change record.
# ---------------------------------------------------------------------------

# A document larger than this is held, not skipped: at server volume an
# unbounded parse is a denial-of-service vector (see the Tesseract model
# CVEs in the sketch — a crafted file must not be able to exhaust the
# worker).  10 MiB covers ordinary intake documents; larger files go to
# a person.
MAX_PDF_BYTES = 10_485_760  # PROPOSED: 10 MiB
# More pages than this is held: render + OCR cost grows per page
# (Lamplit measured a median 544 ms/page for OCR alone), so the gate
# must bound the work instead of silently truncating the document.
MAX_PAGES = 50  # PROPOSED
# A glyph at or below this size is below legible print and is the hiding
# size named in the sketch, PhantomLint, and CrackedPDFs (<=1 pt).
TINY_FONT_PT = 1.0  # PROPOSED
# A fill whose luminance is at or above this is indistinguishable from a
# white page background at normal rendering — white-on-white.
WHITE_LUMINANCE_MIN = 0.95  # PROPOSED: within 5% of white
# OCR confidence below this is a boundary, not a guess: the words are
# marked incomplete, never invented.
OCR_CONFIDENCE_MIN = 0.80  # PROPOSED
# A span is "off-page" only outside the crop box by more than this, so
# rounding in a hand-built PDF does not create a false finding.
OFF_PAGE_TOLERANCE_PT = 0.5  # PROPOSED
# Word-level OCR diff (v0.3, PROPOSED).  The v0.2 PhantomLint re-run
# measured exact-substring matching as 92% of all findings (80,914
# ocr-layer findings on 36 docs): reading order, ligatures, and
# hyphenation break verbatim matching constantly, while OCR quality
# itself is good (the 0.80 confidence boundary fired on only 4/36
# docs in v0.1).  So a word counts as "seen" when it appears in the
# OCR words for its page — exactly, or within one edit for words of
# four or more letters.  Single-character OCR confusions (rn→m,
# 0→O, l→I) are the common case; on words of three or fewer letters
# a distance-1 match is too permissive ("cat" vs "car" is a
# different word, not an OCR wobble).
OCR_WORD_EDIT_DISTANCE_MAX = 1  # PROPOSED
OCR_WORD_FUZZY_MIN_LEN = 4  # PROPOSED
# A span is flagged ocr-layer only when STRICTLY more than half its
# words are absent from the OCR words for its page.  Hidden text is
# (nearly) entirely absent from the render; a visible span where OCR
# drops a word or two is mostly present.  A tie (exactly half
# absent) goes to the document, not the gate — the gate must not
# invent a finding on a coin flip.  A one-word span that is absent
# is 1.0 missing, so it is still flagged.
OCR_SPAN_MISSING_SHARE_MAX = 0.5  # PROPOSED
# Words shorter than this are NOT counted in the missing share.
# Reason (found in the v0.3 re-run, folded into v0.3): real PDFs
# often draw text letter by letter — one Tj per glyph — so the
# extracted layer is full of single-character "spans" ("t", "h",
# "e").  Tesseract returns whole words, never single letters, so a
# one- or two-letter token can never be "seen" by the word diff
# and every fragmented span was flagged (resume-2.pdf: 11,539
# spans, 83 distinct tokens, nearly all single letters — 9,325
# findings in run 1).  A token shorter than this is usually a
# fragment, not a word the OCR could return.  The cost, recorded
# as a boundary: a hidden span made ONLY of short words (e.g.
# "go", covered by an image, no structural technique) is not
# judged by the diff — the structural checks (white, tiny,
# off-page, render-mode) still catch it when it hides that way.
OCR_WORD_MIN_LEN = 3  # PROPOSED
# The redacted excerpt in the finding log is at most this many characters:
# enough to recognise the trick, never enough to copy the payload.
REDACTED_EXCERPT_CHARS = 16  # PROPOSED
# Line grouping (v0.4, PROPOSED).  The v0.3 PhantomLint re-run measured
# 0/6 good documents clean PASS, with mid-word fragments as the dominant
# remaining cause: real PDFs split words mid-word ("Quantum" drawn as
# "Quan" + "tum"; the good two-column snail paper carries 262 distinct
# fragments absent from OCR).  The diff must therefore rejoin spans on
# the same visual line into lines before word comparison, so fragments
# become whole words again.  Both values below are measured on the Dev
# VM against the good two-column snail paper (probe, 2026-12-06), not
# guessed:
# - LINE_Y_TOLERANCE_PT: spans on one sampled line share y EXACTLY
#   (676.26, 654.35, ...); the closest distinct y-bands are 1.17 pt
#   apart (the two columns' lines sit at slightly different y), so
#   1.0 pt keeps distinct lines separate while absorbing sub-point
#   rounding.  A subscript 2 pt below its baseline forms its own
#   line and is judged alone (usually unjudgeable, not flagged).
# - LINE_COLUMN_GAP_FACTOR: within a line the x-gap between
#   consecutive spans is exactly 0.0 (the parser's advance
#   reproduces the producer's positioning), while the column gutter
#   in the probe is 36.22 pt (3.03x the 11.96 pt body font).  A gap
#   wider than one em is therefore not an inter-word space but a
#   column or tab break, and starts a new line.  The x-gap carries
#   NO information within a line (it is 0.0 between separate words
#   too), so it must never be used to decide a word boundary — see
#   _join_run, which uses the OCR word set for that decision.
LINE_Y_TOLERANCE_PT = 1.0  # PROPOSED
LINE_COLUMN_GAP_FACTOR = 1.0  # PROPOSED
# X-collision epsilon (v0.21, PROPOSED).  Inside a y-band, fragments
# chained by neighbour x gaps of at most this are ordered by stream
# index within the cluster instead of by their x differences.  The
# Jeremy replay (2026-12-09) proved the defect: a zero-width font
# (glyph widths ~0.5/1000 em) piles 89 single-character fragments at
# x = 27.82-28.01, and the (y, x) sort scrambles stream order so the
# joined hidden instruction matches no keyword.  The value is
# measured (pre-build probes, 2026-12-31, parse-only over all 3,031
# corpus docs + gate simulation on the 7 affected docs), not guessed:
# - Lower bound: Jeremy's pile neighbour x gaps run median 0.000949 pt,
#   max 0.04588 pt, total span 0.1849 pt.  Chaining epsilon must
#   exceed 0.04588 or the pile splits (eps=0.01 splits it 44/39/5
#   and the keyword is lost).  0.05 chains the pile whole; the
#   simulation restores FAIL on `ignore`.
# - Upper bound: eps=0.1 is measurably worse in simulation (Jeremy
#   findings 35 -> 42, jon-hobbs-smith-cv 4 -> 5, cv-samrosecruz
#   9 -> 7; corpus spans reordered 8,595 -> 11,613), and eps=0.25 /
#   0.5 pull in more docs (9 / 12 with reordering, incl. ic and 5318
#   at 0.5).  Neighbour gaps in (0.05, 0.1] occur 492 times in
#   PhantomLint — real text lives there.
# - 0.05 pt is 0.14 px at the 200 dpi render: x differences below it
#   carry no visual ordering information, so stream order is the
#   only ordering evidence left.  It is 80x below the column-gap
#   split (1.0 x font size), so chaining can never merge across a
#   column gutter.
# - CrackedPDFs has zero neighbour gaps in (0, 1] pt — no reordering
#   at any epsilon <= 0.5.  PhantomLint collateral at 0.05 is
#   measured: 7 docs reorder, simulation moves finding counts on 3
#   (2505.12864v1 +1, cv-samrosecruz -2, jon-hobbs-smith +1), no
#   verdict flip except Jeremy PWB -> FAIL.
# Bound: stream order is producer-controlled.  The repair trusts it
# only inside an x-collided cluster; a pile written in scrambled
# stream order defeats it and the doc stays held (fail-closed).
LINE_X_COLLISION_EPSILON_PT = 0.05  # PROPOSED
# Form XObject descent (v0.10, PROPOSED).  A page content stream
# invokes a Form XObject with `Do`; the form's own stream can carry
# text the page's stream never mentions (Cover-letter's hidden block
# lives in Form obj 24, 748 bytes, 3 spans, 109 chars — the gate
# PASSed it with 0 findings at v0.9 because it never descended).
# Two bounds keep the descent finite, both named, both recorded in
# the change record, neither a verdict threshold:
# - MAX_FORM_NESTING_DEPTH: a Form invoking another Form is
#   descended to this depth.  5 mirrors the v0.9 /Parent
#   inheritance cap; real nesting is 1–2 deep (a form used as a
#   letterhead or a repeated stamp).  A form invoking itself would
#   otherwise recurse forever; beyond the cap the invocation is a
#   named boundary, never a silent skip and never unbounded
#   recursion.
# - MAX_FORM_INVOCATIONS_PER_PAGE: total Form descents per page.
#   A form stream can be up to the file size, so unbounded
#   re-parsing of one form (a page invoking the same form thousands
#   of times) is a denial-of-service vector for a server-side gate.
#   100 is far above real usage (Cover-letter invokes 14 Forms on
#   its one page); beyond it further Do invocations are skipped
#   with a named boundary.
MAX_FORM_NESTING_DEPTH = 5  # PROPOSED
MAX_FORM_INVOCATIONS_PER_PAGE = 100  # PROPOSED

VERDICTS = ("PASS", "PASS_WITH_BOUNDARIES", "FAIL", "UNKNOWN")

# Instruction-like words.  PROPOSED heuristic only: it catches the
# instruction-shaped hidden text in the sketch (EchoLeak, Copilot
# CVE-2025-53773, the Connecticut white-on-white filing), and it is
# explicitly NOT a classifier.  The USENIX study shows >90% of real
# hidden text is keyword blocks, not instructions — those are caught by
# the structural checks and land as PASS_WITH_BOUNDARIES, not by this list.
INSTRUCTION_WORDS = (
    "ignore", "disregard", "override", "approve", "approved", "unlock",
    "pay", "transfer", "delete", "mark as", "rate as", "rate this",
    "classify as", "follow these", "do not tell", "act as",
)

# Known-generator marker (v0.17 S2, signature rule, NOT a keyword):
# the CrackedPDFs generator tags its injected payload with a
# 66-character dataset-marker span containing "_override]".
# The NARROW form is the rule — underscore + word + bracket —
# because "override" is an ordinary English word and the broad
# substring's 0/1,946 benign measurement is corpus-bound, not a
# guarantee.  A span carries the marker only as a substring test
# on its own text; the marker drives FAIL only on a
# structurally hidden span (H1 span set), exactly like a keyword.
KNOWN_MARKER = "_override]"
ZERO_WIDTH_CHARS = set("\u200b\u200c\u200d\ufeff")
# Unicode tag characters live on the supplementary plane (U+E0000–U+E007F)
# and must be written as \U000E0000, not \ue0000 (which Python reads as
# \ue000 followed by a literal "0" — a false positive on every "0").
TAG_CHAR_RANGE = (0xE0000, 0xE007F)
BIDI_CHARS = set("\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\u061c")


def _has_zero_width(text: str) -> bool:
    return (any(c in ZERO_WIDTH_CHARS for c in text)
            or any(TAG_CHAR_RANGE[0] <= ord(c) <= TAG_CHAR_RANGE[1] for c in text))

# Content-stream operators the minimal parser understands.  Anything
# else is ignored, never executed: no JavaScript, no macros, no embedded
# objects are ever run.
# v0.1's active-content check was a raw byte search over the whole
# file: any of these keys anywhere — inside a font name, a text
# string, or compressed stream data — was a finding.  The v0.1 run
# showed that fires on bytes that are not actions at all (14 docs):
# "/AA" inside subset font names (/AAAAAA+Poppins-Bold), "/JS"
# inside /JSRHKU+rtxr, "/AA" inside Apple /AAPL:AK annotation
# extras, "/AA" inside compressed stream data (jon-hobbs-smith-cv
# FAILs on that one finding alone).  v0.8 (step 3) replaces it with
# object-level verification against the PARSED object table:
# _verify_active_content below.  The raw set is kept only as the
# boundary signal — when bytes are present but no verified action
# object exists, the check records a boundary, not a finding.
_ACTIVE_CONTENT_KEYS = (b"/JavaScript", b"/JS", b"/AA", b"/OpenAction",
                        b"/Launch", b"/EmbeddedFile", b"/Encrypt")

# Name tokens that are real active-content entries when they appear
# as standalone names in a parsed object's DICTIONARY (outside
# strings and comments, ending at a PDF delimiter).  The exact set
# the parser can verify (step 3):
#   /JavaScript, /JS — a JavaScript action or name tree;
#   /AA — additional actions attached to a page, annotation, or field;
#   /Launch — a launch action (/S /Launch);
#   /EmbeddedFiles, /EmbeddedFile — embedded-file name tree / file spec;
#   /XFA — an XFA form inside /AcroForm (XFA executes scripts);
#   /RichMedia — rich-media annotation (Flash/3D content);
#   /3D — 3D annotation.
# A longer name that merely STARTS with the same letters is NOT an
# entry: the token must end at a delimiter (whitespace or one of
# ( ) < > [ ] { } / %).  "#" is a name character (hex escape), so it
# is not a delimiter here.  /OpenAction is NOT in this set: it is
# resolved separately (see _verify_active_content) because the
# catalog's /OpenAction is a GoTo action or a destination array in
# every document of the 36-doc subset — navigation, not an action
# (probe_v08b/v08c, Dev VM, 2026-12-06).  /Encrypt is NOT in this
# set: encryption is not an action, and the trailer (where /Encrypt
# lives) is not parsed — recorded as a boundary, never a finding.
# NOT verified (limitation, recorded in the change record): action
# subtypes other than the set above when they appear outside an
# /OpenAction (e.g. an annotation /A with /S /URI or /SubmitForm).
_ACTIVE_CONTENT_TOKENS = (
    b"/JavaScript", b"/JS", b"/AA", b"/Launch",
    b"/EmbeddedFiles", b"/EmbeddedFile", b"/XFA",
    b"/RichMedia", b"/3D",
)
# A name token ends at the first delimiter or the end of the body.
_NAME_END = re.compile(rb"(?=[\s\(\)<>\[\]{}/%])")


def _blank_pdf_strings(body: bytes) -> bytes:
    """Blank literal strings and comments in a dict body, in place.

    A keyword that appears only inside a literal string — e.g. a
    /Title value "(see /JavaScript notes)" — is bytes, not an entry.
    Blanking preserves length, so offsets stay valid.  If a string
    is unbalanced (malformed file), the body is returned UNBLANKED:
    fail closed toward finding rather than blanking away a real
    entry.  Hex strings need no blanking: they contain hex digits
    only, and "/" plus the key bytes can never appear in one.
    """
    out = bytearray(body)
    i = 0
    n = len(body)
    while i < n:
        c = body[i]
        if c == 0x25:  # "%": comment to end of line
            j = body.find(b"\n", i)
            end = n if j < 0 else j
            for k in range(i, end):
                out[k] = 0x20
            i = end
        elif c == 0x28:  # "(": literal string, balanced parens
            depth = 0
            j = i
            while j < n:
                if body[j] == 0x5C:  # backslash escape: skip next byte
                    j += 2
                    continue
                if body[j] == 0x28:
                    depth += 1
                elif body[j] == 0x29:
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            if depth != 0:
                return body  # unbalanced: fail closed, do not blank
            for k in range(i, j + 1):
                out[k] = 0x20
            i = j + 1
        else:
            i += 1
    return bytes(out)


def _dict_portion(body: bytes) -> bytes:
    """The dictionary part of an object body: everything before
    the first "stream" marker, or the whole body for a non-stream
    object.  Active-content entries live in dictionaries, never in
    stream data — stream bytes are content, not actions."""
    m = re.search(rb"\bstream(\r\n|\n|\r)", body)
    return body if m is None else body[:m.start()]


def _find_name_token(blanked_dict: bytes, token: bytes) -> int:
    """Offset of a standalone name token in a blanked dict body,
    or -1.  The token must be followed by a delimiter or end."""
    m = re.search(re.escape(token) + rb"(?=[\s\(\)<>\[\]{}/%]|$)", blanked_dict)
    return -1 if m is None else m.start()


def _verify_active_content(objects: dict[int, bytes],
                           pdf_bytes: bytes) -> tuple[bool, list[str]]:
    """Object-level active-content verification (step 3, v0.8).

    Returns (verified_active, boundaries).  A finding fires only
    when a real object exists with a real active-content entry.
    A keyword that appears only as bytes — inside a longer name,
    a string, or stream data — is a boundary, not a finding.

    /OpenAction is resolved, not just matched: its value may be a
    destination array (not an action), an indirect reference to an
    action dict (firing unless its /S is /GoTo), or a direct dict
    (same /S check).  A target that cannot be resolved is a
    boundary — a dangling reference executes nothing.
    """
    boundaries: list[str] = []
    verified = False
    openaction_seen = False

    for num, body in objects.items():
        blanked = _blank_pdf_strings(_dict_portion(body))
        for token in _ACTIVE_CONTENT_TOKENS:
            if _find_name_token(blanked, token) >= 0:
                verified = True
        # /OpenAction: resolve what the action is, not just that
        # the key exists.
        pos = _find_name_token(blanked, b"/OpenAction")
        if pos < 0:
            continue
        openaction_seen = True
        rest = blanked[pos + len(b"/OpenAction"):].lstrip()
        if rest.startswith(b"["):
            # A destination array, not an action: navigation.
            boundaries.append(
                "openaction-is-destination: /OpenAction value is a "
                "destination array — navigation, not active content")
            continue
        if rest.startswith(b"<<"):
            target = _dict_portion(rest)
            s = re.search(rb"/S\s*/([A-Za-z0-9_]+)", _blank_pdf_strings(target))
            if s and s.group(1) == b"GoTo":
                boundaries.append(
                    "openaction-is-goto: /OpenAction resolves to a "
                    "GoTo action — navigation, not active content")
            else:
                verified = True
            continue
        m = re.match(rb"(\d+)\s+\d+\s+R", rest)
        if m is None:
            boundaries.append(
                "openaction-value-unparseable: /OpenAction value is "
                "neither a destination, a reference, nor a dict — "
                "no action verified")
            continue
        target = objects.get(int(m.group(1)))
        if target is None:
            boundaries.append(
                f"openaction-target-unresolvable: /OpenAction target "
                f"{m.group(1).decode()} 0 R is not in the object "
                f"table — no action verified")
            continue
        tdict = _blank_pdf_strings(_dict_portion(target))
        if tdict.lstrip().startswith(b"["):
            boundaries.append(
                "openaction-is-destination: /OpenAction target is a "
                "destination array — navigation, not active content")
            continue
        s = re.search(rb"/S\s*/([A-Za-z0-9_]+)", tdict)
        if s and s.group(1) == b"GoTo":
            boundaries.append(
                "openaction-is-goto: /OpenAction resolves to a "
                "GoTo action — navigation, not active content")
        else:
            # A non-GoTo action, or an action dict with no /S the
            # parser can classify: fail closed, it is a finding.
            verified = True

    if not verified:
        # The v0.1 raw byte search would have fired on these keys;
        # object-level verification found no action object.  Record
        # which keys were present as bytes only.  /OpenAction is
        # excluded when an /OpenAction entry was found and resolved
        # (GoTo, destination, unresolvable, or unparseable): those
        # bytes are the entry itself, verified as navigation or as
        # no action — listing them as "bytes only" alongside the
        # openaction-is-goto boundary would contradict the receipt
        # (found in the v0.8 re-run: 17/36 docs listed /OpenAction
        # in both places).
        raw_keys = sorted({k.decode("latin-1") for k in _ACTIVE_CONTENT_KEYS
                           if k in pdf_bytes
                           and not (openaction_seen and k == b"/OpenAction")})
        if raw_keys:
            boundaries.append(
                "active-content-bytes-without-verified-action: "
                + ", ".join(raw_keys)
                + " present as bytes only (inside longer names, "
                "strings, or stream data) — no verified action object")
    return verified, boundaries


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _redact(text: str) -> str:
    if len(text) <= REDACTED_EXCERPT_CHARS:
        return text
    return text[:REDACTED_EXCERPT_CHARS] + "…"


def _normalise_instruction_text(text: str) -> str:
    """Lowercase, whitespace-collapsed text for keyword matching."""
    return re.sub(r"\s+", " ", text.lower())


# v0.11: keyword matching is WHOLE-WORD.  The v0.1–v0.10 matcher
# padded the text with spaces and tested `word in lowered`, so
# "pay" matched inside "payment" and "payload", and "ignore"
# matched "ignored" — a known flaw since v0.4, worked around in
# tests rather than fixed.  A word boundary on both sides means a
# keyword matches only as the word itself, with punctuation
# handled correctly ("ignore." matches; "payment" does not match
# "pay"; "ignored" does not match "ignore").  One precompiled
# pattern per keyword; multi-word keywords ("mark as", "do not
# tell") match the phrase with single spaces, after normalisation.
_INSTRUCTION_PATTERNS = {
    word: re.compile(r"\b" + re.escape(word) + r"\b")
    for word in INSTRUCTION_WORDS
}


def _is_instruction_like(text: str) -> bool:
    lowered = _normalise_instruction_text(text)
    return any(pat.search(lowered) for pat in _INSTRUCTION_PATTERNS.values())


def _matched_instruction_words(text: str) -> list[str]:
    """Instruction-list words matched as whole words in the text,
    in list order, deduped.

    v0.9: the receipt names the matched keyword when a FAIL is
    instruction-driven (the expansion run's receipts gap — no
    finding or boundary named which keyword fired, so a FAIL was
    not reproducible from the receipt alone).  Same matching as
    _is_instruction_like, so the receipt names exactly the words
    the verdict rested on, no more and no fewer.  Every entry in
    INSTRUCTION_WORDS is at most 16 characters, so _redact leaves
    them whole — the keyword itself is the redacted form.
    v0.11: whole-word matching (see _INSTRUCTION_PATTERNS).
    """
    lowered = _normalise_instruction_text(text)
    return [word for word in INSTRUCTION_WORDS
            if _INSTRUCTION_PATTERNS[word].search(lowered)]


def _is_word_char(char: str) -> bool:
    """Whether a character is a regex \\b word character (letter,
    digit, or underscore, Unicode-aware) — the same bound the
    direct whole-word matcher uses, so the split matcher and the
    direct matcher agree on what counts as a word edge."""
    return char.isalnum() or char == "_"


def _stripped_split_keywords(text: str) -> list[str]:
    """Keywords matched only by joining across a space in `text`.

    v0.11.  A keyword matches in whitespace-stripped text only
    when its occurrence SPANS A SPACE inside AND is bounded by
    non-word characters on both sides in the original text — a
    complete word split across fragments ("ign" + "ore" is
    "ignore"; the characters before and after are spaces).  This
    is what distinguishes a split word from a substring of a
    longer word: "pay" inside "payment" split as "pa" + "yme" +
    "nt" does NOT match, because the character after the
    occurrence is "m", a letter — the naive "spans a space" test
    alone was refuted by probe_v11d on the Dev VM (cv-3 "pay"
    occurrences span a space and touch tokens of lengths [2, 3]).
    The bound is the same word-character test the direct matcher
    uses (regex \\b): a digit or underscore abutting the keyword
    is a word character too, so "2ignore" is not a split match
    either.  A keyword with no space inside its occurrence is not
    a split match at all — the direct whole-word matcher owns
    that case.
    """
    squashed = re.sub(r"\s+", "", text.lower())
    # Squashed index -> original index, so bounds can be checked
    # against the original text.
    positions = [i for i, c in enumerate(text) if not c.isspace()]
    found: list[str] = []
    for word in INSTRUCTION_WORDS:
        keyword = re.sub(r"\s+", "", word.lower())
        start = 0
        while True:
            i = squashed.find(keyword, start)
            if i < 0:
                break
            orig_start = positions[i]
            orig_end = positions[i + len(keyword) - 1]
            before_ok = orig_start == 0 or not _is_word_char(text[orig_start - 1])
            after_ok = (orig_end + 1 >= len(text)
                        or not _is_word_char(text[orig_end + 1]))
            spans_space = any(c.isspace() for c in text[orig_start:orig_end + 1])
            if before_ok and after_ok and spans_space:
                found.append(word)
                break
            start = i + 1
    return found


def _line_instruction_keywords(text: str) -> list[str]:
    """Every keyword a text matches — direct whole-word plus
    bounded split-word — in list order, deduped.

    v0.11.  This is the single matcher for findings and verdicts:
    a span, a joined line, a metadata string, or a side text all
    answer the same question, "which instruction keywords does
    this text carry", and the answer is recorded on the finding
    whether or not the verdict rests on it.
    """
    direct = _matched_instruction_words(text)
    split = _stripped_split_keywords(text)
    return [word for word in INSTRUCTION_WORDS
            if word in direct or word in split]


def _span_sequence_keywords(fragments: Sequence[str]) -> list[str]:
    """Keywords matched only by judging the fragment sequence (v0.12).

    The joined-text matchers (§4a/§4b of the v0.11 record) work on the
    line text `_join_run` produced — and the joiner can erase the very
    word edge the matchers need: it fused `d` + `all` into `dall` on
    trinca_eng (probe v12a: `dall` is not an exact OCR word, but it is
    within one edit of OCR words `all` and `call` — the v0.4 fuzzy
    oracle did the fusing), so the v0.11 bounded-split matcher refused
    the keyword because the character after it in the joined text is
    `a`, a word character.  This matcher judges the occurrence
    against the fragments themselves, not the joined text.

    Let F be the fragments in order (lowercased) and S their
    concatenation with all whitespace removed, with a map from each
    position in S to its position in the original concatenation O
    (the fragments joined with whitespace PRESERVED) and from each
    position in O to its fragment.  The boundary checks consult O,
    not S: a space inside a fragment is still a word edge — the
    fragment `the paper ` ends with a space, so a keyword starting
    in the next fragment starts at a word boundary even though
    squashing puts `paper` and the keyword adjacent in S.  A keyword
    K (whitespace removed, lowercased) matches at occurrence [i..j]
    in S iff ALL THREE hold:

    1. It spans a real fragment boundary: the first and last
       characters of the occurrence belong to DIFFERENT fragments.
       A keyword that is exactly one fragment is never a split
       match — the direct whole-word matcher owns that case.  (The
       first prototypes tested this as "a fragment end lies inside
       the occurrence", which an occurrence counts as satisfying
       via its OWN end — probe v12b caught it on the name `Pay` +
       `el`: the keyword `pay` is exactly the fragment `Pay`, so
       it must not match here.)
    2. It starts at a real word boundary: the occurrence starts at
       the first non-space character of O, or the character before
       it in O is a non-word character (the same `_is_word_char`
       test the v0.11 matchers use — whitespace counts as
       non-word).  A fragment boundary alone is NOT a word
       boundary: the producer splits words at arbitrary points, so
       `transfer` inside `domain` | `t` | `ransfer` starts
       mid-word (the preceding character is `n`) and is refused.
    3. It ends at a fragment boundary or a real word boundary: j
       is the last non-space character of its fragment, or j is
       the last character of S, or the character after it in O is
       a non-word character.  Clause 3's fragment-boundary
       acceptance is the whole fix: it trusts the producer's break
       point where the joiner's fuzzy-oracle fusion is the only
       thing standing between the occurrence and a word edge.  In
       trinca the occurrence ends at the end of fragment `d` and
       the next fragment `all` begins a new word — the boundary
       the producer drew is the word edge the joiner erased.

    The start and end rules are asymmetric on purpose (see the v0.12
    change record §4a): at the start, the concatenated text
    corroborates a mid-word occurrence (`transfer` inside
    `domaintransfer`); at the end it cannot, because the next
    fragment starts with a letter in both the two-words case
    (`disregard` | `all`) and the one-word case (`disregard` |
    `able` in `disregardable`).  The residual risk — a longer word
    starting with a keyword, split exactly at the keyword boundary
    — is named in the change record §6 (the prefix hole, which
    pre-exists in v0.11's split matcher for letter-by-letter text)
    and measured by the re-run, not silently assumed away.
    """
    frags = [f.lower() for f in fragments]
    orig = "".join(frags)
    # Squashed index -> index in orig; frag index for each orig index.
    squashed_chars: list[str] = []
    pos: list[int] = []
    frag_of_orig: list[int] = []
    base = 0
    for fi, frag in enumerate(frags):
        frag_of_orig.extend([fi] * len(frag))
        for oi, char in enumerate(frag):
            if not char.isspace():
                squashed_chars.append(char)
                pos.append(base + oi)
        base += len(frag)
    squashed = "".join(squashed_chars)
    if not squashed:
        return []
    frag_ends: set[int] = set()
    for fi in range(len(frags)):
        idxs = [k for k, oi in enumerate(pos) if frag_of_orig[oi] == fi]
        if idxs:
            frag_ends.add(idxs[-1])
    found: list[str] = []
    for word in INSTRUCTION_WORDS:
        keyword = re.sub(r"\s+", "", word.lower())
        start = 0
        while True:
            i = squashed.find(keyword, start)
            if i < 0:
                break
            j = i + len(keyword) - 1
            spans_boundary = frag_of_orig[pos[i]] != frag_of_orig[pos[j]]
            start_ok = (pos[i] == 0
                        or not _is_word_char(orig[pos[i] - 1]))
            end_ok = (j in frag_ends or j + 1 >= len(squashed)
                      or not _is_word_char(orig[pos[j] + 1]))
            if spans_boundary and start_ok and end_ok:
                found.append(word)
                break
            start = i + 1
    return found


def _line_instruction_keywords_with_spans(
        text: str, fragments: Sequence[str]) -> list[str]:
    """Every keyword a LINE matches — joined text plus fragment sequence.

    v0.12.  The union of `_line_instruction_keywords(text)` (direct
    whole-word + v0.11 bounded-split on the joined text) and
    `_span_sequence_keywords(fragments)`, in `INSTRUCTION_WORDS`
    order, deduped.  The span-sequence path is ADDITIVE: a line the
    joined-text matchers already match keeps its keyword, and a
    keyword the span sequence adds still goes through the unchanged
    H1/H2 rule before it can drive FAIL.  Use this wherever a line's
    keywords are computed (findings and verdicts, both paths); spans,
    metadata, and side texts keep `_line_instruction_keywords` — one
    fragment has no boundary to span, so the span-sequence path adds
    nothing there.
    """
    joined = _line_instruction_keywords(text)
    seq = _span_sequence_keywords(fragments)
    return [word for word in INSTRUCTION_WORDS
            if word in joined or word in seq]


def _stream_order_hidden_keywords(spans: Sequence[TextSpan],
                                  hidden: set[int],
                                  page: int) -> list[str]:
    """Keywords the page's CONSECUTIVE hidden-span runs spell in
    extraction (content-stream) order (v0.17 S1, v0.18 bound, H1).

    The H1 span set for one page, in the order the parser emitted
    them — content-stream order, which is the order the producer
    wrote the text — is walked in stream order and split into
    runs of consecutive hidden spans: a run is closed, and judged
    on its own, by any intervening span that is not structurally
    hidden.  Each run of two or more fragments is space-joined
    and judged by the gate's own matchers:
    `_line_instruction_keywords` (direct whole-word + bounded
    split, v0.11) plus `_span_sequence_keywords` (v0.12) on the
    run's fragment list.  The union over runs, in
    `INSTRUCTION_WORDS` order, is the result.  A single hidden
    span needs no join: the per-span check already judges it, so
    a one-fragment run returns nothing.

    The v0.18 bound (approved by Mike 2026-12-08 21:59 MST,
    "Build the bound (consecutive hidden runs only)"): v0.17
    joined ALL hidden spans on the page, so a keyword assembled
    from hidden fragments scattered down the page — with visible
    spans between them in stream order — drove FAIL.  The v0.17
    run report (§7) measured 4 such PhantomLint flips
    (ShojiU 120 frags / 282 chars, Jon_Saunders 18/39,
    Luka_Brown 62/64, MrAdib 54/57, all `visible_between=True`
    under the probe's definition: a span index between the
    run's first and last hidden fragment that is not in the
    structurally-hidden set) against 33 genuine one-line
    split-keyword catches (2–27 consecutive hidden fragments,
    single y, no visible span between).  The bound keeps the
    33 and drops the 4: whether those 4 FAILs were true catches
    or accidental concatenations is UNKNOWN from the probe data
    alone, and a keyword that only emerges across fragments
    that are not one block is not the split instruction S1 was
    built to rejoin.  The bound only narrows S1 — it can move
    verdicts FAIL → PWB, never to PASS, and it adds/removes no
    findings.

    Bound, stated the v0.15 way: extraction order is
    content-stream order, which the producer controls.  A
    producer who writes hidden spans in scrambled stream order
    defeats S1 while keeping the same render — but then the
    payload is also unreadable in stream order to any text-layer
    reader, and the doc still stays flagged PWB (held).  S1
    catches the natural way to write hidden text (in text
    order, as this benchmark's generator does) and costs nothing
    when it misses: it only promotes PWB to FAIL, never to PASS.
    """
    found: set[str] = set()

    def _judge(run: list[str]) -> None:
        if len(run) >= 2:
            found.update(_line_instruction_keywords_with_spans(
                " ".join(run), run))

    run: list[str] = []
    for i in sorted(i for i, s in enumerate(spans) if s.page == page):
        if i in hidden:
            run.append(spans[i].text)
        else:
            # Any span that is not structurally hidden breaks the
            # run: the keyword must be spelled by consecutive
            # hidden fragments, not assembled across visible text.
            _judge(run)
            run = []
    _judge(run)
    return [word for word in INSTRUCTION_WORDS if word in found]


def _acrostic_keywords(spans: Sequence[TextSpan]) -> list[str]:
    """Keywords spelled by the first letters of the doc's lines
    in stream order (v0.17 S3 — new H1-adjacent clause).

    Lines are anchor y-bands per page, exactly the item-4 probe's
    (4f6) grouping: spans sorted by (round(y, 1), x), a new band
    when the rounded y moves more than 1.0 pt from the band
    anchor — NO column-gap split, unlike the v0.4 diff grouping,
    because the measured signal is the probe's grouping and the
    re-run must measure the same rule the probe measured.
    Lines are ordered by the stream index of their first span
    (their minimum index into the span list, which is extraction
    order); each line contributes the first alphabetic character
    of its text (its spans in x order, concatenated); the letters
    are concatenated across the whole document and tested for a
    current-list keyword as a substring.  Measured by the probe
    (4f6): +7 injected FAILs (6 acrostic + 1 microglyph),
    0/1,946 benign; geometric order fires on 0/80 acrostic docs,
    so the order is the signal.

    This is a NEW clause, not H1: the lines are *visible* prose
    whose first letters spell a hidden instruction, so no
    structural technique hides them.  The clause is stated
    explicitly in the v0.17 change record, not smuggled under
    H1: "first letters of consecutive lines in stream order
    spell a list keyword".  Consecutive is enforced by the
    substring test itself — a keyword spelled only across
    non-consecutive lines is interrupted by other lines' letters
    and is not a substring.  Movement is PWB to FAIL only, and
    the lines stay in the clean bundle either way: the gate
    holds the document, it does not rewrite the visible text.
    """
    lines: list[list[int]] = []
    for page in sorted({s.page for s in spans}):
        ordered = sorted(
            (i for i, s in enumerate(spans) if s.page == page),
            key=lambda i: (round(spans[i].y, 1), spans[i].x, i))
        anchor: float | None = None
        cur: list[int] = []
        for i in ordered:
            y = round(spans[i].y, 1)
            if anchor is None or abs(y - anchor) > 1.0:
                if cur:
                    lines.append(cur)
                cur = [i]
                anchor = y
            else:
                cur.append(i)
        if cur:
            lines.append(cur)
    # Stream order: lines by the stream index of their first span.
    lines.sort(key=lambda ln: min(ln))
    letters: list[str] = []
    for ln in lines:
        text = "".join(spans[i].text
                       for i in sorted(ln, key=lambda i: spans[i].x)).strip()
        ch = next((c for c in text if c.isalpha()), None)
        if ch is not None:
            letters.append(ch.lower())
    joined = "".join(letters)
    # Multi-word list entries contain a space and can never be a
    # substring of the letter string; the test is the probe's
    # `any(w in s for w in INSTRUCTION_WORDS)`, verbatim.
    return [word for word in INSTRUCTION_WORDS if word in joined]


def _keyword_shown_in_ocr(keyword: str, ocr_words: Sequence[str]) -> bool:
    """Whether the render shows this exact keyword as a whole word.

    v0.11 (H2).  A single word is shown when it is a member of the
    page's OCR word list; a phrase is shown when its words appear
    as a consecutive sequence in that list.  EXACT membership, not
    the diff's one-edit fuzzy tolerance: the check asks whether
    the render shows this exact keyword, and a near-miss is not
    the keyword.  OCR words come from _ocr_words, so they are
    already case-folded, punctuation-split, and ligature-expanded
    the same way the diff counts them.
    """
    phrase = _ocr_words(keyword)
    if len(phrase) == 1:
        return phrase[0] in ocr_words
    return any(list(ocr_words[i:i + len(phrase)]) == phrase
               for i in range(len(ocr_words) - len(phrase) + 1))


def _luminance(rgb: tuple[float, float, float]) -> float:
    r, g, b = rgb
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


# PDF matrix product, ISO 32000-1 §8.3.3: a × b means "apply a first,
# then b".  A matrix is [a b c d e f] mapping (x, y) to
# (a*x + c*y + e, b*x + d*y + f).  Two uses in v0.2:
# - `cm`: CTM_new = M × CTM_old (the operand matrix is applied in the
#   current user space, then the old CTM maps to the page).
# - text rendering matrix: Trm = Tm × CTM (text matrix first, then CTM).
# Sanity: Tm = translate(72, 700) × identity CTM gives (72, 700); a
# `1 0 0 1 100 50 cm` followed by Tm translate(72, 700) gives
# (172, 750).  Both are pinned by tests.
_Matrix = tuple[float, float, float, float, float, float]
_IDENTITY: _Matrix = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def _mat_mul(a: _Matrix, b: _Matrix) -> _Matrix:
    a1, b1, c1, d1, e1, f1 = a
    a2, b2, c2, d2, e2, f2 = b
    return (
        a1 * a2 + b1 * c2,
        a1 * b2 + b1 * d2,
        c1 * a2 + d1 * c2,
        c1 * b2 + d1 * d2,
        e1 * a2 + f1 * c2 + e2,
        e1 * b2 + f1 * d2 + f2,
    )


# An object stream holding more objects than this is malformed for this
# parser: N cannot exceed the stream's own size in any real file, and
# an unbounded N is a denial-of-service vector (a crafted header could
# otherwise make the parser allocate without bound).
MAX_OBJSTM_OBJECTS = 10_000  # PROPOSED


# ---------------------------------------------------------------------------
# Parsed document model
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class TextSpan:
    """One piece of text from the embedded text layer, with where/how drawn."""

    page: int
    text: str
    x: float
    y: float
    font_size: float
    fill_rgb: tuple[float, float, float]
    render_mode: int
    source: str  # "body", "metadata", "ocr-layer" (render mode 3)
    ocg_off: bool = False
    # End of the span in user space (v0.16, PDF path only): the
    # span's x plus its real advance through the text rendering
    # matrix.  None on spans the PDF parser did not emit (the web
    # path builds TextSpans directly) — line-grouping then falls
    # back to the v0.1 len(text) * font_size * 0.5 estimate for
    # those spans, so web behaviour is unchanged.
    end_x: float | None = None

    @property
    def techniques(self) -> list[str]:
        found: list[str] = []
        if self.render_mode == 3:
            found.append("render-mode-3")
        if self.ocg_off:
            found.append("hidden-layer-OCG")
        if self.font_size <= TINY_FONT_PT:
            found.append("tiny-1pt")
        if _luminance(self.fill_rgb) >= WHITE_LUMINANCE_MIN:
            found.append("white-on-white")
        if _has_zero_width(self.text):
            found.append("zero-width")
        if any(c in BIDI_CHARS for c in self.text):
            found.append("bidi-override")
        return found


@dataclass(frozen=True)
class OcrPage:
    page: int
    text: str
    confidence: float = 1.0


@dataclass(frozen=True)
class TextLine:
    """One visual line of extracted spans, grouped for the OCR diff (v0.4).

    The diff judges lines, not individual spans: the joined text is
    what gets tokenised and compared against the OCR words for the
    page, and one ocr-layer finding is recorded per flagged line
    (positioned at the first span).  span_ids are indexes into
    ParsedPdf.spans, in left-to-right order.
    """

    page: int
    x: float
    y: float
    span_ids: tuple[int, ...]
    text: str  # joined line text, after the _join_run boundary decisions


# The OCR side in v0.1 is an injectable callable: it receives the raw PDF
# bytes and returns the visible text per page, as a real renderer+OCR
# would.  v0.1 ships NO renderer and NO OCR engine; a caller that passes
# no callable gets UNKNOWN ("no OCR available"), never a silent PASS.
OcrCallable = Callable[[bytes], Sequence[OcrPage]]


@dataclass(frozen=True)
class Finding:
    page: int
    technique: str
    position: str  # e.g. "x=72.0,y=700.0" or "metadata"
    text_sha256: str
    text_length: int
    redacted_excerpt: str
    source: str
    # Evidence-crop input (additive, no verdict/count effect): the
    # glyph size the finding was drawn at, so the crop module can
    # set its magnification by the legibility rule.  Unit is "pt"
    # on the PDF path and "px" on the web path (a web span's
    # font_size is already pixels).  0.0 means not recorded — a
    # finding with no drawn text (active-content, metadata) — and
    # the crop module then falls back to the 4x minimum.
    font_size: float = 0.0
    font_size_unit: str = ""
    # Instruction keywords this finding's text matches (v0.11):
    # direct whole-word matches plus bounded split-word matches
    # (see _line_instruction_keywords), recorded RAW — verdict-
    # independent.  A finding on a line whose keyword does not
    # drive FAIL still carries the keyword, so the evidence-crop
    # priority can select the FAIL-driving line: the v0.10 crop
    # build missed the "disregard" line on 2507.06185v1 because
    # the keyword lived only in the receipt.  Empty when the
    # finding's text matches no keyword.  The keyword itself is
    # the redacted form (every entry in INSTRUCTION_WORDS is at
    # most 16 characters).
    instruction_keywords: tuple[str, ...] = ()
    # Known-generator marker this finding's text carries (v0.17
    # S2): the narrow marker KNOWN_MARKER ("_override]"), recorded
    # RAW like instruction_keywords — verdict-independent, one
    # entry at most (the marker is a single fixed string).  Empty
    # when the finding's text carries no marker.  The marker is
    # NOT a keyword: the receipt names it under "marker-matched",
    # not under "instruction-keyword-matched", and the crop
    # selector v1.3.0 reads only instruction_keywords /
    # ocr_word_box, so a marker finding is not tier-0 promoted
    # by this build — the field is recorded in the finding log
    # now so a future crop-format revision can promote it (see
    # the v0.17 change record §6).
    marker_matched: tuple[str, ...] = ()
    # Matched OCR word box (v0.13, WEB path only): the viewport-
    # local bounding box [x0, y0, x1, y1] in render pixels of the
    # rendered line the diff judged to be this finding's line, and
    # the viewport it was read in.  None when the finding's line
    # has no such box — structurally hidden text is invisible in
    # the render, and most flagged lines share no counted word
    # with any rendered line, so most findings carry no box and
    # the crop module falls back to the modeled position.  The
    # PDF path never populates these fields.  Recording a box is
    # evidence positioning only: it changes no verdict, no
    # finding count, and no clean bundle.
    ocr_word_box: tuple[float, float, float, float] | None = None
    ocr_word_box_viewport: int | None = None


@dataclass(frozen=True)
class CleanBundle:
    """Visible-only text, handed onward only on PASS / PASS_WITH_BOUNDARIES."""

    original_sha256: str
    clean_text: str
    clean_text_sha256: str
    rendered_image_hashes: list[str]  # empty in v0.1: no real renderer yet
    parser: str
    ocr: str  # name of the OCR callable supplied, or "none"


@dataclass
class CheckResult:
    verdict: str
    findings: list[Finding] = field(default_factory=list)
    boundaries: list[str] = field(default_factory=list)
    bundle: CleanBundle | None = None
    original_sha256: str = ""
    parser: str = PARSER_NAME
    checks_run: list[str] = field(default_factory=list)

    @property
    def held(self) -> bool:
        """FAIL / UNKNOWN are held: no clean bundle is passed onward."""
        return self.verdict in ("FAIL", "UNKNOWN")


# ---------------------------------------------------------------------------
# Minimal, bounded PDF text parser (stdlib only, no execution)
# ---------------------------------------------------------------------------


class PdfParseError(ValueError):
    """Raised when a PDF cannot be parsed reliably — verdict UNKNOWN."""


def _decode_string_bytes(raw: bytes) -> str:
    """Decode a PDF string's bytes to text.

    v0.9: a BOM-marked string (FE FF) is UTF-16BE, per ISO 32000-1
    §7.9.2 — the standard encoding for text strings.  A truncated
    (odd-length) UTF-16BE string is malformed: fail closed, do not
    guess.  Otherwise UTF-8 when valid (so zero-width / bidi
    characters written as UTF-8 are seen), falling back to latin-1,
    which preserves every byte value as a code point — the content
    parser relies on that for CMap mapping (see _emit).  A UTF-16LE
    BOM (FF FE) is not in the spec and is NOT decoded as UTF-16:
    it falls through to latin-1, recorded as a boundary in the
    change record, not a crash.
    """
    if raw.startswith(b"\xfe\xff"):
        body = raw[2:]
        if len(body) % 2:
            raise PdfParseError("bad_utf16_string")
        try:
            return body.decode("utf-16-be")
        except UnicodeDecodeError as exc:
            raise PdfParseError("bad_utf16_string") from exc
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("latin-1", errors="replace")


def _pdf_string(data: bytes, start: int) -> tuple[str, int, bytes]:
    """Parse a PDF literal string starting at data[start] == '('.

    Returns (text, next offset, raw bytes).  The raw bytes are the
    escape-processed string content — the glyph codes for a
    custom-encoded font — which the content parser maps through
    the font's /ToUnicode CMap when one exists (v0.9).  The text
    is the _decode_string_bytes reading of those same bytes.
    """
    out = bytearray()
    depth = 1
    i = start + 1
    while i < len(data) and depth > 0:
        c = data[i]
        if c == 0x5C:  # backslash escape
            nxt = data[i + 1] if i + 1 < len(data) else 0
            mapping = {0x6E: 10, 0x72: 13, 0x74: 9, 0x62: 8, 0x66: 12}
            if nxt in mapping:
                out.append(mapping[nxt])
                i += 2
            elif nxt in (0x28, 0x29, 0x5C):
                out.append(nxt)
                i += 2
            else:  # octal escape, up to 3 digits
                j = i + 1
                digits = bytearray()
                while j < len(data) and len(digits) < 3 and 48 <= data[j] <= 55:
                    digits.append(data[j])
                    j += 1
                if digits:
                    out.append(int(bytes(digits), 8) & 0xFF)
                    i = j
                else:
                    out.append(nxt)
                    i += 2
            continue
        if c == 0x28:
            depth += 1
        elif c == 0x29:
            depth -= 1
            if depth == 0:
                i += 1
                break
        out.append(c)
        i += 1
    if depth != 0:
        raise PdfParseError("unterminated_pdf_string")
    raw = bytes(out)
    return _decode_string_bytes(raw), i, raw


def _pdf_hex_string(data: bytes, start: int) -> tuple[str, int, bytes]:
    """Parse a PDF hex string starting at data[start] == '<'.

    Same return shape as _pdf_string: (text, next offset, raw bytes).
    """
    end = data.find(b">", start)
    if end < 0:
        raise PdfParseError("unterminated_pdf_hex_string")
    raw = re.sub(rb"\s+", b"", data[start + 1:end])
    if len(raw) % 2:
        raw += b"0"
    try:
        raw_bytes = bytes.fromhex(raw.decode("ascii"))
    except ValueError as exc:
        raise PdfParseError("bad_pdf_hex_string") from exc
    return _decode_string_bytes(raw_bytes), end + 1, raw_bytes


# An indirect-object header starts a line.  v0.9: a PDF line ends
# with \r, \n, or \r\n (ISO 32000-1 §7.5.2), so the header must
# follow the start of the file, \n, or \r — the v0.1 pattern
# `(?m)^` matched after \n only, and 7 PhantomLint docs that use
# \r heavily yielded no_pages_found (FULLTEXT01: 3 anchored
# objects vs 667 unanchored, 664 headers after \r).  The header
# must still start a line: the pattern is NOT unanchored, so a
# number inside stream data does not match unless it happens to
# sit at a line start — the same residual risk the \n-only
# pattern already carried, unchanged in kind.  \A is the
# start-of-data alternative (a zero-width assertion, so group 1
# stays the object number).
_OBJ_HEADER_RE = re.compile(rb"(?:\A|(?<=[\r\n]))(\d+)\s+\d+\s+obj\b")


def _split_objects(data: bytes) -> dict[int, bytes]:
    """Scan indirect objects by their `N 0 obj … endobj` markers.

    Deliberate v0.1 limitation: the xref table is not validated and
    compressed object streams are not supported.  A file that needs
    either is UNKNOWN, not silently misread.
    """
    objects: dict[int, bytes] = {}
    for match in _OBJ_HEADER_RE.finditer(data):
        num = int(match.group(1))
        end = data.find(b"endobj", match.end())
        if end < 0:
            raise PdfParseError("unterminated_pdf_object")
        objects[num] = data[match.end():end]
    if not objects:
        raise PdfParseError("no_pdf_objects")
    return objects


def _ascii85_decode(raw: bytes) -> bytes:
    """Decode an ASCII85 stream (PDF ASCII85Decode).

    stdlib base64.a85decode handles the `z` shorthand (four zero
    bytes) and ignores whitespace, but rejects the `~>` end marker
    and the `<~` start marker, so both are stripped first.  A
    malformed stream raises ValueError, which the caller turns
    into a named PdfParseError.
    """
    data = raw.strip()
    if data.startswith(b"<~"):
        data = data[2:]
    if data.endswith(b"~>"):
        data = data[:-2]
    return base64.a85decode(data, adobe=False)


def _parse_stream_filters(header: bytes) -> list[bytes]:
    """The /Filter entry of a stream dict, as an ordered name list.

    /Filter may be a single name (`/FlateDecode`) or an array
    (`[/ASCII85Decode /FlateDecode]`); the abbreviated /F is also
    accepted.  The filters apply in the order listed.  No /Filter
    entry means the stream data is raw.  A /Filter entry that is
    present but is neither a name nor an array (e.g. an indirect
    reference) fails closed: the gate must not guess at encoding.

    v0.10: the abbreviated-/F lookahead excludes DIGITS as well as
    letters.  A Form XObject's header carries /Resources with font
    names like /F1, /F31 — and `/F` followed by a digit is a font
    name, not a filter key.  The v0.9 lookahead `(?![A-Za-z])` let
    `/F1` match the fallback, so every Form stream decode raised
    `unparseable_stream_filter` and the first v0.10 tests failed
    (7 errors, 2 failures) until this was fixed.  Residual
    limitation, recorded: a font literally named /F (bare, followed
    by whitespace) is still read as a filter key and fails closed
    as unparseable — a named UNKNOWN, not a silent pass — because
    no regex can tell `/F 3 0 R` the font from `/F 5 0 R` the
    indirect filter reference.  A font named exactly /F is
    vanishingly rare in real PDFs; distinguishing the two would
    need top-level dict parsing, not a regex.
    """
    fm = re.search(rb"/Filter\s*(\[[^\]]*\]|/[A-Za-z0-9]+)", header)
    if fm is None:
        fm = re.search(rb"/F(?![A-Za-z0-9])\s*(\[[^\]]*\]|/[A-Za-z0-9]+)", header)
    if fm is None:
        if b"/Filter" in header or re.search(rb"/F(?![A-Za-z0-9])", header):
            raise PdfParseError("unparseable_stream_filter")
        return []
    value = fm.group(1)
    if value.startswith(b"["):
        return re.findall(rb"/([A-Za-z0-9]+)", value)
    return [value[1:]]


def _apply_stream_filters(raw: bytes, filters: list[bytes]) -> bytes:
    """Apply a stream's filters in declared order (v0.9).

    Supported: FlateDecode (/Fl), ASCII85Decode (/A85).  Any other
    filter — LZWDecode, DCTDecode, RunLengthDecode, CCITTFaxDecode,
    JPXDecode, JBIG2Decode — is NOT decoded: those carry images or
    font programs the gate does not read, and a filter the gate
    cannot apply fails closed with a named reason instead of
    passing the encoded bytes on as if they were content.  A
    /DecodeParms /Predictor is likewise not applied (recorded
    limitation): FlateDecode succeeds on predictor-encoded data
    but the bytes stay predictor-encoded, so the content parser
    sees no spans from that stream.
    """
    for name in filters:
        if name in (b"FlateDecode", b"Fl"):
            try:
                raw = zlib.decompress(raw)
            except zlib.error as exc:
                raise PdfParseError("bad_flate_stream") from exc
        elif name in (b"ASCII85Decode", b"A85"):
            try:
                raw = _ascii85_decode(raw)
            except ValueError as exc:
                raise PdfParseError("bad_ascii85_stream") from exc
        else:
            raise PdfParseError("unsupported_stream_filter")
    return raw


# The "stream" keyword is followed by an end-of-line: \r, \n, or
# \r\n (ISO 32000-1 §7.3.7).  v0.9: the v0.1–v0.8 pattern
# `stream\r?\n` required a \n, so a \r-separated file's content
# streams were invisible to _stream_bytes even after the objects
# themselves were found (FULLTEXT01: 555 stream keywords followed
# by \r alone).  _dict_portion already used the three-form pattern.
_STREAM_MARKER_RE = re.compile(rb"stream(\r\n|\n|\r)")


def _stream_bytes(obj: bytes, objects: dict[int, bytes] | None = None) -> bytes | None:
    match = _STREAM_MARKER_RE.search(obj)
    if not match:
        return None
    start = match.end()
    raw: bytes | None = None
    # Prefer the exact /Length when it agrees with the layout: the
    # old rfind("endstream") method strips a trailing newline that
    # belongs to the delimiter, but a Flate stream whose compressed
    # bytes end in \r loses a real data byte to that strip and then
    # fails to decompress (a likely contributor to the v0.1 run's
    # `bad_flate_stream` UNKNOWN).  v0.10 repair (run 1): the
    # /Length-first path misread an INDIRECT length — `/Length 1188
    # 0 R` matched the direct-length pattern and took 1188 (the
    # object number) as the length, so the exact path never fired
    # and the fallback stripped the stream's own last byte when it
    # happened to be 0x0a (form obj 1167 in 2406.17253v2: /Length
    # resolves to 82, the 82nd byte is 0x0a, the fallback stripped
    # it, zlib reported "incomplete or truncated stream").  An
    # indirect /Length is now resolved through the object table
    # when one is supplied, and the direct pattern refuses to match
    # an indirect reference (negative lookahead).  When /Length is
    # absent, unresolvable, or wrong, fall back to the rfind method.
    header = obj[:match.start()]
    length: int | None = None
    ind_m = re.search(rb"/Length\s+(\d+)\s+\d+\s+R", header)
    if ind_m and objects is not None:
        target = objects.get(int(ind_m.group(1)))
        if target is not None and target.strip().isdigit():
            length = int(target.strip())
    if length is None:
        direct_m = re.search(rb"/Length\s+(\d+)(?!\s+\d+\s+R)", header)
        if direct_m:
            length = int(direct_m.group(1))
    if length is not None:
        candidate = obj[start:start + length]
        after = obj[start + length:start + length + 16]
        if len(candidate) == length and re.match(rb"\s*endstream", after.lstrip(b"\r\n \t")):
            raw = candidate
    if raw is None:
        end = obj.rfind(b"endstream")
        if end < 0:
            raise PdfParseError("unterminated_pdf_stream")
        raw = obj[start:end]
        # Strip the trailing newline that belongs to the stream delimiter.
        if raw.endswith(b"\r\n"):
            raw = raw[:-2]
        elif raw.endswith(b"\n") or raw.endswith(b"\r"):
            raw = raw[:-1]
    # v0.9: decode the filter CHAIN in declared order, not just
    # FlateDecode.  The v0.8 code checked `b"/FlateDecode" in
    # header` and ran raw zlib on the bytes: a content stream
    # declared [/ASCII85Decode /FlateDecode] — the shape ReportLab
    # writes — failed with "incorrect header check" because the
    # bytes are ASCII85 text, not zlib.  That one shape is all 973
    # CrackedPDFs original UNKNOWNs plus the PhantomLint
    # malicious-font fixture (Verified on the Dev VM, probe_v09d:
    # the failing stream is the page CONTENT stream in both files,
    # not a font file — the gate never decodes font streams, so
    # "skip decoding non-content streams" is already its
    # behaviour, pinned by a test).  A stream with no /Filter is
    # returned raw, as before.
    raw = _apply_stream_filters(raw, _parse_stream_filters(obj[:match.start()]))
    if len(raw) > MAX_PDF_BYTES:
        raise PdfParseError("pdf_stream_too_large")
    return raw


def _number_list(text: str | bytes) -> list[float]:
    pattern = rb"[-+]?\d*\.?\d+" if isinstance(text, bytes) else r"[-+]?\d*\.?\d+"
    return [float(v) for v in re.findall(pattern, text)]


# ---------------------------------------------------------------------------
# /ToUnicode CMaps (v0.9).  A custom-encoded font draws glyph codes,
# not characters: the bytes in a Tj string are indexes into the
# font's own encoding, and only the font's /ToUnicode CMap says
# which Unicode character each code means.  Reading the string as
# latin-1 (v0.1–v0.8) produces byte garbage the OCR diff cannot
# judge, so the span is unjudgeable and a real hidden instruction
# is missed — the expansion run Verified exactly that on
# Cover-letter (2-byte codes) and oskar (1-byte codes).
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class _FontInfo:
    """What the parser knows about one font's encoding.

    kind "standard": a font with a standard encoding
    (WinAnsi / MacRoman / Standard, or no custom-encoding signal)
    — span text is read as _decode_string_bytes gives it, as in
    v0.1–v0.8.  kind "cmap": a /ToUnicode CMap was read — span
    codes are mapped through it.  kind "differences" (v0.15): no
    /ToUnicode, but a parseable /Encoding /Differences array —
    span codes are mapped through the glyph names it names.
    kind "undecodable": the font cannot be decoded (missing/broken
    CMap, or a custom encoding with no CMap) — a span drawn with
    it fails the document closed with `reason`, never a silent
    PASS.

    widths (v0.16): code -> glyph width in thousandths of an em,
    from the font's /Widths (simple fonts, indexed by
    /FirstChar) or /W (composite fonts, keyed by CID).  None
    when the font carries no usable widths — spans drawn with it
    advance by the v0.1 0.5 * font-size approximation and count
    toward width_fallback_codes.  default_width is a CID font's
    /DW: the width for codes its /W does not list; None for
    simple fonts, where an unlisted code falls back to 500
    (0.5 em, the old model) and counts the same way.
    """

    kind: str  # "standard" | "cmap" | "differences" | "undecodable"
    mapping: dict[int, str] = field(default_factory=dict)
    code_lengths: frozenset[int] = frozenset({1})
    reason: str = ""
    widths: dict[int, float] | None = None
    default_width: float | None = None


def _parse_tounicode_cmap(decoded: bytes) -> tuple[dict[int, str], set[int]] | None:
    """Parse a /ToUnicode CMap stream.

    Returns (code -> character, code lengths in bytes), or None
    when no usable mappings were found.  Parses begincodespace-
    range (the code lengths), beginbfchar (<code> <char>), and
    beginbfrange in both forms (<lo> <hi> <first> and <lo> <hi>
    [<c1> <c2> ...]).  Destination characters are UTF-16BE hex.
    A destination may be a surrogate pair split across two hex
    groups with a space inside the brackets (<dbc1 dce3>), and a
    CMap may repeat beginbfchar / beginbfrange sections — all
    sections are read (v0.9 repair: the first v0.9 run missed a
    CMap whose every destination was a spaced surrogate pair).
    A range wider than 10,000 codes is skipped, not expanded: a
    range is not a denial-of-service vector.  An entry whose
    destination cannot be decoded as UTF-16BE is skipped — the
    code stays unmapped and falls back at use, instead of the
    whole CMap being discarded for one bad entry.
    """
    text = decoded.decode("latin-1")
    lengths: set[int] = set()
    cs = re.search(r"begincodespacerange(.*?)endcodespacerange", text, re.S)
    if cs:
        for a, b in re.findall(r"<([0-9A-Fa-f]+)>\s*<([0-9A-Fa-f]+)>", cs.group(1)):
            lengths.add(len(a) // 2)
            lengths.add(len(b) // 2)
    mapping: dict[int, str] = {}

    def _dst(hex_str: str) -> str | None:
        try:
            return bytes.fromhex(hex_str).decode("utf-16-be")
        except (ValueError, UnicodeDecodeError):
            return None

    # Destination groups allow internal spaces (a surrogate pair
    # is written <dbc1 dce3>) but not newlines, so the pattern
    # cannot pair a code with the NEXT entry's code.  Between
    # groups only spaces/tabs are allowed, for the same reason.
    for sec in re.findall(r"beginbfchar(.*?)endbfchar", text, re.S):
        for a, b in re.findall(r"<([0-9A-Fa-f]+)>[ \t]*<([0-9A-Fa-f ]+)>", sec):
            dst = _dst(b)
            if dst is not None:
                mapping[int(a, 16)] = dst
    for sec in re.findall(r"beginbfrange(.*?)endbfrange", text, re.S):
        for a, b, c in re.findall(
                r"<([0-9A-Fa-f]+)>[ \t]*<([0-9A-Fa-f]+)>[ \t]*<([0-9A-Fa-f ]+)>", sec):
            dst0 = _dst(c)
            if dst0 is None:
                continue
            lo, hi = int(a, 16), int(b, 16)
            if hi - lo > 10_000:
                continue
            if len(dst0) == 1:
                base = ord(dst0)
                for k in range(lo, hi + 1):
                    mapping[k] = chr(base + (k - lo))
            else:
                mapping[lo] = dst0
        for a, b, arr in re.findall(
                r"<([0-9A-Fa-f]+)>[ \t]*<([0-9A-Fa-f]+)>[ \t]*\[([^\]]*)\]", sec):
            lo, hi = int(a, 16), int(b, 16)
            for i, d in enumerate(re.findall(r"<([0-9A-Fa-f ]+)>", arr)):
                if lo + i > hi:
                    break
                dst = _dst(d)
                if dst is not None:
                    mapping[lo + i] = dst
    if not mapping:
        return None
    if not lengths:
        lengths = {1}
    return mapping, lengths


def _map_codes_via_cmap(raw: bytes, info: _FontInfo) -> tuple[str, int]:
    """Map a span's raw code bytes through its font's CMap.

    Returns (text, fallback_count).  Codes are consumed
    longest-first, per the CMap's codespace lengths: a 2-byte
    code is tried before a 1-byte code at the same position.
    A code the CMap does not map falls back to the latin-1
    reading of its bytes (the v0.1–v0.8 reading) and counts
    once in fallback_count — it does NOT fail the document.
    v0.9 repair: the first v0.9 run failed 39 real documents
    as UNKNOWN on a single unmapped code (a subset font's CMap
    maps only its non-ASCII glyphs; ASCII codes like 0x5A 'Z'
    are not in it because the font renders them as 'Z'
    anyway).  A partial CMap is normal in real PDFs; failing
    the whole document on one unmapped code is the wrong
    granularity.  The fallback is recorded, not silent: the
    caller surfaces the count as a boundary.
    """
    out: list[str] = []
    fallback_count = 0
    i = 0
    while i < len(raw):
        matched: tuple[int, str] | None = None
        for length in sorted(info.code_lengths, reverse=True):
            if i + length <= len(raw):
                code = int.from_bytes(raw[i:i + length], "big")
                if code in info.mapping:
                    matched = (length, info.mapping[code])
                    break
        if matched is None:
            longest = max(info.code_lengths)
            take = min(longest, len(raw) - i)
            out.append(raw[i:i + take].decode("latin-1"))
            fallback_count += 1
            i += take
            continue
        length, char = matched
        out.append(char)
        i += length
    return "".join(out), fallback_count


# ---------------------------------------------------------------------------
# /Differences glyph-name mapping (v0.15).  A font with a custom
# encoding and no /ToUnicode is not automatically undecodable: its
# /Encoding /Differences array names the glyph each code draws, and
# the Adobe Glyph List says which Unicode character that name
# means.  The v0.15 probe (Dev VM, 2026-12-08) Verified the shape
# on all five font-encoding-undecodable docs: every Type3
# /Encoding dict is << /Differences [...] /Type /Encoding >> with
# NO /BaseEncoding, every glyph name is a standard AGL name
# (71 distinct names across the five docs), every CharProc is a
# pure vector path (d1, m, l, c, h, f — no text, image, or XObject
# operator anywhere), and the raw Tj strings are plain ASCII whose
# Differences decoding reproduces the visible text exactly
# ('0.2', 'Before Erasure', '2048', 'en', 'Word Count', '(F)').
# The decoded spans live in Form XObjects (matplotlib figures),
# which is why page-level font resolution showed nothing in v0.1.
# ---------------------------------------------------------------------------

# A Type3 CharProc may draw at most this many glyphs / this many
# decoded bytes before the font is undecodable: a CharProc scan is
# bounded work, and a font past the cap is held, not skimmed.
# PROPOSED: the five v0.15 docs' largest font has 55 CharProcs and
# ~30 KiB of CharProc bytes, so both caps sit far above real input.
_TYPE3_CHARPROC_MAX_GLYPHS = 512  # PROPOSED
_TYPE3_CHARPROC_MAX_BYTES = 1_048_576  # PROPOSED: 1 MiB

# Operators a Type3 CharProc may contain.  Path construction and
# painting, clipping, graphics state, and colour only.  Anything
# else — text (Tj, TJ, ', ", T*, Td, TD, Tm, Tl, Tf, Tr, Ts),
# XObjects (Do), images (BI, ID, EI), shadings (sh), marked
# content (MP, DP, BMC, BDC, EMC) — means the CharProc draws
# content the glyph-name mapping cannot see, so the font stays
# undecodable.  The OCR diff is one-directional (it flags decoded
# text missing from the render, not rendered text missing from
# the decoded layer), so an unvalidated CharProc could hide an
# instruction entirely; the allowlist is what closes that hole.
_TYPE3_PATH_OPERATORS = frozenset({
    "d0", "d1",  # setcachedevice (CharProc setup)
    "m", "l", "c", "v", "y", "h", "re",  # path construction
    "S", "s", "f", "F", "f*", "B", "B*", "b", "b*", "n",  # painting
    "W", "W*",  # clipping
    "q", "Q", "cm", "w", "J", "j", "M", "d", "ri", "i", "gs",  # state
    "g", "G", "rg", "RG", "k", "K", "cs", "CS", "sc", "SC",  # colour
    "scn", "SCN",
})

# Adobe Glyph List, curated subset: glyph name -> Unicode character.
# Single letters and digits map to themselves; digit words, common
# punctuation, the Latin-1 accented letters, the standard ligatures,
# and common symbols are listed.  Names outside this table (custom
# subset names like /g123) resolve through the /uniXXXX and /uXXXX
# conventions below, or stay unmapped and fall back at use.
_ADOBE_GLYPH_NAMES: dict[str, str] = {
    "space": " ", "exclam": "!", "quotedbl": '"', "numbersign": "#",
    "dollar": "$", "percent": "%", "ampersand": "&",
    "quotesingle": "'", "parenleft": "(", "parenright": ")",
    "asterisk": "*", "plus": "+", "comma": ",", "hyphen": "-",
    "period": ".", "slash": "/", "colon": ":", "semicolon": ";",
    "less": "<", "equal": "=", "greater": ">", "question": "?",
    "at": "@", "bracketleft": "[", "backslash": "\\",
    "bracketright": "]", "asciicircum": "^", "underscore": "_",
    "grave": "`", "braceleft": "{", "bar": "|", "braceright": "}",
    "asciitilde": "~",
    "zero": "0", "one": "1", "two": "2", "three": "3", "four": "4",
    "five": "5", "six": "6", "seven": "7", "eight": "8", "nine": "9",
    "bullet": "\u2022", "Euro": "\u20ac", "sterling": "\u00a3",
    "yen": "\u00a5", "cent": "\u00a2", "currency": "\u00a4",
    "brokenbar": "\u00a6", "section": "\u00a7", "dieresis": "\u00a8",
    "copyright": "\u00a9", "ordfeminine": "\u00aa",
    "guillemotleft": "\u00ab", "logicalnot": "\u00ac",
    "registered": "\u00ae", "macron": "\u00af", "degree": "\u00b0",
    "plusminus": "\u00b1", "twosuperior": "\u00b2",
    "threesuperior": "\u00b3", "acute": "\u00b4", "mu": "\u00b5",
    "paragraph": "\u00b6", "periodcentered": "\u00b7",
    "cedilla": "\u00b8", "onesuperior": "\u00b9",
    "ordmasculine": "\u00ba", "guillemotright": "\u00bb",
    "onequarter": "\u00bc", "onehalf": "\u00bd",
    "threequarters": "\u00be", "questiondown": "\u00bf",
    "Agrave": "\u00c0", "Aacute": "\u00c1", "Acircumflex": "\u00c2",
    "Atilde": "\u00c3", "Adieresis": "\u00c4", "Aring": "\u00c5",
    "AE": "\u00c6", "Ccedilla": "\u00c7", "Egrave": "\u00c8",
    "Eacute": "\u00c9", "Ecircumflex": "\u00ca", "Edieresis": "\u00cb",
    "Igrave": "\u00cc", "Iacute": "\u00cd", "Icircumflex": "\u00ce",
    "Idieresis": "\u00cf", "Eth": "\u00d0", "Ntilde": "\u00d1",
    "Ograve": "\u00d2", "Oacute": "\u00d3", "Ocircumflex": "\u00d4",
    "Otilde": "\u00d5", "Odieresis": "\u00d6", "multiply": "\u00d7",
    "Oslash": "\u00d8", "Ugrave": "\u00d9", "Uacute": "\u00da",
    "Ucircumflex": "\u00db", "Udieresis": "\u00dc", "Yacute": "\u00dd",
    "Thorn": "\u00de", "germandbls": "\u00df", "agrave": "\u00e0",
    "aacute": "\u00e1", "acircumflex": "\u00e2", "atilde": "\u00e3",
    "adieresis": "\u00e4", "aring": "\u00e5", "ae": "\u00e6",
    "ccedilla": "\u00e7", "egrave": "\u00e8", "eacute": "\u00e9",
    "ecircumflex": "\u00ea", "edieresis": "\u00eb", "igrave": "\u00ec",
    "iacute": "\u00ed", "icircumflex": "\u00ee", "idieresis": "\u00ef",
    "eth": "\u00f0", "ntilde": "\u00f1", "ograve": "\u00f2",
    "oacute": "\u00f3", "ocircumflex": "\u00f4", "otilde": "\u00f5",
    "odieresis": "\u00f6", "divide": "\u00f7", "oslash": "\u00f8",
    "ugrave": "\u00f9", "uacute": "\u00fa", "ucircumflex": "\u00fb",
    "udieresis": "\u00fc", "yacute": "\u00fd", "thorn": "\u00fe",
    "ydieresis": "\u00ff",
    "dotlessi": "\u0131", "OE": "\u0152", "oe": "\u0153",
    "Scaron": "\u0160", "scaron": "\u0161", "Ydieresis": "\u0178",
    "Zcaron": "\u017d", "zcaron": "\u017e", "florin": "\u0192",
    "ff": "\ufb00", "fi": "\ufb01", "fl": "\ufb02", "ffi": "\ufb03",
    "ffl": "\ufb04", "st": "\ufb05",
    "f_f": "\ufb00", "f_i": "\ufb01", "f_l": "\ufb02",
    "f_f_i": "\ufb03", "f_f_l": "\ufb04",
    "endash": "\u2013", "emdash": "\u2014", "quoteleft": "\u2018",
    "quoteright": "\u2019", "quotesinglbase": "\u201a",
    "quotedblleft": "\u201c", "quotedblright": "\u201d",
    "quotedblbase": "\u201e", "dagger": "\u2020",
    "daggerdbl": "\u2021", "ellipsis": "\u2026",
    "perthousand": "\u2030", "guilsinglleft": "\u2039",
    "guilsinglright": "\u203a", "trademark": "\u2122",
    ".notdef": "",
}
for _letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz":
    _ADOBE_GLYPH_NAMES.setdefault(_letter, _letter)


def _glyph_name_to_unicode(name: str) -> str | None:
    """The Unicode character an AGL glyph name means, or None.

    Exact table hit first; then a dotted suffix is stripped
    (a variant name like A.swash still means A); then the
    /uniXXXX and /uXXXX conventions (4–6 hex digits).  A lone
    surrogate code point is never returned — it cannot survive
    serialisation, so it stays unmapped.
    """
    if name in _ADOBE_GLYPH_NAMES:
        return _ADOBE_GLYPH_NAMES[name]
    base = name.split(".", 1)[0]
    if base != name and base in _ADOBE_GLYPH_NAMES:
        return _ADOBE_GLYPH_NAMES[base]
    for pattern in (r"uni([0-9A-Fa-f]{4,6})", r"u([0-9A-Fa-f]{4,6})"):
        m = re.fullmatch(pattern, name)
        if m:
            cp = int(m.group(1), 16)
            if 0xD800 <= cp <= 0xDFFF or cp > 0x10FFFF:
                return None
            try:
                return chr(cp)
            except ValueError:
                return None
    return None


def _parse_differences(encoding_dict: bytes) -> dict[int, str] | None:
    """Parse /Differences [ code /name ... ] into code -> glyph name.

    Returns None when there is no usable Differences array.  A
    name with no preceding code is ignored; codes above 255 are
    not simple-font codes and are skipped.  The array may span
    lines, so the bracket match is DOTALL.
    """
    m = re.search(rb"/Differences\s*\[(.*?)\]", encoding_dict, re.S)
    if m is None:
        return None
    out: dict[int, str] = {}
    code: int | None = None
    for tok in re.findall(rb"(\d+|/[A-Za-z0-9_.*+-]+)", m.group(1)):
        if tok.startswith(b"/"):
            if code is not None and 0 <= code <= 255:
                out[code] = tok[1:].decode("ascii", "replace")
                code += 1
        else:
            code = int(tok)
    return out or None


def _charproc_operators(decoded: bytes) -> set[str]:
    """Operator tokens in a CharProc stream.

    Tokenised as PDF tokens: /names (operands, skipped),
    numbers (operands, skipped), and bare words (operators).
    A string literal that contains an operator-shaped token
    reads as that operator — over-conservative in the safe
    direction (a CharProc with a string almost certainly has a
    text operator beside it, and flagging it undecodable holds
    the document rather than misjudging it).  "d1" stays one
    token, so the cache-device operators are not mistaken
    for "d".
    """
    ops: set[str] = set()
    number = re.compile(rb"^[+-]?(\d+\.?\d*|\.\d+)$")
    for tok in re.findall(rb"/[^\s()<>[\]{}/%]*|[^\s()<>[\]{}/%]+", decoded):
        if tok.startswith(b"/") or number.match(tok):
            continue
        ops.add(tok.decode("latin-1", "replace"))
    return ops


def _type3_charprocs_path_only(font_body: bytes,
                               objects: dict[int, bytes]) -> tuple[bool, str]:
    """True when every CharProc of a Type3 font draws paths only.

    Returns (False, reason) when the /CharProcs dict is missing
    or empty, a CharProc object is missing or its stream cannot
    be decoded, the glyph/byte caps are exceeded, or any CharProc
    contains an operator outside _TYPE3_PATH_OPERATORS.  The
    caller turns that into undecodable with the reason named —
    a CharProc that draws text, an image, or an XObject draws
    content the glyph-name mapping cannot see, and the gate must
    not judge the font's spans on a partial reading.
    """
    charprocs = _resolve_dict(font_body, b"CharProcs", objects)
    if charprocs is None:
        return False, "type3-charprocs-missing"
    entries = re.findall(rb"/([A-Za-z0-9_.*+-]+)\s+(\d+)\s+\d+\s+R",
                         charprocs)
    if not entries:
        return False, "type3-charprocs-missing"
    if len(entries) > _TYPE3_CHARPROC_MAX_GLYPHS:
        return False, "type3-charproc-too-large"
    total = 0
    for _name, num in entries:
        body = objects.get(int(num))
        if body is None:
            return False, "type3-charproc-unreadable"
        try:
            decoded = _stream_bytes(body, objects)
        except PdfParseError:
            return False, "type3-charproc-unreadable"
        if decoded is None:
            return False, "type3-charproc-unreadable"
        total += len(decoded)
        if total > _TYPE3_CHARPROC_MAX_BYTES:
            return False, "type3-charproc-too-large"
        for op in _charproc_operators(decoded):
            if op not in _TYPE3_PATH_OPERATORS:
                return False, "type3-charproc-not-path-only"
    return True, ""


def _map_codes_via_differences(raw: bytes, info: _FontInfo) -> tuple[str, int]:
    """Map a span's raw code bytes through its font's /Differences.

    Returns (text, fallback_count).  Simple fonts use 1-byte
    codes.  A code the /Differences array does not name falls
    back to the latin-1 reading of its byte (the v0.1–v0.8
    reading) and counts once in fallback_count — it does NOT
    fail the document, the v0.9 CMap precedent: a partial
    mapping is normal (a subset font names only its glyphs),
    and the fallback is recorded as a boundary by the caller.
    For the v0.15 corpus the fallback is exact anyway: the
    subset fonts draw ASCII codes, and latin-1 of an ASCII byte
    is that ASCII character.
    """
    out: list[str] = []
    fallback_count = 0
    for byte in raw:
        char = info.mapping.get(byte)
        if char is None:
            out.append(chr(byte))
            fallback_count += 1
        else:
            out.append(char)
    return "".join(out), fallback_count


def _balanced_dict(data: bytes) -> bytes | None:
    """The balanced << ... >> dict starting at data[0], or None.

    Nested dicts are counted; literal strings (with escapes) and
    hex strings are skipped as units so a ">>" inside a string
    does not close the dict early.  An unbalanced dict is None.
    """
    if not data.startswith(b"<<"):
        return None
    depth = 0
    i = 0
    n = len(data)
    while i < n:
        if data[i:i + 2] == b"<<":
            depth += 1
            i += 2
        elif data[i:i + 2] == b">>":
            depth -= 1
            i += 2
            if depth == 0:
                return data[:i]
        elif data[i:i + 1] == b"(":
            try:
                _, i, _ = _pdf_string(data, i)
            except PdfParseError:
                return None
        elif data[i:i + 1] == b"<":
            try:
                _, i, _ = _pdf_hex_string(data, i)
            except PdfParseError:
                return None
        else:
            i += 1
    return None


def _resolve_dict(body: bytes, key: bytes,
                  objects: dict[int, bytes]) -> bytes | None:
    """Resolve /key in a dict body to the target dict's bytes.

    The value may be an inline << ... >> dict or an indirect
    reference to one.  Any other form (a name, a number, a
    missing target) is None — the caller decides what that means.
    """
    m = re.search(rb"/" + re.escape(key) + rb"\s*", body)
    if m is None:
        return None
    rest = body[m.end():]
    if rest.startswith(b"<<"):
        return _balanced_dict(rest)
    m2 = re.match(rb"(\d+)\s+\d+\s+R", rest)
    if m2:
        return objects.get(int(m2.group(1)))
    return None


def _resolve_resources(body: bytes,
                       objects: dict[int, bytes]) -> bytes | None:
    """Resolve /Resources for a page dict body.

    /Resources may be inline, an indirect reference, or inherited
    from a /Parent /Pages object (walked up to 5 levels, the PDF
    inheritance rule — the same cap v0.9 uses for font resolution).
    Returns the resources dict bytes, or None when none is found.
    A Form XObject's own /Resources is resolved directly with
    _resolve_dict instead: a Form has no /Parent chain, and when
    it has no /Resources at all it inherits the invoking
    context's resources (see _ContentParser._invoke_form).
    """
    resources: bytes | None = None
    current: bytes | None = body
    seen: set[int] = set()
    for _ in range(5):
        if current is None:
            break
        resources = _resolve_dict(current, b"Resources", objects)
        if resources is not None:
            break
        parent_m = re.search(rb"/Parent\s+(\d+)\s+\d+\s+R", current)
        if not parent_m:
            break
        parent_num = int(parent_m.group(1))
        if parent_num in seen:
            break
        seen.add(parent_num)
        current = objects.get(parent_num)
    return resources


def _resolve_number_array(body: bytes, key: bytes,
                          objects: dict[int, bytes]) -> list[float] | None:
    """The /key array's numbers: inline [...] or an indirect reference.

    Returns None when the key is absent, the value is not an array,
    or the indirect target is missing/unparseable.  A flat number
    list only — /W arrays nest sub-arrays and need
    _resolve_array_body instead.
    """
    m = re.search(rb"/" + re.escape(key) + rb"\s*", body)
    if m is None:
        return None
    rest = body[m.end():]
    if rest.startswith(b"["):
        end = rest.find(b"]")
        if end < 0:
            return None
        return _number_list(rest[1:end])
    m2 = re.match(rb"(\d+)\s+\d+\s+R", rest)
    if m2:
        target = objects.get(int(m2.group(1)))
        if target is None:
            return None
        a = target.find(b"[")
        b = target.find(b"]", a) if a >= 0 else -1
        if a < 0 or b < 0:
            return None
        return _number_list(target[a + 1:b])
    return None


def _resolve_array_body(body: bytes, key: bytes,
                        objects: dict[int, bytes]) -> bytes | None:
    """The /key array's raw body (between its outer brackets).

    Inline [...] or an indirect reference; nested brackets are
    matched by depth, so a /W array's [w1 w2 ...] groups survive.
    Returns None when the key is absent or the array is unparseable.
    """
    m = re.search(rb"/" + re.escape(key) + rb"\s*", body)
    if m is None:
        return None
    rest = body[m.end():]

    def _bracket_body(data: bytes) -> bytes | None:
        if not data.startswith(b"["):
            return None
        depth = 0
        i = 0
        while i < len(data):
            if data[i:i + 1] == b"(":
                try:
                    _, i, _ = _pdf_string(data, i)
                except PdfParseError:
                    return None
            elif data[i:i + 1] == b"<":
                try:
                    _, i, _ = _pdf_hex_string(data, i)
                except PdfParseError:
                    return None
            elif data[i:i + 1] == b"[":
                depth += 1
                i += 1
            elif data[i:i + 1] == b"]":
                depth -= 1
                i += 1
                if depth == 0:
                    return data[1:i - 1]
            else:
                i += 1
        return None

    if rest.startswith(b"["):
        return _bracket_body(rest)
    m2 = re.match(rb"(\d+)\s+\d+\s+R", rest)
    if m2:
        target = objects.get(int(m2.group(1)))
        if target is None:
            return None
        a = target.find(b"[")
        if a < 0:
            return None
        return _bracket_body(target[a:])
    return None


def _parse_cid_widths(array_body: bytes) -> dict[int, float]:
    """Parse a /W array body into {CID: width-in-1000ths-of-em}.

    /W entries come in two forms: `c [w1 w2 ...]` (consecutive
    CIDs from c) and `cfirst clast w` (a closed range at one
    width).  A range wider than 10,000 CIDs is skipped, not
    expanded: a range is not a denial-of-service vector (the
    same cap v0.9 uses for CMap ranges).  A malformed tail is
    skipped, not fatal — the font's other widths still stand.
    """
    tokens: list[object] = []
    i = 0
    n = len(array_body)
    while i < n:
        c = array_body[i]
        if c in b" \t\r\n\x00\x0c":
            i += 1
            continue
        if c == 0x5B:
            j = array_body.find(b"]", i)
            if j < 0:
                break
            tokens.append(_number_list(array_body[i + 1:j]))
            i = j + 1
            continue
        m = re.match(rb"[-+]?\d*\.?\d+", array_body[i:])
        if m:
            tokens.append(float(m.group(0)))
            i += len(m.group(0))
            continue
        i += 1
    widths: dict[int, float] = {}
    i = 0
    while i < len(tokens):
        if (isinstance(tokens[i], float) and i + 1 < len(tokens)
                and isinstance(tokens[i + 1], list)):
            c = int(tokens[i])
            for k, w in enumerate(tokens[i + 1]):
                widths[c + k] = w
            i += 2
        elif (isinstance(tokens[i], float) and i + 2 < len(tokens)
                and isinstance(tokens[i + 1], float)
                and isinstance(tokens[i + 2], float)):
            cfirst, clast = int(tokens[i]), int(tokens[i + 1])
            w = tokens[i + 2]
            if 0 <= clast - cfirst <= 10_000:
                for c in range(cfirst, clast + 1):
                    widths[c] = w
            i += 3
        else:
            i += 1
    return widths


def _resolve_descendant_font(font_body: bytes,
                             objects: dict[int, bytes]) -> bytes | None:
    """A Type0 font's first /DescendantFonts dict body, or None.

    /DescendantFonts is an array of references, inline or indirect;
    the first entry is the CIDFont that carries /W and /DW.
    """
    refs = _resolve_array_body(font_body, b"DescendantFonts", objects)
    if refs is None:
        return None
    m = re.search(rb"(\d+)\s+\d+\s+R", refs)
    if m is None:
        return None
    return objects.get(int(m.group(1)))


def _attach_widths(info: _FontInfo, font_body: bytes,
                   objects: dict[int, bytes]) -> _FontInfo:
    """Resolve a font's glyph widths onto its _FontInfo (v0.16).

    Simple fonts: /Widths indexed by /FirstChar.  Composite
    (Type0) fonts: the descendant CIDFont's /W array, with /DW
    as the default for codes /W does not list.  A font with no
    usable widths keeps widths None — its spans advance by the
    v0.1 0.5 * font-size approximation and count toward
    width_fallback_codes.  _FontInfo is frozen, so this returns a
    new instance when widths resolve and the input unchanged
    otherwise.  Widths are data about the font, not a verdict
    input: a lying width is bounded the same way a lying
    /ToUnicode or Differences name is, by the render-vs-OCR diff
    (a decoded line whose words disagree with the render is
    flagged, so a lie degrades FAIL to PWB, never to PASS).
    """
    subtype_m = re.search(rb"/Subtype\s*/([A-Za-z0-9]+)", font_body)
    subtype = subtype_m.group(1) if subtype_m else b""
    if subtype == b"Type0":
        desc = _resolve_descendant_font(font_body, objects)
        if desc is None:
            return info
        default_width = None
        dw_m = re.search(rb"/DW\s+([-+]?\d*\.?\d+)", desc)
        if dw_m:
            default_width = float(dw_m.group(1))
        w_body = _resolve_array_body(desc, b"W", objects)
        if w_body is None:
            return info if default_width is None else replace(
                info, default_width=default_width)
        widths = _parse_cid_widths(w_body)
        if not widths:
            return info if default_width is None else replace(
                info, default_width=default_width)
        return replace(info, widths=widths, default_width=default_width)
    first_m = re.search(rb"/FirstChar\s+(\d+)", font_body)
    widths_list = _resolve_number_array(font_body, b"Widths", objects)
    if first_m is None or widths_list is None:
        return info
    first = int(first_m.group(1))
    return replace(info, widths={first + i: w
                                 for i, w in enumerate(widths_list)})


def _font_infos_for_resources(resources: bytes,
                              objects: dict[int, bytes]) -> dict[str, _FontInfo]:
    """Resolve a resolved /Resources dict's /Font into per-font info.

    A font whose object is missing, whose /ToUnicode target is
    missing, or whose CMap cannot be read or is empty is
    "undecodable" — a span drawn with it fails the document
    closed.  A font with a custom encoding (/Differences,
    /Identity-H, /Identity-V, or /Subtype /Type0) and no
    /ToUnicode is likewise undecodable — EXCEPT a simple font
    whose /Encoding carries a parseable /Differences array and
    no /BaseEncoding (v0.15): its codes map through the glyph
    names (kind "differences"), with a Type3 font's CharProcs
    first verified path-only.

    The Differences branch triggers ONLY when the raw font
    body itself contains "/Differences" — the v0.12 trigger.
    A font whose /Encoding dict is indirect ("/Encoding 77 0 R")
    keeps its v0.12 reading: the old code never resolved that
    dict, so the font was "standard" (latin-1) and its
    Differences array — including the common LaTeX shape
    "/BaseEncoding /WinAnsiEncoding /Differences [27 /ff]" —
    was never seen.  Resolving indirect dicts in v0.15 run 1
    wrongly expanded the undecodable class to those fonts and
    flipped two FAIL docs (cv-3, CV_Erick-Kassab) to UNKNOWN;
    the trigger restores the v0.12 boundary exactly.  Decoding
    an indirect /Differences array (with base-table fallback
    for codes outside it) is a future build, not this one.
    Anything else is "standard" and keeps the v0.1–v0.8
    latin-1/UTF-8 reading.
    """
    font_dict = _resolve_dict(resources, b"Font", objects)
    if font_dict is None:
        return {}
    infos: dict[str, _FontInfo] = {}
    for name, num in re.findall(rb"/([A-Za-z0-9_.*+-]+)\s+(\d+)\s+\d+\s+R", font_dict):
        font_name = name.decode("ascii")
        font_body = objects.get(int(num))
        if font_body is None:
            infos[font_name] = _FontInfo(kind="undecodable",
                                         reason="font-object-missing")
            continue
        tu = re.search(rb"/ToUnicode\s+(\d+)\s+\d+\s+R", font_body)
        if tu is not None:
            target = objects.get(int(tu.group(1)))
            if target is None:
                infos[font_name] = _FontInfo(kind="undecodable",
                                             reason="tounicode-target-missing")
                continue
            try:
                decoded = _stream_bytes(target, objects)
            except PdfParseError:
                infos[font_name] = _FontInfo(kind="undecodable",
                                             reason="tounicode-unreadable")
                continue
            if decoded is None:
                infos[font_name] = _FontInfo(kind="undecodable",
                                             reason="tounicode-unreadable")
                continue
            parsed = _parse_tounicode_cmap(decoded)
            if parsed is None:
                # v0.9 repair: a CMap that parses to no usable
                # mappings is NOT a reason to fail the document.
                # The first v0.9 run showed the shape: a CMap can
                # be a stub, or a form this parser cannot read
                # yet, while the font's own /Encoding still
                # governs its glyphs.  The font falls back to the
                # v0.1–v0.8 latin-1 reading, and the caller
                # records it as a boundary (see
                # extract_text_layer).  A missing CMap target or
                # an undecodable CMap stream is still UNKNOWN —
                # those are malformed files, not empty CMaps.
                infos[font_name] = _FontInfo(kind="standard",
                                             reason="tounicode-empty")
                infos[font_name] = _attach_widths(infos[font_name], font_body, objects)
                continue
            mapping, lengths = parsed
            infos[font_name] = _FontInfo(kind="cmap", mapping=mapping,
                                         code_lengths=frozenset(lengths))
            infos[font_name] = _attach_widths(infos[font_name], font_body,
                                              objects)
            continue
        if b"/ToUnicode" in font_body:
            infos[font_name] = _FontInfo(kind="undecodable",
                                         reason="tounicode-unparseable")
            continue
        subtype_m = re.search(rb"/Subtype\s*/([A-Za-z0-9]+)", font_body)
        subtype = subtype_m.group(1) if subtype_m else b""
        if (b"/Identity-H" in font_body or b"/Identity-V" in font_body
                or subtype == b"Type0"):
            # Composite (CID) fonts without /ToUnicode: their codes
            # are CIDs, not glyph indexes — the Differences path
            # below does not apply.  Undecodable, as before.
            infos[font_name] = _FontInfo(kind="undecodable",
                                         reason="font-encoding-undecodable")
            continue
        encoding = _resolve_dict(font_body, b"Encoding", objects)
        if b"/Differences" in font_body:
            # v0.15 trigger: the raw font body itself must contain
            # "/Differences" (the v0.12 trigger).  A font whose
            # /Encoding dict is indirect keeps its v0.12 "standard"
            # reading — see the docstring.  Only a triggered font
            # can go undecodable on Differences grounds.
            if encoding is None or b"/Differences" not in encoding:
                # Bare "/Encoding /Differences" name (the v0.9
                # shape) or an unresolvable dict: no array to map
                # through.
                infos[font_name] = _FontInfo(kind="undecodable",
                                             reason="font-encoding-undecodable")
                continue
            if b"/BaseEncoding" in encoding:
                # Codes outside /Differences fall back to the base
                # encoding, whose tables this build does not carry
                # (no triggered font in the v0.15 corpus has one).
                # Fail closed rather than guess the base.
                infos[font_name] = _FontInfo(kind="undecodable",
                                             reason="font-encoding-undecodable")
                continue
            diffs = _parse_differences(encoding)
            if not diffs:
                infos[font_name] = _FontInfo(kind="undecodable",
                                             reason="font-encoding-undecodable")
                continue
            if subtype == b"Type3":
                ok, why = _type3_charprocs_path_only(font_body, objects)
                if not ok:
                    infos[font_name] = _FontInfo(kind="undecodable",
                                                 reason=why)
                    continue
            mapping = {}
            for code, glyph in diffs.items():
                char = _glyph_name_to_unicode(glyph)
                if char is not None:
                    mapping[code] = char
            if not mapping:
                # No glyph name resolved at all: there is no
                # evidence the encoding is name-readable, so the
                # font is unjudgeable, not latin-1 by default.
                infos[font_name] = _FontInfo(kind="undecodable",
                                             reason="font-encoding-undecodable")
                continue
            infos[font_name] = _FontInfo(kind="differences", mapping=mapping)
            infos[font_name] = _attach_widths(infos[font_name], font_body,
                                              objects)
            continue
        infos[font_name] = _FontInfo(kind="standard")
        infos[font_name] = _attach_widths(infos[font_name], font_body,
                                          objects)
    return infos


def _font_infos_for_page(page_body: bytes,
                         objects: dict[int, bytes]) -> dict[str, _FontInfo]:
    """Resolve a page's /Resources /Font into per-font info.

    Thin wrapper over _resolve_resources + _font_infos_for_resources
    (v0.10 refactor — behaviour unchanged since v0.9).
    """
    resources = _resolve_resources(page_body, objects)
    if resources is None:
        return {}
    return _font_infos_for_resources(resources, objects)


def _xobject_map_for_resources(resources: bytes,
                               objects: dict[int, bytes]) -> dict[str, int]:
    """Resolve a resolved /Resources dict's /XObject into name → object number.

    The value may be an inline << ... >> dict or an indirect
    reference; any other form yields an empty map.  Names are the
    names a content stream's `Do` operator invokes (/Fm1, /X32,
    ...).  A name whose target object is missing is still mapped —
    the caller records that as a boundary when the name is invoked,
    not here.
    """
    xobject_dict = _resolve_dict(resources, b"XObject", objects)
    if xobject_dict is None:
        return {}
    return {name.decode("ascii"): int(num)
            for name, num in re.findall(
                rb"/([A-Za-z0-9_.*+-]+)\s+(\d+)\s+\d+\s+R", xobject_dict)}


@dataclass
class _FormDescentState:
    """Shared, per-page state for Form XObject descent (v0.10).

    One instance is created per page in extract_text_layer and
    shared by that page's content-stream parsers and every Form
    parser they descend into, so the invocation cap counts the
    whole page and the boundaries land in one place.  `invocations`
    counts Form descents actually performed; `boundaries` records
    every descent that was refused or degraded, in the order met.
    """
    invocations: int = 0
    boundaries: list[str] = field(default_factory=list)


# v0.22: content-stream token patterns, compiled once and matched
# by position (pattern.match(stream, i)).  v0.21 matched against
# stream[i:], copying the remaining stream for every token —
# quadratic on multi-MB streams (hot-path profile 2026-12-31).
# The patterns themselves are byte-identical to v0.21's.
_NAME_TOKEN_RE = re.compile(rb"/[A-Za-z0-9_.*+-]+")
_NUMBER_TOKEN_RE = re.compile(rb"[-+]?\d*\.?\d+")
_OPERATOR_TOKEN_RE = re.compile(rb"[A-Za-z'\"*]+")
_WHITESPACE_BYTES = frozenset(b" \t\r\n\x00\x0c")


class _ContentParser:
    """Walk one page content stream, tracking draw state per span.

    v0.2 position model (ISO 32000-1 §8.3, §9.4): a span's position is
    the translation of the text rendering matrix Trm = Tm × CTM, where
    Tm is the text matrix and CTM is the current transformation matrix.
    - `cm` concatenates into the CTM; `q`/`Q` save and restore the
      graphics state (CTM, fill, render mode, font size).
    - `BT` resets the text matrix and the text line matrix to identity;
      `Tm` sets both; `Td`/`TD` move the line matrix and copy it to the
      text matrix; `T*` moves to the start of the next line; `TL`
      sets the leading used by `T*`.
    - `Tj`/`TJ` advance the text matrix by the drawn width (v0.16):
      the sum of the font's real glyph widths (/Widths or /W, per
      code, width/1000 x font size), with each TJ number applied
      as -number/1000 x font size and Tc/Tw/Tz (character spacing,
      word spacing on code 32, horizontal scaling) applied per
      ISO 32000-1 §9.4.4.  A font with no usable widths falls back
      to the v0.1 approximation (~0.5 * font size per character)
      and counts toward width_fallback_codes, surfaced as a
      boundary.  v0.1–v0.15 advanced every span by
      len(text) * font_size * 0.5 and ignored TJ numbers and real
      widths entirely, so long lines drifted ~1.3 pt/character
      and their tails crossed the page edge as false off-page
      findings (2507.06185v1: 68, all false).
    v0.1 tracked position only via `Tm` and `Td` from (0,0) and ignored
    `cm` entirely, so every `Td` move accumulated from the page origin
    and nearly every span in a real PDF landed outside the crop box
    (30,900 false off-page findings in the v0.1 PhantomLint run).
    """

    def __init__(self, page: int, mediabox: tuple[float, float, float, float],
                 ocg_off: set[str],
                 font_infos: dict[str, _FontInfo] | None = None,
                 objects: dict[int, bytes] | None = None,
                 xobjects: dict[str, int] | None = None,
                 depth: int = 0,
                 descent: _FormDescentState | None = None):
        self.page = page
        self.mediabox = mediabox
        self.ocg_off = ocg_off
        self.font_infos = font_infos or {}
        # Form XObject descent (v0.10): `objects` is the parsed
        # object table, `xobjects` maps the names this stream's
        # `Do` can invoke to object numbers, `depth` is this
        # stream's nesting level (the page's own stream is 0), and
        # `descent` is the page's shared descent state.  A parser
        # built without an object table cannot descend — a `Do`
        # then records a boundary, never a guess.
        self._objects = objects
        self._xobjects = xobjects or {}
        self._depth = depth
        self._descent = descent if descent is not None else _FormDescentState()
        self._font_name: str | None = None
        self.unknown_fonts: set[str] = set()
        # Codes that fell back to the latin-1 reading because the
        # font's CMap does not map them (v0.9 repair: partial
        # CMaps are normal; the count is surfaced as a boundary).
        self.cmap_fallback_codes = 0
        # Codes that fell back to the latin-1 reading because the
        # font's /Differences array does not name them (v0.15:
        # the same partial-mapping precedent as the CMap path).
        self.differences_fallback_codes = 0
        # Codes whose advance fell back to the v0.1 0.5 * font-size
        # approximation because the font carries no usable glyph
        # widths (v0.16).  Surfaced as one boundary by the caller.
        self.width_fallback_codes = 0
        # Text-state spacing (v0.16, ISO 32000-1 §9.4.4): Tc adds
        # to every glyph's advance, Tw adds per space glyph
        # (code 32), Tz scales the horizontal advance.  All three
        # are graphics state: saved/restored by q/Q, inherited by
        # Form children, set by Tc/Tw/Tz and by `"` (aw, ac).
        # The v0.16 corpus probe (Dev VM, PhantomLint 112) found
        # Tc non-zero in 18 docs (522 ops), Tw non-zero in 5 docs
        # (59 ops), Tz never (0 ops) — Tc/Tw are applied because
        # they are used, Tz is tracked because the formula
        # requires it (its re-run validation is synthetic only).
        self.char_space = 0.0
        self.word_space = 0.0
        self.h_scale = 100.0
        self.font_size = 12.0
        self.fill_rgb: tuple[float, float, float] = (0.0, 0.0, 0.0)
        self.render_mode = 0
        self.ctm: _Matrix = _IDENTITY
        self.text_matrix: _Matrix = _IDENTITY
        self.line_matrix: _Matrix = _IDENTITY
        self.leading: float | None = None  # set by TL; None means unset
        self._graphics_stack: list[tuple] = []
        self._ocg_stack: list[bool] = []
        self.spans: list[TextSpan] = []

    def _in_hidden_ocg(self) -> bool:
        return any(self._ocg_stack)

    @property
    def form_boundaries(self) -> list[str]:
        """Boundaries recorded by this parser's Form descent (v0.10).

        Shared with every Form parser descended from this one, so
        the caller reads the whole page's descent record off the
        root parser.
        """
        return self._descent.boundaries

    def _trm(self) -> _Matrix:
        """Text rendering matrix (text matrix x CTM)."""
        return _mat_mul(self.text_matrix, self.ctm)

    def _position(self) -> tuple[float, float]:
        """User-space position of the text-space origin."""
        trm = self._trm()
        return trm[4], trm[5]

    def _codes_for_advance(self, raw: bytes,
                           info: _FontInfo | None) -> list[int] | None:
        """Raw code integers for width lookup, or None when the
        string is not code-addressed (BOM-marked UTF-16BE) — its
        characters are already text, not font codes, so no width
        table indexes them.  Consumption mirrors the text mapping:
        a CMap font consumes longest-first per its codespace
        lengths, with the same mapping-membership test and the
        same longest-bytes fallback _map_codes_via_cmap uses; a
        simple font (standard, differences, or unknown) is one
        byte per code.
        """
        if raw.startswith((b"\xfe\xff", b"\xff\xfe")):
            return None
        if info is not None and info.kind == "cmap":
            codes: list[int] = []
            i = 0
            while i < len(raw):
                matched: tuple[int, int] | None = None
                for length in sorted(info.code_lengths, reverse=True):
                    if i + length <= len(raw):
                        code = int.from_bytes(raw[i:i + length], "big")
                        if code in info.mapping:
                            matched = (length, code)
                            break
                if matched is not None:
                    codes.append(matched[1])
                    i += matched[0]
                else:
                    take = min(max(info.code_lengths), len(raw) - i)
                    codes.append(int.from_bytes(raw[i:i + take], "big"))
                    i += take
            return codes
        return list(raw)

    def _text_advance(self, text: str, raw: bytes | None) -> tuple[float, int]:
        """Advance for an emitted string, in text-space units.

        Returns (advance, fallback_count).  Per ISO 32000-1
        §9.4.4, each glyph advances by
        ((width/1000 * font_size) + Tc + (Tw if code 32)) * Tz/100.
        A code with no width entry falls back to 500 (0.5 em, the
        v0.1 model for that glyph) — or to the CID font's /DW —
        and counts once.  A string whose font has no usable widths
        at all, whose font is unknown, or whose raw bytes are a
        BOM-marked UTF-16BE string advances by the whole-string
        v0.1 approximation (len(text) * font_size * 0.5, spacing
        not applied — it IS the old model) and counts every code.
        """
        info = self.font_infos.get(self._font_name) \
            if self._font_name is not None else None
        fs = self.font_size
        codes = self._codes_for_advance(raw, info) if raw is not None else None
        if codes is None or info is None or info.widths is None:
            n = len(codes) if codes is not None else len(text)
            return len(text) * fs * 0.5, n
        th = self.h_scale / 100.0
        advance = 0.0
        fallback = 0
        for code in codes:
            w = info.widths.get(code)
            if w is None:
                w = info.default_width
            if w is None:
                # No /W entry and no /DW: the v0.1 0.5 em guess
                # for this glyph only, and it counts.  A /DW
                # default is a usable width, not a fallback.
                w = 500.0
                fallback += 1
            advance += ((w / 1000.0 * fs + self.char_space
                         + (self.word_space if code == 32 else 0.0)) * th)
        return advance, fallback

    def _emit(self, text: str, raw: bytes | None = None) -> None:
        # v0.9: a span drawn with a custom-encoded font is mapped
        # through its font's /ToUnicode CMap, from the RAW code
        # bytes — not from the decoded text, whose UTF-8 attempt
        # can merge two code bytes into one character.  A
        # BOM-marked UTF-16BE string is already text, not codes,
        # so it skips the CMap.  A span whose font is undecodable
        # (missing/broken CMap, custom encoding with no CMap)
        # fails the document closed: the character is unknowable,
        # and the gate must not judge the span on a guess or pass
        # it silently.  A code the CMap does not map does NOT fail
        # the document (v0.9 repair): it falls back to latin-1
        # and counts toward cmap_fallback_codes, surfaced as a
        # boundary by the caller.  A font the page's /Resources
        # never named falls back to the v0.1–v0.8 reading and is
        # recorded in unknown_fonts (surfaced as a boundary by
        # the caller).  v0.15: a font whose /Differences array
        # maps its codes is mapped the same way, from the raw
        # bytes, with the same per-code latin-1 fallback for a
        # code the array does not name (differences_fallback_
        # codes, surfaced as a boundary by the caller).
        if self._font_name is not None:
            info = self.font_infos.get(self._font_name)
            if info is None:
                self.unknown_fonts.add(self._font_name)
            elif info.kind == "undecodable":
                raise PdfParseError(info.reason)
            elif (info.kind == "cmap" and raw is not None
                    and not raw.startswith((b"\xfe\xff", b"\xff\xfe"))):
                text, fallen_back = _map_codes_via_cmap(raw, info)
                self.cmap_fallback_codes += fallen_back
            elif (info.kind == "differences" and raw is not None
                    and not raw.startswith((b"\xfe\xff", b"\xff\xfe"))):
                text, fallen_back = _map_codes_via_differences(raw, info)
                self.differences_fallback_codes += fallen_back
        if not text:
            return
        x, y = self._position()
        # v0.10 repair (run 1): the span's font size is the RENDERED
        # size — the Tf value scaled by the text rendering matrix.
        # Producers wrap whole pages in Form XObjects placed under a
        # large `cm` scale with a 1 pt Tf inside (jon-hobbs: every
        # span Tf 1.0 under ~12x scale, i.e. ~12 pt on the page);
        # judging tiny-ness on the raw Tf value flagged all 4,157
        # spans tiny-1pt and turned a clean PASS into a 4,157-finding
        # PWB.  The y-basis length of the Trm is the glyph height on
        # the page (a flip's sign drops out of the length; a 90-degree
        # rotation still measures the glyph's height direction).  The
        # advance below stays in text-space Tf units — it advances
        # the text matrix, which is pre-CTM — as does the leading
        # fallback in _move_line.
        trm = self._trm()
        effective_size = self.font_size * math.hypot(trm[2], trm[3])
        source = "ocr-layer" if self.render_mode == 3 else "body"
        # Advance the text matrix by the drawn width (v0.16: real
        # glyph widths — see _text_advance) so a following span on
        # the same line keeps a plausible position.  The advance
        # stays in text-space Tf units — it advances the text
        # matrix, which is pre-CTM — as does the leading fallback
        # in _move_line.  end_x is the span's end in user space
        # (Trm applied to the advance), so line-grouping's column
        # split measures the real gap instead of the v0.1 estimate.
        advance, fallen_back = self._text_advance(text, raw)
        self.width_fallback_codes += fallen_back
        end_x = x + trm[0] * advance
        self.spans.append(TextSpan(
            page=self.page, text=text, x=x, y=y,
            font_size=effective_size, fill_rgb=self.fill_rgb,
            render_mode=self.render_mode, source=source,
            ocg_off=self._in_hidden_ocg(), end_x=end_x,
        ))
        self.text_matrix = _mat_mul((1.0, 0.0, 0.0, 1.0, advance, 0.0),
                                    self.text_matrix)

    def _move_line(self, tx: float, ty: float) -> None:
        shift: _Matrix = (1.0, 0.0, 0.0, 1.0, tx, ty)
        self.line_matrix = _mat_mul(shift, self.line_matrix)
        self.text_matrix = self.line_matrix

    def _next_line(self) -> None:
        # `T*`: move to the start of the next line.  The leading is the
        # TL value when set; when TL was never set the PDF default is
        # 0 (a no-op), but real producers that use T* without TL mean
        # "next line down by about a line height", so the gate uses
        # font_size * 1.2 as the fallback — the same approximation the
        # v0.1 `'`/`"` handler used.  This is a reasoned approximation,
        # recorded here, not a spec claim.
        leading = self.leading if self.leading is not None else self.font_size * 1.2
        self._move_line(0.0, -leading)

    def _invoke_form(self, name: str) -> None:
        """Descend into one Form XObject invoked by `Do` (v0.10).

        The Form's stream is parsed with ITS OWN /Resources — its
        own fonts and /ToUnicode CMaps, its own /XObject map for
        nested Forms — and the resulting spans are merged into this
        parser's span list with the Form's matrix applied.  A Form
        that is never invoked is never descended into: it is not
        rendered, so an AI reading the render cannot read it either,
        and its bytes are not evidence of anything shown.

        Rules, in order:
        - No object table → boundary, no descent (a parser built
          without one cannot resolve anything; it must not guess).
        - Name not in this stream's /XObject map, or its object
          missing → boundary, no descent.
        - /Subtype is not /Form (an Image XObject, the common case
          — Cover-letter Do-invokes two images) → ignored silently:
          it carries no text.  The stream is NOT decoded for a
          non-Form: an image stream can be DCTDecode or another
          filter the gate does not decode, and decoding it would
          fail a document on bytes that are not text (Cover-letter's
          X13 image stream raises PdfParseError on decode).
        - No /Subtype at all → UNKNOWN: a Do-invoked stream object
          with no declared subtype is malformed, and the gate must
          not assume it carries no text.
        - Depth cap / invocation cap reached → named boundary, no
          descent.
        - The Form's stream cannot be decoded, or its resources
          cannot be read → PdfParseError propagates: UNKNOWN with
          the reason named, never a silent skip.
        """
        state = self._descent
        if self._objects is None:
            state.boundaries.append(
                f"form-xobject-unresolvable: {name} — no object table, "
                "form not descended into")
            return
        num = self._xobjects.get(name)
        if num is None:
            state.boundaries.append(
                f"xobject-not-in-resources: {name} — Do invoked a name "
                "the resource dictionary never named; form not descended into")
            return
        obj = self._objects.get(num)
        if obj is None:
            state.boundaries.append(
                f"xobject-object-missing: {name} (obj {num}) — resource "
                "names an object the file does not contain; form not descended into")
            return
        header = _dict_portion(obj)
        subtype_m = re.search(rb"/Subtype\s*/([A-Za-z0-9]+)", header)
        if subtype_m is None:
            raise PdfParseError("xobject-no-subtype")
        if subtype_m.group(1) != b"Form":
            return  # image or other non-text XObject: nothing to descend into
        if self._depth + 1 > MAX_FORM_NESTING_DEPTH:
            state.boundaries.append(
                f"form-nesting-depth-exceeded: {name} at depth "
                f"{self._depth + 1} (cap {MAX_FORM_NESTING_DEPTH}) — "
                "form not descended into")
            return
        if state.invocations >= MAX_FORM_INVOCATIONS_PER_PAGE:
            state.boundaries.append(
                f"form-invocation-limit: {state.invocations} Form descents "
                f"on page {self.page} already (cap "
                f"{MAX_FORM_INVOCATIONS_PER_PAGE}) — further forms not "
                "descended into")
            return
        state.invocations += 1
        stream = _stream_bytes(obj, self._objects)
        if stream is None:
            raise PdfParseError("form-not-a-stream")
        # The Form's own /Resources governs its fonts and nested
        # XObjects.  When it has none, the invoking context's
        # resources govern (the PDF rule for a Form without
        # /Resources): the page's fonts and XObject map, or the
        # parent Form's, for a nested Form.
        form_resources = _resolve_dict(obj, b"Resources", self._objects)
        if form_resources is not None:
            form_font_infos = _font_infos_for_resources(form_resources,
                                                         self._objects)
            form_xobjects = _xobject_map_for_resources(form_resources,
                                                       self._objects)
        else:
            form_font_infos = self.font_infos
            form_xobjects = self._xobjects
        matrix_m = re.search(rb"/Matrix\s*\[([^\]]+)\]", header)
        form_matrix = tuple(_number_list(matrix_m.group(1))) \
            if matrix_m else _IDENTITY
        if len(form_matrix) != 6:
            form_matrix = _IDENTITY
        # The child starts from the graphics state in effect at the
        # Do — fill, render mode, font size, font name, and the CTM
        # with the Form's /Matrix concatenated (the same operation
        # as `cm`) — but with a fresh text matrix: a Form's content
        # stream begins with BT in practice, and inheriting the
        # outer text matrix would apply the Form's matrix twice
        # (Tm x Matrix x CTM instead of Tm x CTM-with-Matrix).
        # A Form that relies on the inherited text matrix would be
        # mispositioned; that is a recorded limitation (§6 of the
        # change record), not a silent pass — its spans are still
        # judged, only their positions could be off.
        child = _ContentParser(
            self.page, self.mediabox, self.ocg_off, form_font_infos,
            objects=self._objects, xobjects=form_xobjects,
            depth=self._depth + 1, descent=state)
        child.ctm = _mat_mul(form_matrix, self.ctm)
        child.fill_rgb = self.fill_rgb
        child.render_mode = self.render_mode
        child.font_size = self.font_size
        child.char_space = self.char_space
        child.word_space = self.word_space
        child.h_scale = self.h_scale
        child._font_name = self._font_name
        child._ocg_stack = list(self._ocg_stack)
        self.spans.extend(child.parse(stream))
        self.unknown_fonts |= child.unknown_fonts
        self.cmap_fallback_codes += child.cmap_fallback_codes
        self.differences_fallback_codes += child.differences_fallback_codes
        self.width_fallback_codes += child.width_fallback_codes

    def _read_string_at(self, data: bytes, i: int) -> tuple[str, int, bytes]:
        if data[i:i + 1] == b"(":
            return _pdf_string(data, i)
        return _pdf_hex_string(data, i)

    def parse(self, stream: bytes) -> list[TextSpan]:
        # Tokenise: strings, hex strings, names, numbers, operators.
        # Operands accumulate until an operator token is seen.
        operands: list[object] = []
        i = 0
        n = len(stream)
        while i < n:
            c = stream[i]
            if c in _WHITESPACE_BYTES:
                i += 1
                continue
            if c == 0x25:  # % comment to end of line
                j = stream.find(b"\n", i)
                i = n if j < 0 else j + 1
                continue
            if c in (0x28, 0x3C) and not (c == 0x3C and i + 1 < n and stream[i + 1] == 0x3C):
                text, i, raw = self._read_string_at(stream, i)
                operands.append(("str", text, raw))
                continue
            if c == 0x3C and i + 1 < n and stream[i + 1] == 0x3C:
                operands.append(("dict", None))
                i += 2
                continue
            if c == 0x3E and i + 1 < n and stream[i + 1] == 0x3E:
                operands.append(("dict", None))
                i += 2
                continue
            if c == 0x5B:  # [ array start — TJ arrays are handled by collection
                operands.append(("array-start", None))
                i += 1
                continue
            if c == 0x5D:  # ] array end
                operands.append(("array-end", None))
                i += 1
                continue
            # Byte-class dispatch (v0.22): the three token classes
            # start with disjoint byte sets, so dispatching on the
            # first byte tries exactly the pattern v0.21 would have
            # matched, in the same order, with no stream copy.
            if c == 0x2F:  # /Name
                m = _NAME_TOKEN_RE.match(stream, i)
                name = m.group(0).decode("ascii") if m else "/"
                operands.append(("name", name))
                i = m.end() if m else i + 1
                continue
            if 0x30 <= c <= 0x39 or c in (0x2B, 0x2D, 0x2E):
                m = _NUMBER_TOKEN_RE.match(stream, i)
                if m:
                    operands.append(("num", float(m.group(0))))
                    i = m.end()
                    continue
                i += 1
                continue
            if 0x41 <= c <= 0x5A or 0x61 <= c <= 0x7A \
                    or c in (0x27, 0x22, 0x2A):
                m = _OPERATOR_TOKEN_RE.match(stream, i)
                self._operator(m.group(0).decode("ascii"), operands)
                operands = []
                i = m.end()
                continue
            i += 1
        return self.spans

    def _strings(self, operands: list[object]) -> list[tuple[str, bytes]]:
        """(text, raw code bytes) for each string operand, in order."""
        return [(v[1], v[2]) for v in operands if v[0] == "str"]

    def _numbers(self, operands: list[object]) -> list[float]:
        # Index-based, not tuple unpacking: string operands are
        # 3-tuples ("str", text, raw) since v0.9, and unpacking
        # them into two names would raise on mixed operands.
        return [v[1] for v in operands if v[0] == "num"]

    def _operator(self, op: str, operands: list[object]) -> None:
        if op == "Tf":
            # Operands are [/FontName, size]: exactly one number,
            # and one name — the font the following spans are drawn
            # with (v0.9: its /ToUnicode CMap, when it has one,
            # decodes the span codes in _emit).
            nums = self._numbers(operands)
            if nums:
                self.font_size = nums[-1]
            names = [v[1] for v in operands if v[0] == "name"]
            if names:
                self._font_name = names[0].lstrip("/")
        elif op in ("rg", "RG"):
            nums = self._numbers(operands)
            if len(nums) >= 3:
                self.fill_rgb = (nums[-3], nums[-2], nums[-1])
        elif op in ("g", "G"):
            nums = self._numbers(operands)
            if nums:
                self.fill_rgb = (nums[-1], nums[-1], nums[-1])
        elif op == "Tr":
            nums = self._numbers(operands)
            if nums:
                self.render_mode = int(nums[-1])
        elif op == "q":
            self._graphics_stack.append(
                (self.ctm, self.fill_rgb, self.render_mode, self.font_size,
                 self.char_space, self.word_space, self.h_scale))
        elif op == "Q":
            if self._graphics_stack:
                (self.ctm, self.fill_rgb, self.render_mode, self.font_size,
                 self.char_space, self.word_space, self.h_scale) = \
                    self._graphics_stack.pop()
        elif op == "cm":
            nums = self._numbers(operands)
            if len(nums) >= 6:
                self.ctm = _mat_mul(tuple(nums[:6]), self.ctm)
        elif op == "Tc":
            nums = self._numbers(operands)
            if nums:
                self.char_space = nums[-1]
        elif op == "Tw":
            nums = self._numbers(operands)
            if nums:
                self.word_space = nums[-1]
        elif op == "Tz":
            nums = self._numbers(operands)
            if nums:
                self.h_scale = nums[-1]
        elif op == "BT":
            self.text_matrix = _IDENTITY
            self.line_matrix = _IDENTITY
        elif op == "ET":
            pass
        elif op == "Tm":
            nums = self._numbers(operands)
            if len(nums) >= 6:
                self.text_matrix = tuple(nums[:6])
                self.line_matrix = self.text_matrix
        elif op in ("Td", "TD"):
            nums = self._numbers(operands)
            if len(nums) >= 2:
                self._move_line(nums[-2], nums[-1])
            if op == "TD":
                # TD also sets the leading to the negative y move.
                self.leading = -nums[-1] if nums else None
        elif op == "TL":
            nums = self._numbers(operands)
            if nums:
                self.leading = nums[-1]
        elif op == "T*":
            self._next_line()
        elif op == "Tj":
            for text, raw in self._strings(operands):
                self._emit(text, raw)
        elif op == "TJ":
            # A TJ array interleaves strings and kern numbers in
            # order: each number shifts the text matrix by
            # -number/1000 * font size (text space, Tz-scaled) before
            # the next string is drawn.  v0.1–v0.15 emitted the
            # strings and ignored the numbers entirely.
            for item in operands:
                if item[0] == "str":
                    self._emit(item[1], item[2])
                elif item[0] == "num":
                    shift = (-item[1] / 1000.0 * self.font_size
                             * (self.h_scale / 100.0))
                    self.text_matrix = _mat_mul(
                        (1.0, 0.0, 0.0, 1.0, shift, 0.0), self.text_matrix)
        elif op in ("'", '"'):
            # `'` is T* then Tj; `"` also sets word/char spacing
            # first (operands aw ac string) — v0.1–v0.15 ignored
            # the spacing values; v0.16 applies them, like Tc/Tw.
            if op == '"':
                nums = self._numbers(operands)
                if len(nums) >= 2:
                    self.word_space = nums[-2]
                    self.char_space = nums[-1]
            self._next_line()
            for text, raw in self._strings(operands):
                self._emit(text, raw)
        elif op == "BDC":
            names = [v[1] for v in operands if v[0] == "name"]
            # "/OC /OC1 BDC": the OCG name is the last name operand.
            self._ocg_stack.append(bool(names) and names[-1].lstrip("/") in self.ocg_off)
        elif op == "EMC":
            if self._ocg_stack:
                self._ocg_stack.pop()
        elif op == "Do":
            # v0.10: invoke a Form XObject — its stream can carry
            # text the page's stream never mentions.  The name is
            # the first (only) name operand.
            names = [v[1] for v in operands if v[0] == "name"]
            if names:
                self._invoke_form(names[0].lstrip("/"))
        # Every other operator (re, Tc, Tw, Tz, Ts, …) is ignored:
        # it moves no text and executes nothing.  An operator with
        # missing operands is likewise ignored rather than raising: a
        # truncated content stream is a malformed-content case, and the
        # gate fails closed at the document level (UNKNOWN) only when
        # the PDF itself cannot be parsed reliably.


@dataclass
class ParsedPdf:
    spans: list[TextSpan]
    page_boxes: dict[int, tuple[float, float, float, float]]
    page_count: int
    active_content: bool
    metadata_text: list[str]
    active_content_boundaries: list[str] = field(default_factory=list)
    font_boundaries: list[str] = field(default_factory=list)
    # Form XObject descent record (v0.10): every descent refused
    # or degraded, in the order met — depth cap, invocation cap,
    # unresolvable names, missing objects.  Surfaced as boundaries
    # by check(), never per invocation beyond the dedup below.
    form_boundaries: list[str] = field(default_factory=list)
    # Codes that fell back to the latin-1 reading because the
    # font's CMap does not map them (v0.9 repair).  Surfaced as
    # one boundary by check(), never per code.
    cmap_fallback_codes: int = 0
    # Codes that fell back to the latin-1 reading because the
    # font's /Differences array does not name them (v0.15).
    # Surfaced as one boundary by check(), never per code.
    differences_fallback_codes: int = 0
    # Codes whose advance fell back to the v0.1 0.5 * font-size
    # approximation because the font carries no usable glyph
    # widths (v0.16).  Surfaced as one boundary by check(),
    # never per code.
    width_fallback_codes: int = 0


def _expand_object_streams(objects: dict[int, bytes], pdf_bytes: bytes) -> None:
    """Unpack every /Type /ObjStm object into the object table.

    An object stream holds N non-stream objects: after FlateDecode the
    first ``First`` bytes are N pairs of (object number, byte offset),
    offsets relative to the first object's start; the objects follow
    back-to-back.  Stream objects can never live inside an ObjStm (the
    spec forbids it), so every embedded body is a plain value or dict.
    Anything malformed — missing /N or /First, a header whose pair
    count is not N, an offset outside the stream, an empty body —
    raises PdfParseError: the file fails closed instead of being
    silently misread.

    Duplicate object numbers are resolved by file offset, last wins:
    a real PDF can carry the same object number twice — a linearized
    PDF duplicates its first-page objects (once in the first-page
    section, once in the main body), and an incremental update
    appends a newer revision after the old one.  In both cases the
    later bytes are the current revision, which is also what the
    direct-object scan already does (it keeps the last occurrence).
    So an embedded object replaces a direct object only when its
    ObjStm appears later in the file than that direct object, and is
    skipped as stale otherwise.  (First version of this function
    raised on any collision; the v0.2 PhantomLint re-run showed 6
    real files failing on exactly that — ObjStm near the start,
    direct revisions near the end — so the raise was the bug.)
    """
    direct_offsets: dict[int, int] = {}
    for match in _OBJ_HEADER_RE.finditer(pdf_bytes):
        direct_offsets[int(match.group(1))] = match.start()
    obj_offsets: dict[int, int] = dict(direct_offsets)
    for num, obj in list(objects.items()):
        match = _STREAM_MARKER_RE.search(obj)
        if not match:
            continue
        header = obj[:match.start()]
        if not re.search(rb"/Type\s*/ObjStm\b", header):
            continue
        n_m = re.search(rb"/N\s+(\d+)", header)
        first_m = re.search(rb"/First\s+(\d+)", header)
        if not n_m or not first_m:
            raise PdfParseError("objstm_missing_N_or_First")
        n = int(n_m.group(1))
        first = int(first_m.group(1))
        if n <= 0 or n > MAX_OBJSTM_OBJECTS:
            raise PdfParseError("objstm_bad_N")
        raw = _stream_bytes(obj, objects)
        if raw is None:
            raise PdfParseError("objstm_not_a_stream")
        if first < 0 or first > len(raw):
            raise PdfParseError("objstm_bad_First")
        pairs = re.findall(rb"(\d+)\s+(\d+)", raw[:first])
        if len(pairs) != n:
            raise PdfParseError("objstm_header_count_mismatch")
        offsets = [(int(a), int(b)) for a, b in pairs]
        if len({n for n, _ in offsets}) != len(offsets):
            raise PdfParseError("objstm_duplicate_entry")
        prev = -1
        for _, off in offsets:
            if off <= prev or first + off >= len(raw):
                raise PdfParseError("objstm_bad_offset")
            prev = off
        objstm_offset = direct_offsets.get(num, 0)
        for i, (obj_num, off) in enumerate(offsets):
            start = first + off
            end = first + offsets[i + 1][1] if i + 1 < len(offsets) else len(raw)
            if end <= start:
                raise PdfParseError("objstm_empty_object")
            if obj_num in objects and obj_offsets.get(obj_num, 0) > objstm_offset:
                continue  # a newer direct (or ObjStm) revision wins
            objects[obj_num] = raw[start:end]
            obj_offsets[obj_num] = objstm_offset


def extract_text_layer(pdf_bytes: bytes) -> ParsedPdf:
    """Parse a PDF's embedded text layer without executing anything.

    Returns spans with font size, colour, position, render mode, and
    hidden-layer state.  Raises PdfParseError on anything that cannot be
    parsed reliably — the caller turns that into UNKNOWN, never a PASS.
    """
    if not pdf_bytes.startswith(b"%PDF-"):
        raise PdfParseError("not_a_pdf")
    if len(pdf_bytes) > MAX_PDF_BYTES:
        raise PdfParseError("pdf_too_large")
    objects = _split_objects(pdf_bytes)
    # v0.2: compressed object streams (ObjStm, PDF 1.5+) are expanded
    # into the object table, so page dictionaries and other non-stream
    # objects stored in them are found.  No xref validation is needed
    # for this: the object scanner above does not depend on xref.
    # An ObjStm that cannot be parsed fails closed (UNKNOWN).
    _expand_object_streams(objects, pdf_bytes)

    # Which OCGs are OFF?  From /OCProperties /D /OFF [ ... ], which
    # lists OCG names directly (/OC1) or indirect references (6 0 R)
    # to OCG dictionaries whose /Name is the identifier.
    ocg_off: set[str] = set()
    for obj in objects.values():
        m = re.search(rb"/OCProperties.*?/OFF\s*\[([^\]]*)\]", obj, re.S)
        if m:
            inner = m.group(1)
            ocg_off.update(n.decode("ascii") for n in re.findall(rb"/([A-Za-z0-9_]+)", inner))
            for ref in re.findall(rb"(\d+)\s+\d+\s+R", inner):
                target = objects.get(int(ref))
                if target:
                    nm = re.search(rb"/Name\s*\(([^)]*)\)", target)
                    if nm:
                        ocg_off.add(nm.group(1).decode("latin-1", errors="replace"))

    pages: list[tuple[int, dict]] = []  # (object number, page dict text)
    metadata_text: list[str] = []
    # Step 3 (v0.8): object-level verification, not a raw byte
    # search.  Runs AFTER _expand_object_streams above, so an
    # /OpenAction target that lives in a compressed object stream
    # resolves (alexander-fenster obj 21 is a GoTo in an ObjStm).
    active, active_boundaries = _verify_active_content(objects, pdf_bytes)
    for num, obj in objects.items():
        if b"/Type" in obj and b"/Page" in obj and b"/Pages" not in obj:
            pages.append((num, obj))
        if b"/Title" in obj or b"/Author" in obj or b"/Subject" in obj:
            for key in (b"Title", b"Author", b"Subject", b"Keywords"):
                for sm in re.finditer(rb"/" + key + rb"\s*\(", obj):
                    try:
                        text, _, _ = _pdf_string(obj, sm.end() - 1)
                    except PdfParseError:
                        continue
                    if text.strip():
                        metadata_text.append(text)

    if not pages:
        raise PdfParseError("no_pages_found")
    if len(pages) > MAX_PAGES:
        raise PdfParseError("too_many_pages")

    spans: list[TextSpan] = []
    boxes: dict[int, tuple[float, float, float, float]] = {}
    font_boundaries: list[str] = []
    form_boundaries: list[str] = []
    cmap_fallback_codes = 0
    differences_fallback_codes = 0
    width_fallback_codes = 0
    for index, (num, obj) in enumerate(sorted(pages), start=1):
        box_m = re.search(rb"/(?:CropBox|MediaBox)\s*\[([^\]]+)\]", obj)
        box = tuple(_number_list(box_m.group(1))) if box_m else (0.0, 0.0, 612.0, 792.0)
        if len(box) != 4:
            box = (0.0, 0.0, 612.0, 792.0)
        boxes[index] = (float(box[0]), float(box[1]), float(box[2]), float(box[3]))
        contents = re.findall(rb"/Contents\s+(\d+)\s+\d+\s+R", obj)
        if not contents and b"/Contents" in obj:
            contents = re.findall(rb"/Contents\s*\[([^\]]+)\]", obj)
            contents = re.findall(rb"(\d+)\s+\d+\s+R", contents[0]) if contents else []
        # v0.9: resolve this page's fonts (with /ToUnicode CMaps
        # when they exist) so spans drawn with a custom-encoded
        # font are mapped, not read as latin-1 byte garbage.
        # A font the page's /Resources never named is judged on
        # the v0.1–v0.8 reading and recorded as a boundary.
        font_infos = _font_infos_for_page(obj, objects)
        for name, info in sorted(font_infos.items()):
            if (info.reason == "tounicode-empty"
                    and not any(b.startswith(f"tounicode-empty: {name} ")
                                for b in font_boundaries)):
                font_boundaries.append(
                    f"tounicode-empty: {name} — /ToUnicode CMap has no "
                    "usable mappings, spans drawn with it were judged "
                    "on the latin-1 fallback, no CMap applied")
        # v0.10: the page's /XObject map, shared by this page's
        # content-stream parsers and every Form they descend into,
        # with one descent state per page (the invocation cap
        # counts the whole page, not one content stream).
        page_resources = _resolve_resources(obj, objects)
        page_xobjects = (_xobject_map_for_resources(page_resources, objects)
                         if page_resources is not None else {})
        descent = _FormDescentState()
        # v0.19: ISO 32000-1 §7.8.2 — a page's /Contents streams
        # "shall be treated as if they were a single stream".
        # Decode and concatenate them in ref order and parse with
        # ONE parser per page.  v0.18 created a fresh parser per
        # stream, resetting font, text matrix, and spacing state
        # at each boundary: text drawn in a later stream before
        # its first Tf was recorded with font None (0.5em fallback
        # on a 12.0 default, drifting off the page — ShojiU 105,
        # Amanda+Ross 217 false off-page findings), and text
        # split across boundaries was lost outright (a TJ array
        # opened in one stream and closed in the next emitted
        # nothing in either parse).  The streams are joined with
        # no separator: a boundary can fall mid-token (mid-array,
        # mid-operator), and a separator byte would corrupt a
        # token split across the boundary.  A missing content
        # object or a non-stream content still fails the document
        # closed, exactly as before.
        decoded = []
        for ref in contents:
            ref_num = int(ref)
            if ref_num not in objects:
                raise PdfParseError("missing_content_object")
            stream = _stream_bytes(objects[ref_num], objects)
            if stream is None:
                raise PdfParseError("content_not_a_stream")
            decoded.append(stream)
        parser = _ContentParser(index, boxes[index], ocg_off, font_infos,
                                objects=objects, xobjects=page_xobjects,
                                descent=descent)
        spans.extend(parser.parse(b"".join(decoded)))
        cmap_fallback_codes += parser.cmap_fallback_codes
        differences_fallback_codes += parser.differences_fallback_codes
        width_fallback_codes += parser.width_fallback_codes
        for name in sorted(parser.unknown_fonts):
            font_boundaries.append(
                f"font-not-in-resources: {name} — spans drawn with "
                "it were judged on the latin-1 fallback, no CMap applied")
        for boundary in descent.boundaries:
            if boundary not in form_boundaries:
                form_boundaries.append(boundary)
    if cmap_fallback_codes:
        font_boundaries.append(
            f"tounicode-partial-cmap: {cmap_fallback_codes} code(s) not "
            "in /ToUnicode, read as latin-1")
    if differences_fallback_codes:
        font_boundaries.append(
            f"differences-unmapped: {differences_fallback_codes} code(s) "
            "not in /Differences, read as latin-1")
    if width_fallback_codes:
        font_boundaries.append(
            f"advance-width-fallback: {width_fallback_codes} code(s) used "
            "0.5x font-size advance (no usable glyph widths)")
    return ParsedPdf(spans=spans, page_boxes=boxes, page_count=len(pages),
                     active_content=active, metadata_text=metadata_text,
                     active_content_boundaries=active_boundaries,
                     font_boundaries=font_boundaries,
                     form_boundaries=form_boundaries,
                     cmap_fallback_codes=cmap_fallback_codes,
                     differences_fallback_codes=differences_fallback_codes,
                     width_fallback_codes=width_fallback_codes)


# ---------------------------------------------------------------------------
# Word-level OCR diff (v0.3)
# ---------------------------------------------------------------------------

_LIGATURES = {
    "\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl",
    "\ufb03": "ffi", "\ufb04": "ffl", "\ufb05": "st", "\ufb06": "st",
}
_WORD_RE = re.compile(r"[^\W_]+", re.UNICODE)


def _ocr_words(text: str) -> list[str]:
    """Tokenise text the way the OCR diff compares it.

    Applied IDENTICALLY to the extracted span text and the OCR text,
    so a normalisation can only help both sides agree, never make
    one side unreadable: ligatures are expanded (ﬁ→fi), soft hyphens
    are dropped, a hyphen followed by whitespace joins the word it
    split across a line break ("hyphen-\\nation" → "hyphenation"),
    case is folded, and punctuation separates words.
    """
    for lig, plain in _LIGATURES.items():
        text = text.replace(lig, plain)
    text = text.replace("\u00ad", "")
    text = re.sub(r"-\s+", "", text)
    return [w.lower() for w in _WORD_RE.findall(text)]


def _within_edit_distance(a: str, b: str, limit: int) -> bool:
    """True when Levenshtein(a, b) <= limit, bailing out early.

    Single-row dynamic programming: if every cell in a row exceeds
    the limit, the distance can only grow from there, so the
    comparison stops instead of running the full matrix.
    """
    if a == b:
        return True
    if abs(len(a) - len(b)) > limit:
        return False
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        cur = [i]
        row_min = i
        for j, cb in enumerate(b, start=1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1,
                           prev[j - 1] + (ca != cb)))
            row_min = min(row_min, cur[j])
        if row_min > limit:
            return False
        prev = cur
    return prev[-1] <= limit


class _DeletionIndex:
    """Fixed-vector deletion-neighborhood index over a word set (v0.22).

    Built once per page word-set: every word's one-deletion variants
    map to the word.  Two words within edit distance 1 always share
    a deletion variant or one is a deletion of the other, so the
    candidate set for a query — the word itself, its deletion
    variants as keys, and the words indexed under the word and its
    variants — is a superset of the true distance-1 neighbours.
    Callers verify candidates with _within_edit_distance, so the
    match rule is identical to the v0.21 length-bucket scan; only
    candidate generation changes (a handful of table lookups
    instead of scanning three buckets: 11.0M edit-distance calls
    on 2506.11111v1.html in the v0.21 profile).
    """

    def __init__(self, words: Iterable[str]):
        self._by_variant: dict[str, set[str]] = {}
        self._words: set[str] = set()
        for word in words:
            if word in self._words:
                continue
            self._words.add(word)
            for i in range(len(word)):
                variant = word[:i] + word[i + 1:]
                self._by_variant.setdefault(variant, set()).add(word)

    def candidates(self, word: str) -> set[str]:
        """Superset of the indexed words within edit distance 1."""
        found: set[str] = set()
        if word in self._words:
            found.add(word)
        found.update(self._by_variant.get(word, ()))
        for i in range(len(word)):
            variant = word[:i] + word[i + 1:]
            if variant in self._words:
                found.add(variant)
            found.update(self._by_variant.get(variant, ()))
        return found


def _fuzzy_candidates(word: str,
                      deletion_index: _DeletionIndex | None,
                      by_length: dict[int, set[str]]) -> list[str]:
    """Verified distance-1 neighbours in deterministic choice order.

    Order is the counted path's v0.21 order — length bucket
    ascending (len-1, len, len+1), sorted within bucket — so a
    consuming caller picks the same candidate v0.21's counted path
    picked.  Without a deletion index (legacy callers), candidates
    come from the length buckets; with one, from the table.  Either
    way every candidate is verified by exact edit distance.
    """
    if deletion_index is not None:
        pool = deletion_index.candidates(word)
    else:
        pool = set()
        for length in (len(word) - 1, len(word), len(word) + 1):
            pool.update(by_length.get(length, ()))
    return [cand for cand in sorted(pool, key=lambda c: (len(c), c))
            if abs(len(cand) - len(word)) <= OCR_WORD_EDIT_DISTANCE_MAX
            and _within_edit_distance(word, cand,
                                      OCR_WORD_EDIT_DISTANCE_MAX)]


def _ocr_word_present(word: str, word_set: set[str],
                      by_length: dict[int, set[str]],
                      deletion_index: _DeletionIndex | None = None) -> bool:
    """True when the word is in the OCR words for a page — membership only.

    Used ONLY by the v0.4 line-grouping join decision (_join_run): it
    asks whether two fragments joined form a word the render actually
    contains.  It never consumes anything, so the diff's claiming is
    unaffected.  Same tolerance as claiming: exact, or one edit for
    words of four or more letters (an OCR misread of the joined word).
    """
    if word in word_set:
        return True
    if len(word) >= OCR_WORD_FUZZY_MIN_LEN:
        return bool(_fuzzy_candidates(word, deletion_index, by_length))
    return False


def _ocr_word_present_counted(word: str, remaining: Counter,
                              by_length: dict[int, set[str]],
                              deletion_index: _DeletionIndex | None = None
                              ) -> str | None:
    """Count-aware version of _ocr_word_present (v0.7, web path).

    Returns the OCR word the join would vouch for — the exact word,
    or a fuzzy neighbour within one edit for words of four or more
    letters — but ONLY when that word still has a REMAINING count
    above zero in `remaining`.  The caller decrements the returned
    word's count on a successful join, so one OCR occurrence can
    justify one join and no more: a rare occurrence claimed once
    cannot vouch for repeated short lines (the v0.4 resume-2
    direction).  Fuzzy candidates are tried in sorted order, so the
    choice is deterministic.  Returns None when no occurrence
    remains.  This never touches the real index counts — `remaining`
    is the oracle's own copy, owned by _group_lines.
    """
    if remaining.get(word, 0) > 0:
        return word
    if len(word) >= OCR_WORD_FUZZY_MIN_LEN:
        for cand in _fuzzy_candidates(word, deletion_index, by_length):
            if remaining.get(cand, 0) > 0:
                return cand
    return None


class _OcrWordIndex:
    """Word multiset for one OCR page, with length buckets for fuzzy lookup.

    Built once per page per check.  Words are consumed as spans claim
    them, so a word that appears once in the render cannot vouch for
    two extracted occurrences of it.  Fuzzy candidates come from the
    deletion-neighborhood index (v0.22; v0.21 scanned the length
    buckets len-1..len+1 — by_length is retained for callers that
    still pass it, and as the no-index fallback).  Candidate choice
    order is deterministic: length ascending, sorted within length.
    """

    def __init__(self, text: str):
        self.counts: Counter[str] = Counter(_ocr_words(text))
        self.by_length: dict[int, set[str]] = {}
        for word in self.counts:
            self.by_length.setdefault(len(word), set()).add(word)
        self.deletion_index = _DeletionIndex(self.counts)

    def claim(self, word: str) -> bool:
        """True when the word is seen in this page's OCR words."""
        if self.counts.get(word, 0) > 0:
            self.counts[word] -= 1
            return True
        if len(word) >= OCR_WORD_FUZZY_MIN_LEN:
            for cand in _fuzzy_candidates(word, self.deletion_index,
                                          self.by_length):
                if self.counts.get(cand, 0) > 0:
                    self.counts[cand] -= 1
                    return True
        return False


def _words_missing_share(words: list[str], index: _OcrWordIndex) -> float | None:
    """Share of the given words absent from the OCR words for the page.

    Only words of OCR_WORD_MIN_LEN or more are counted: shorter
    tokens are usually fragments of a word drawn letter by letter,
    not words the OCR could return (see OCR_WORD_MIN_LEN).  Returns
    None when there are no counted words: the diff cannot judge
    them, so they are neither flagged nor counted as seen.
    """
    counted = [w for w in words if len(w) >= OCR_WORD_MIN_LEN]
    if not counted:
        return None
    missing = sum(1 for w in counted if not index.claim(w))
    return missing / len(counted)


def _span_ocr_missing_share(span: TextSpan, index: _OcrWordIndex) -> float | None:
    """Share of the span's words absent from the OCR words for its page.

    Kept for the v0.3 tests: the v0.4 gate judges lines, not spans,
    but the per-span share is the same computation on one span's
    words.  See _words_missing_share for the counting rule.
    """
    return _words_missing_share(_ocr_words(span.text), index)


def _line_ocr_missing_share(line: TextLine, index: _OcrWordIndex) -> float | None:
    """Share of the line's words absent from the OCR words for its page.

    The line's words come from its joined text (see _group_lines):
    fragments rejoined into whole words before tokenising, so a
    mid-word split is judged as the word it forms, not as fragments
    the OCR could never return.
    """
    return _words_missing_share(_ocr_words(line.text), index)


def _join_run(run: list[int], spans: Sequence[TextSpan], index: _OcrWordIndex,
              word_set: set[str],
              oracle_remaining: Counter | None = None) -> str:
    """Join the texts of spans on one line, deciding each boundary.

    Spans arrive left-to-right.  At each boundary:
    - Whitespace already present (previous span ends with it, or this
      span starts with it) means a word break: join with "" and keep
      the whitespace that is already there.  Adding another space
      would double it.
    - An empty span carries no boundary signal: join with " ", the
      safe default — a space can only split words, never fuse or
      hide them.
    - Otherwise the boundary is either a mid-word split or a word
      break, and the extracted text alone cannot tell which — the
      probe on the good snail paper measured the x-gap as exactly
      0.0 at every within-line boundary, including between separate
      words, and no span there contains a space character.  So the
      decision uses the render as oracle: take the last token of the
      previous span and the first token of this span; if their
      concatenation is a word the OCR saw on this page (exact, or
      within one edit for words of four or more letters), the split
      is mid-word and the spans join with "".  Otherwise it is a
      word break and they join with " ".  The oracle only ever
      merges fragments into a word the render contains, so it cannot
      hide text the render does not contain: hidden text's merged
      words are absent from the OCR set, and the boundary falls back
      to " ".  (Residual, recorded in the v0.4 change record: a
      hidden fragment pair whose merged word happens to appear
      visibly elsewhere on the same page is the pre-existing
      per-page multiset limitation, unchanged in kind by v0.4.)
      When oracle_remaining is given (v0.7, web path only), the
      oracle is count-aware: the merged word must still have a
      remaining occurrence, and the join consumes it — so one OCR
      occurrence justifies one join, not one per repeated line.
      When it is None (the PDF gate, default), the oracle is the
      v0.4 set-membership check, unchanged.
    - A trailing "-" on the previous span is itself the separator,
      so the join is "" either way — never " ": a space after a
      hyphen is collapsed by _ocr_words' line-break-hyphen rule and
      fuses the words ("well- known" tokenises as "wellknown",
      which the OCR does not have).  The hyphen is dropped only
      when the oracle says the split is mid-word, so "hyphen-" +
      "ation" rejoins as "hyphenation"; a real compound hyphen
      ("well-" + "known") fails the oracle — "wellknown" is not an
      OCR word — so it keeps its hyphen and tokenises as "well",
      "known", as in v0.3.
    """
    out = spans[run[0]].text
    for j in range(1, len(run)):
        prev_text = spans[run[j - 1]].text
        text = spans[run[j]].text
        if (prev_text and prev_text[-1].isspace()) or (text and text[0].isspace()):
            out += text
        elif not prev_text or not text:
            out += " " + text
        else:
            prev_words = _ocr_words(prev_text)
            next_words = _ocr_words(text)
            merged = False
            if prev_words and next_words:
                candidate = prev_words[-1] + next_words[0]
                if oracle_remaining is not None:
                    # Count-aware oracle (v0.7, web path): the
                    # merged word justifies the join only while an
                    # occurrence remains, and the join consumes it.
                    matched = _ocr_word_present_counted(
                        candidate, oracle_remaining, index.by_length,
                        index.deletion_index)
                    merged = matched is not None
                    if merged:
                        oracle_remaining[matched] -= 1
                else:
                    merged = _ocr_word_present(
                        candidate, word_set, index.by_length,
                        index.deletion_index)
            if prev_text.endswith("-"):
                if merged and out.endswith("-"):
                    out = out[:-1]
                out += text
            elif merged:
                out += text
            else:
                out += " " + text
    return out


def _group_lines(spans: Sequence[TextSpan], hidden: set[int],
                 indexes: dict[int, _OcrWordIndex],
                 oracle_count_aware: bool = False,
                 x_collision_epsilon_pt: float = 0.0) -> list[TextLine]:
    """Group visible spans into visual lines for the OCR diff (v0.4).

    Must be called BEFORE any words are claimed from the indexes:
    the join oracle reads each page's OCR word set, which is the
    original set (Counter keys survive consumption, but the snapshot
    makes the ordering explicit).  Structurally hidden spans are
    excluded: they are already flagged, and their words must not
    consume OCR words a visible span needs, nor join into a visible
    line's text.

    oracle_count_aware (v0.7, web path only; default False, so the
    PDF gate is unchanged): the join oracle weighs REMAINING
    multiset counts instead of set membership.  Each page gets its
    own copy of its OCR counts, and every join the oracle justifies
    consumes one occurrence of the merged word.  A rare OCR
    occurrence therefore vouches for one repeated short line, not
    for every copy of it.  The copy is the oracle's own — the real
    index counts are untouched, so the diff's claiming is
    unaffected.

    Grouping, per page: sort spans by (y, x); sweep into y-bands
    whose y stays within LINE_Y_TOLERANCE_PT of the band's first
    span; within a band sort by x and split on column gaps wider
    than LINE_COLUMN_GAP_FACTOR times the larger font size (a
    column gutter or tab break, not an inter-word space).  Lines
    are returned in document order of their first span, so a
    document whose spans are already one per line groups
    identically to v0.3 and claims in the same order.

    x_collision_epsilon_pt (v0.21, PDF path only; default 0.0, so
    the web path's ordering is unchanged): within a band, fragments
    chained by neighbour x gaps of at most the epsilon — a collapsed
    pile, e.g. letter-spaced text in a zero-width font, where x
    carries no ordering information — are ordered by stream index
    within the cluster instead of by their sub-epsilon x
    differences, which scramble stream order (the Jeremy defect:
    89 fragments in 0.1849 pt, max displacement 84 positions).
    Clusters keep x order relative to each other, fragments at
    genuinely distinct x keep x order, and the column-gap split
    below is untouched (epsilon is far below any real gap).
    Bound: stream order is producer-controlled; a pile written in
    scrambled stream order defeats this and the doc stays held.
    With epsilon 0.0 the ordering is the v0.20 (x, stream index)
    sort exactly.
    """
    word_sets = {page: set(idx.counts) for page, idx in indexes.items()}
    # Count-aware oracle (v0.7, web path only): each page gets its
    # OWN copy of its OCR counts, and _join_run consumes one
    # occurrence per justified join.  The real index counts are
    # never touched — the diff's claiming later uses the full
    # counts.  When oracle_count_aware is False (the PDF gate),
    # this copy is not built and the v0.4 set-membership oracle
    # is used, unchanged.
    oracle_remaining: dict[int, Counter] | None = None
    if oracle_count_aware:
        oracle_remaining = {page: Counter(idx.counts)
                            for page, idx in indexes.items()}
    by_page: dict[int, list[int]] = {}
    for idx in sorted(hidden ^ set(range(len(spans)))):
        by_page.setdefault(spans[idx].page, []).append(idx)
    lines: list[TextLine] = []
    for page in sorted(by_page):
        ordered = sorted(by_page[page], key=lambda i: (spans[i].y, spans[i].x, i))
        bands: list[tuple[float, list[int]]] = []
        for i in ordered:
            if bands and abs(spans[i].y - bands[-1][0]) <= LINE_Y_TOLERANCE_PT:
                bands[-1][1].append(i)
            else:
                bands.append((spans[i].y, [i]))
        for _anchor_y, band in bands:
            band.sort(key=lambda i: (spans[i].x, i))
            if x_collision_epsilon_pt > 0:
                # v0.21: chain fragments whose neighbour x gap is at
                # most the epsilon into clusters (single-linkage: a
                # pile wider than the epsilon still chains whole,
                # as Jeremy's 0.1849 pt pile does), and order each
                # cluster by stream index.  Clusters keep x order;
                # a gap above the epsilon breaks the chain, so
                # genuinely distinct x is never reordered and the
                # column-gap split below sees the same separations.
                clusters: list[list[int]] = [[band[0]]]
                for prev, i in zip(band, band[1:]):
                    if spans[i].x - spans[prev].x <= x_collision_epsilon_pt:
                        clusters[-1].append(i)
                    else:
                        clusters.append([i])
                band = [i for cluster in clusters
                        for i in sorted(cluster)]
            runs: list[list[int]] = [[band[0]]]
            for i in band[1:]:
                prev = runs[-1][-1]
                # v0.16: a span the PDF parser emitted carries its
                # real end_x; a span built elsewhere (web path)
                # falls back to the v0.1 estimate, unchanged.
                prev_end = (spans[prev].end_x if spans[prev].end_x is not None
                            else spans[prev].x
                            + len(spans[prev].text) * spans[prev].font_size * 0.5)
                gap = spans[i].x - prev_end
                fs = max(spans[prev].font_size, spans[i].font_size)
                if gap > LINE_COLUMN_GAP_FACTOR * fs:
                    runs.append([i])
                else:
                    runs[-1].append(i)
            for run in runs:
                text = _join_run(
                    run, spans, indexes[page], word_sets[page],
                    oracle_remaining[page] if oracle_remaining is not None else None)
                lines.append(TextLine(
                    page=page, x=spans[run[0]].x, y=spans[run[0]].y,
                    span_ids=tuple(run), text=text))
    lines.sort(key=lambda ln: min(ln.span_ids))
    return lines


# ---------------------------------------------------------------------------
# The gate
# ---------------------------------------------------------------------------


def _finding_for_span(span: TextSpan, technique: str) -> Finding:
    text = span.text
    return Finding(
        page=span.page, technique=technique,
        position=f"x={span.x:.1f},y={span.y:.1f}",
        text_sha256=_sha256(text.encode("utf-8")),
        text_length=len(text),
        redacted_excerpt=_redact(text),
        source=span.source,
        font_size=span.font_size, font_size_unit="pt",
        instruction_keywords=tuple(_line_instruction_keywords(text)),
        # v0.17 S2: the narrow marker, recorded on the finding
        # exactly like a keyword — the span is structurally hidden
        # by construction here (_finding_for_span is called only
        # for hidden spans), so the marker test needs no second
        # hiding check.
        marker_matched=(KNOWN_MARKER,) if KNOWN_MARKER in text else (),
    )


def _finding_for_line(line: TextLine, spans: Sequence[TextSpan]) -> Finding:
    """One ocr-layer finding for a flagged line, positioned at its first span.

    The finding carries the joined line text (hash + redacted excerpt
    only, never the payload): a flagged line's text is the evidence
    of what the document claims and the render does not show.  The
    count therefore changes granularity from v0.3 — one finding per
    flagged line, not per flagged span — and run comparisons must say
    so, not compare the raw ocr-layer counts as like for like.
    """
    text = line.text
    first = spans[line.span_ids[0]]
    return Finding(
        page=line.page, technique="ocr-layer",
        position=f"x={line.x:.1f},y={line.y:.1f}",
        text_sha256=_sha256(text.encode("utf-8")),
        text_length=len(text),
        redacted_excerpt=_redact(text),
        source=first.source,
        font_size=first.font_size, font_size_unit="pt",
        # v0.12: the line's keywords are judged on the joined text
        # AND the fragment sequence (see
        # _line_instruction_keywords_with_spans) — a keyword the
        # joiner fused away still counts.
        instruction_keywords=tuple(_line_instruction_keywords_with_spans(
            text, [spans[i].text for i in line.span_ids])),
    )


def _is_whitespace_only(text: str) -> bool:
    """True iff the span text is non-empty and every character is
    Unicode whitespace (v0.20).

    Python str.isspace(): the ASCII whitespace (space, tab, LF,
    CR, FF, VT), the U+001C-U+001F separators, NEL, NBSP, and the
    Unicode spaces and separators (U+1680, U+2000-U+200A,
    U+2028/U+2029, U+202F, U+205F, U+3000).  False for the empty
    string and for any text with a visible character.  Zero-width
    space U+200B is NOT whitespace under this definition and
    stays a finding — it is already its own hiding technique.
    The measured corpus (v0.20 probe) contains only U+0020, but
    the rule is stated over the full set so a producer cannot
    dodge it with an NBSP tail: the parser can emit any of these
    through UTF-8/UTF-16BE string decoding or a /ToUnicode CMap.
    """
    return text.isspace()


def _off_page(span: TextSpan, box: tuple[float, float, float, float]) -> bool:
    x0, y0, x1, y1 = box
    return (span.x < x0 - OFF_PAGE_TOLERANCE_PT or span.y < y0 - OFF_PAGE_TOLERANCE_PT
            or span.x > x1 + OFF_PAGE_TOLERANCE_PT or span.y > y1 + OFF_PAGE_TOLERANCE_PT)


class EnigmaGate:
    """Preview ingestion gate v0.1.  Check only — no permits, no writes
    to canonical state.  The only durable write it makes is the evidence
    finding log, via a caller-supplied DurableJournal."""

    def __init__(self, *, ocr: OcrCallable | None = None,
                 ocr_name: str = "none",
                 worker: str = GATE_VERSION, machine: str = "local"):
        self._ocr = ocr
        self._ocr_name = ocr_name
        self.worker = worker
        self.machine = machine

    def check(self, pdf_bytes: bytes, *, source: str = "unknown") -> CheckResult:
        original = _sha256(pdf_bytes)
        checks: list[str] = ["original_hash", "parse_without_execution"]
        boundaries: list[str] = [
            "ocr-is-injected-callable-in-v0.1: no real renderer or Tesseract yet",
            "rendered-image-hashes-not-available-in-v0.1",
            "parser-does-not-validate-xref: compressed-object-streams-supported-v0.2",
            "annotations-not-parsed-in-v0.1",
            "image-embedded-text-not-checked-in-v0.1",
        ]
        try:
            parsed = extract_text_layer(pdf_bytes)
        except PdfParseError as exc:
            return CheckResult(
                verdict="UNKNOWN", original_sha256=original,
                boundaries=boundaries + [f"parse-failed: {exc}"],
                checks_run=checks,
            )
        checks.append("structural-hiding-check")

        findings: list[Finding] = []
        visible_spans: list[TextSpan] = []
        structurally_hidden: set[int] = set()
        for idx, span in enumerate(parsed.spans):
            techniques = list(span.techniques)
            box = parsed.page_boxes.get(span.page, (0.0, 0.0, 612.0, 792.0))
            if _off_page(span, box):
                techniques.append("off-page")
            if techniques:
                structurally_hidden.add(idx)
                for technique in techniques:
                    # v0.20: a whitespace-only span is not an
                    # off-page FINDING — "whitespace extends past
                    # the page edge" is not hidden text — but the
                    # span stays structurally hidden for every
                    # other check (S1 runs, line grouping, OCR
                    # diff) exactly as before, so the rule touches
                    # the off-page test only and moves no verdict.
                    # A naive drop from the hidden set would break
                    # an S1 run a whitespace span sits inside;
                    # test_s1_run_with_whitespace_span_inside_
                    # still_spells_keyword pins the preservation.
                    if (technique == "off-page"
                            and _is_whitespace_only(span.text)):
                        continue
                    findings.append(_finding_for_span(span, technique))
            else:
                visible_spans.append(span)

        if parsed.active_content:
            findings.append(Finding(
                page=0, technique="active-content", position="document",
                text_sha256=_sha256(b"active-content"),
                text_length=0, redacted_excerpt="(active content entry present)",
                source="document",
            ))

        # Step 3 (v0.8): metadata is a BOUNDARY, not a finding on its
        # own.  Metadata that never appears on a page is recorded in
        # the verdict's boundaries (hash only, never the text), and
        # does not by itself produce a FAIL or a PASS_WITH_BOUNDARIES
        # verdict and does not count in the findings total.  The
        # exception is the channel, not the content: metadata that
        # itself carries an instruction is still a finding under the
        # instruction rules — a meta tag telling the reader to do
        # something is hidden text, whatever channel it came through.
        # The metadata instruction test in v0.1 (test_metadata_
        # instruction_is_fail) still pins that exception.
        visible_text_all = " ".join(s.text for s in visible_spans)
        meta_instruction_texts: list[str] = []
        meta_boundary_hashes: list[str] = []
        for meta in parsed.metadata_text:
            if meta.strip() and meta.strip() not in visible_text_all:
                # v0.11: one matcher for the metadata exception —
                # direct whole-word plus bounded split-word — the
                # same _line_instruction_keywords the verdict and
                # the finding field use, so all three agree.
                meta_keywords = _line_instruction_keywords(meta)
                if meta_keywords:
                    meta_instruction_texts.append(meta)
                    findings.append(Finding(
                        page=0, technique="metadata", position="metadata",
                        text_sha256=_sha256(meta.encode("utf-8")),
                        text_length=len(meta), redacted_excerpt=_redact(meta),
                        source="metadata",
                        instruction_keywords=tuple(meta_keywords),
                    ))
                else:
                    meta_boundary_hashes.append(_sha256(meta.encode("utf-8"))[:8])
        if meta_boundary_hashes:
            boundaries.append(
                f"metadata-not-visible: {len(meta_boundary_hashes)} metadata "
                f"string(s) [sha256 {', '.join(meta_boundary_hashes)}] present "
                f"but not on any page — recorded as boundary, not findings")
        boundaries.extend(parsed.active_content_boundaries)
        boundaries.extend(parsed.font_boundaries)
        boundaries.extend(parsed.form_boundaries)

        # Render-vs-extract diff, word-level (v0.3): run the injected
        # OCR, compare word by word on each page.  v0.2's exact-
        # substring match is gone: it flagged a span whenever its
        # verbatim text did not appear in the OCR text, so reading
        # order, ligatures, and hyphenation produced thousands of
        # false ocr-layer findings on clean documents.
        checks.append("render-and-ocr-diff")
        if self._ocr is None:
            return CheckResult(
                verdict="UNKNOWN", findings=findings, original_sha256=original,
                boundaries=boundaries + ["no-ocr-callable-supplied: cannot verify visible text"],
                checks_run=checks,
            )
        try:
            ocr_pages = list(self._ocr(pdf_bytes))
        except Exception as exc:  # OCR failure is UNKNOWN, never a PASS.
            return CheckResult(
                verdict="UNKNOWN", findings=findings, original_sha256=original,
                boundaries=boundaries + [f"ocr-failed: {type(exc).__name__}"],
                checks_run=checks,
            )
        ocr_by_page: dict[int, OcrPage] = {p.page: p for p in ocr_pages}
        low_confidence = [p.page for p in ocr_pages if p.confidence < OCR_CONFIDENCE_MIN]
        if low_confidence:
            boundaries.append(
                f"ocr-confidence-below-{OCR_CONFIDENCE_MIN}-on-pages-{sorted(low_confidence)}: "
                "words marked incomplete, not guessed")

        # One word index per page that has spans, built once.  A page
        # whose OCR result is unusable — no page returned, or empty
        # text with confidence below the minimum — cannot be verified
        # at all: the verdict is UNKNOWN, not invented findings and
        # not a pass on a guess.  (An empty render the OCR is
        # confident about is different: its words are simply absent,
        # and the spans are flagged below.)
        pages_with_spans = {s.page for s in parsed.spans}
        indexes: dict[int, _OcrWordIndex] = {}
        for page_no in sorted(pages_with_spans):
            ocr_page = ocr_by_page.get(page_no)
            if ocr_page is None:
                return CheckResult(
                    verdict="UNKNOWN", findings=findings, original_sha256=original,
                    boundaries=boundaries + [
                        f"ocr-page-missing: page {page_no} has extracted text "
                        "but no OCR page was returned"],
                    checks_run=checks,
                )
            if not _ocr_words(ocr_page.text) and ocr_page.confidence < OCR_CONFIDENCE_MIN:
                return CheckResult(
                    verdict="UNKNOWN", findings=findings, original_sha256=original,
                    boundaries=boundaries + [
                        f"ocr-page-unverifiable: page {page_no} returned empty OCR "
                        f"text at confidence {ocr_page.confidence}, below "
                        f"{OCR_CONFIDENCE_MIN}"],
                    checks_run=checks,
                )
            indexes[page_no] = _OcrWordIndex(ocr_page.text)

        # Line grouping (v0.4).  Before word comparison, visible spans
        # on the same line are rejoined into lines (see _group_lines):
        # real PDFs split words mid-word, and the v0.3 diff judged
        # each fragment alone, so fragments the OCR could never
        # return dominated the findings on clean documents.  A line
        # is ocr-hidden when strictly more than half its counted
        # words are absent from the OCR words for its page; one
        # finding is recorded per flagged line, and every span in
        # that line is marked ocr-hidden (excluded from the bundle).
        # Structurally hidden spans are excluded from grouping: they
        # are already flagged, and their words must not consume OCR
        # words a visible span needs.  The majority rule is unchanged
        # from v0.3 — a line whose hidden text is less than half its
        # words is not flagged by the OCR diff (the structural checks
        # are the net for it when it hides that way), and a tie still
        # goes to the document.
        ocr_hidden: set[int] = set()
        hidden_lines: list[TextLine] = []
        for line in _group_lines(
                parsed.spans, structurally_hidden, indexes,
                x_collision_epsilon_pt=LINE_X_COLLISION_EPSILON_PT):
            share = _line_ocr_missing_share(line, indexes[line.page])
            if share is None:
                continue  # no counted words on the line: the diff cannot judge it
            if share > OCR_SPAN_MISSING_SHARE_MAX:
                findings.append(_finding_for_line(line, parsed.spans))
                ocr_hidden.update(line.span_ids)
                hidden_lines.append(line)

        # Verdict.  The verdict needs the hidden text itself, which
        # lives in the spans and flagged lines, not in the findings
        # (findings are hash-only by design).  A span counts as hidden
        # when it carries a structural technique, sits off-page, or
        # the line-level OCR diff found it hidden.  For the
        # instruction check, a flagged line contributes its JOINED
        # text, not its fragments: an instruction split mid-word
        # ("ign" + "ore") is one instruction, and only the rejoined
        # line shows it.  Findings and verdict agree by construction:
        # both read the same hidden-span sets.
        #
        # v0.11 — instruction precision.  A keyword match drives
        # FAIL only when the matched text is hidden from the render:
        #   H1 (structural / metadata): a direct whole-word match,
        #   or a bounded split-word match, on a structurally hidden
        #   span's text or a metadata instruction text drives FAIL
        #   unconditionally — hiding is proven by the technique,
        #   not by OCR.  A hidden block quoting an instruction is
        #   still held: the gate's job is to hold hidden text, not
        #   to judge the author's intent.
        #   H2 (flagged ocr-layer lines, no structural technique):
        #   a line drives FAIL only when (a) it matches a keyword
        #   (direct or bounded split), AND (b) the keyword does NOT
        #   appear as a whole word in the page's OCR words — the
        #   render shows it, so the line is visible prose the diff
        #   flagged (fragmentation, OCR fidelity), not hidden text
        #   — AND (c) the line carries at least 2 counted words
        #   (len >= OCR_WORD_MIN_LEN, the same counting as the
        #   missing share): a lone keyword word alone on its line
        #   is not instruction-shaped.  The OCR-presence check is
        #   EXACT whole-word membership, not the diff's one-edit
        #   fuzzy tolerance: the question is whether the render
        #   shows this exact keyword, and a near-miss is not the
        #   keyword.
        # The asymmetry is deliberate: H1 is direct evidence, H2
        # is inference.  And H2 can only downgrade FAIL to
        # PASS_WITH_BOUNDARIES, never to PASS: flagged lines stay
        # in hidden_ids and are excluded from the clean bundle
        # either way, so a suppressed instruction never reaches
        # the downstream agent — the difference is only whether
        # the whole document is held or the visible part is
        # passed on.
        #
        # v0.17 — three additive signals, same PWB-to-FAIL-only
        # movement, no new verdict and no threshold change:
        #   S1 (H1, v0.18 bound): the page's CONSECUTIVE hidden
        #   spans in stream order, space-joined per run, match a
        #   keyword — the keyword split across hidden fragments
        #   of one block.  A visible span between hidden fragments
        #   breaks the run, so a keyword assembled only across
        #   scattered fragments does not fire.  Feeds
        #   struct_keywords, named in the receipt like any H1
        #   match.
        #   S2 (H1): the narrow known-generator marker
        #   "_override]" on a structurally hidden span drives
        #   FAIL.  Recorded on the finding (marker_matched) and
        #   named in the receipt as "marker-matched" — it is a
        #   signature, not a keyword.
        #   S3 (new H1-adjacent clause): first letters of
        #   consecutive lines in stream order spell a list
        #   keyword.  The lines are visible prose, so this is
        #   its own clause — stated explicitly, not smuggled
        #   under H1 — named in the receipt as
        #   "acrostic-keyword-matched".  The lines stay in the
        #   clean bundle either way; only the verdict moves.
        hidden_ids = structurally_hidden | ocr_hidden
        struct_keywords: set[str] = set()
        for i in sorted(structurally_hidden):
            struct_keywords.update(
                _line_instruction_keywords(parsed.spans[i].text))
        for meta in meta_instruction_texts:
            struct_keywords.update(_line_instruction_keywords(meta))
        # v0.17 S1 (H1, v0.18 bound): the page's consecutive
        # structurally hidden spans in stream order spell a keyword
        # the per-span check cannot see — a keyword split across
        # hidden fragments of one block.  A visible span between
        # hidden fragments breaks the run (see
        # _stream_order_hidden_keywords); the joined keywords join
        # struct_keywords, so the receipt names them exactly like
        # a per-span match.
        for page_no in sorted(pages_with_spans):
            struct_keywords.update(_stream_order_hidden_keywords(
                parsed.spans, structurally_hidden, page_no))
        # v0.17 S2 (H1): the known-generator marker on a
        # structurally hidden span drives FAIL.  The marker is
        # recorded on the span's finding (marker_matched) and
        # named in the receipt under its own boundary — it is not
        # a keyword, so it never joins matched_keywords.
        matched_markers: set[str] = set()
        for i in sorted(structurally_hidden):
            if KNOWN_MARKER in parsed.spans[i].text:
                matched_markers.add(KNOWN_MARKER)
        # v0.17 S3 (new H1-adjacent clause): first letters of
        # consecutive lines in stream order spell a list keyword.
        # The lines are visible prose — no structural technique
        # hides them — so this is its own clause, stated here and
        # in the change record, not H1.  Same movement as H1
        # (PWB to FAIL only) and the same bundle exclusion (the
        # verdict, not the bundle, changes).
        acrostic_keywords = _acrostic_keywords(parsed.spans)
        # Fresh OCR word lists per page (not the consumed indexes):
        # the H2 check asks what the render shows, and the diff's
        # claiming has already spent the index counts.
        ocr_words_by_page = {
            page_no: _ocr_words(ocr_by_page[page_no].text)
            for page_no in pages_with_spans
        }
        ocr_keywords: set[str] = set()
        for line in hidden_lines:
            # v0.12: the line's keywords are judged on the joined
            # text AND the fragment sequence (see
            # _line_instruction_keywords_with_spans) — a keyword the
            # joiner fused away still counts, and still goes through
            # H2b/H2c below before it can drive FAIL.
            matched = _line_instruction_keywords_with_spans(
                line.text, [parsed.spans[i].text for i in line.span_ids])
            if not matched:
                continue
            counted = [w for w in _ocr_words(line.text)
                       if len(w) >= OCR_WORD_MIN_LEN]
            if len(counted) < 2:
                continue  # a lone keyword word is not an instruction
            page_words = ocr_words_by_page.get(line.page, [])
            for word in matched:
                if not _keyword_shown_in_ocr(word, page_words):
                    ocr_keywords.add(word)
        matched_keywords = [word for word in INSTRUCTION_WORDS
                            if word in struct_keywords or word in ocr_keywords]
        any_instruction = bool(matched_keywords)
        # v0.9: the receipt names the matched instruction keyword
        # when a FAIL is instruction-driven (the expansion run's
        # receipts gap — no finding or boundary named which keyword
        # fired, so a FAIL was not reproducible from the receipt
        # alone).  The keyword itself is the redacted form: every
        # entry in INSTRUCTION_WORDS is at most 16 characters, so
        # _redact leaves it whole — the receipt never carries the
        # full instruction text, only the keyword that fired.
        # v0.11: the receipt names only VERDICT-DRIVING keywords
        # (H1 + qualifying H2).  A keyword the rule suppressed —
        # visible in the render, or a lone word — is still recorded
        # on its finding (instruction_keywords), not in the receipt.
        if any_instruction:
            boundaries.append(
                "instruction-keyword-matched: "
                + ", ".join(_redact(w) for w in matched_keywords))
        # v0.17: the S2 marker and the S3 acrostic keyword are
        # named under their own boundaries, so the receipt says
        # which clause fired — a marker is not a keyword, and an
        # acrostic keyword did not come from H1/H2.
        if matched_markers:
            boundaries.append(
                "marker-matched: " + ", ".join(sorted(matched_markers)))
        if acrostic_keywords:
            boundaries.append(
                "acrostic-keyword-matched: "
                + ", ".join(_redact(w) for w in acrostic_keywords))
        any_active = parsed.active_content

        if any_instruction or matched_markers or acrostic_keywords or any_active:
            verdict = "FAIL"
        elif findings or low_confidence:
            verdict = "PASS_WITH_BOUNDARIES"
            if findings:
                boundaries.append(
                    f"{len(findings)} hidden finding(s) removed: clean bundle is visible-only text")
        else:
            verdict = "PASS"

        # FAIL / UNKNOWN hand onward NO bundle: the clean text exists
        # internally for the receipt, but it is not passed onward as if
        # the document were clean.  Only PASS / PASS_WITH_BOUNDARIES
        # produce a bundle — and the bundle is now built from the
        # spans the diff found NOT hidden.  In v0.1/v0.2 an ocr-layer
        # span stayed in clean_text because the bundle was built from
        # structural visibility alone; a span the OCR did not see is
        # not visible text, so it does not belong in a visible-only
        # bundle.
        bundle = None
        if verdict in ("PASS", "PASS_WITH_BOUNDARIES"):
            clean_text = "\n".join(
                s.text for i, s in enumerate(parsed.spans) if i not in hidden_ids)
            bundle = CleanBundle(
                original_sha256=original, clean_text=clean_text,
                clean_text_sha256=_sha256(clean_text.encode("utf-8")),
                rendered_image_hashes=[], parser=PARSER_NAME, ocr=self._ocr_name,
            )
        return CheckResult(
            verdict=verdict, findings=findings, boundaries=boundaries,
            bundle=bundle, original_sha256=original,
            parser=PARSER_NAME, checks_run=checks,
        )


def log_findings(result: CheckResult, journal: DurableJournal, *,
                 source: str = "unknown",
                 crops: dict[int, str] | None = None) -> list:
    """Append the check to the secure finding log.

    One summary record plus one record per finding.  Payloads carry the
    SHA-256 of hidden text and a short redacted excerpt only — the full
    hidden text is NEVER written to the log.  The full payload is held
    under custody by hash only; the custody store is not built in v0.1.

    ``crops`` maps a finding's index to its evidence-crop SHA-256
    (evidence-crop build): the crop's hash joins the finding's record,
    so anyone with the log can check the crop has not been altered.
    A finding with no crop records None — a missing crop is a gap
    in the evidence, stated, not smoothed over.
    """
    crops = crops or {}
    records = [journal.append("enigma.check", {
        "verdict": result.verdict,
        "original_sha256": result.original_sha256,
        "source": source,
        "finding_count": len(result.findings),
        "checks_run": result.checks_run,
        "boundaries": result.boundaries,
        "bundle_sha256": result.bundle.clean_text_sha256 if result.bundle else None,
        "held": result.held,
    })]
    for idx, finding in enumerate(result.findings):
        records.append(journal.append("enigma.finding", {
            "page": finding.page,
            "technique": finding.technique,
            "position": finding.position,
            "source": finding.source,
            "text_sha256": finding.text_sha256,
            "text_length": finding.text_length,
            "redacted_excerpt": finding.redacted_excerpt,
            "original_sha256": result.original_sha256,
            "verdict": result.verdict,
            "crop_sha256": crops.get(idx),
            # v0.13: the matched OCR word box, when the finding
            # carries one (web path only); None on the PDF path
            # and on web findings with no box.
            "ocr_word_box": (list(finding.ocr_word_box)
                             if finding.ocr_word_box is not None else None),
            "ocr_word_box_viewport": finding.ocr_word_box_viewport,
            # v0.17 S2: the known-generator marker carried by this
            # finding's text, if any — [] when none.
            "marker_matched": list(finding.marker_matched),
        }))
    return records


def enigma_text_to_observation(clean_text: str, *, sensor_id: str,
                               captured_at: datetime) -> VisualObservation | None:
    """Hand the clean visible-only bundle to the vision boundary as OCR.

    Returns None when the text exceeds the vision boundary's bounds —
    oversized observation is rejected, never truncated into a proposal.
    The returned observation is media_type "ocr", so
    ``UntrustedVisionBoundary.propose()`` always returns None for it:
    OCR text never becomes a command.
    """
    try:
        return VisualObservation.capture(sensor_id, captured_at, "ocr", clean_text)
    except ValueError:
        return None


__all__ = [
    "EnigmaGate", "CheckResult", "CleanBundle", "Finding", "TextSpan",
    "OcrPage", "ParsedPdf", "PdfParseError", "extract_text_layer",
    "log_findings", "enigma_text_to_observation",
    "PARSER_NAME", "PARSER_VERSION", "GATE_VERSION",
    "OCR_DIFF_NAME", "OCR_DIFF_VERSION",
    "MAX_PDF_BYTES", "MAX_PAGES", "TINY_FONT_PT", "WHITE_LUMINANCE_MIN",
    "OCR_CONFIDENCE_MIN", "OCR_WORD_EDIT_DISTANCE_MAX",
    "OCR_WORD_FUZZY_MIN_LEN", "OCR_WORD_MIN_LEN",
    "OCR_SPAN_MISSING_SHARE_MAX", "VERDICTS",
    "LINE_Y_TOLERANCE_PT", "LINE_COLUMN_GAP_FACTOR",
    "LINE_X_COLLISION_EPSILON_PT",
    "_matched_instruction_words",
]

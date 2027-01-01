# Enigma Preview gate v0.9 — parser fix: filter chains, /ToUnicode CMaps, \r splitter, receipt keyword

Change record per `AGENTS.md` (required change record). Approved by Mike
2026-12-06 18:48 MST ("Yes, build v0.9 parser fix"). Scope is parser-only,
in the order below, then re-run BOTH corpora (CrackedPDFs test split
2,919 docs AND PhantomLint 112 PDF run) on the Dev VM. OCR diff,
line-grouping, measured geometry, var() resolution, thresholds
(10 MiB / 50 pages), verdict rules, and the web path's checks are
UNCHANGED in this build, except the receipt keyword, which is added
on both paths where the instruction check runs.

## 1. Invariant / failure addressed

Three parser failures from the subset-expansion run
(`enigma-phantomlint-expansion-2026-12-06.md`), all Verified with
evidence on the Dev VM:

(a) Filter-chain decoding. ReportLab writes font-program and content
streams as `[/ASCII85Decode /FlateDecode]`; the gate tried raw zlib
on the ASCII85 text and failed with "incorrect header check". All
973 CrackedPDFs originals contain ASCII85Decode; 0/973 injected do
(the rewrite strips it). Same signature on the PhantomLint
malicious-font fixture (`fake_hello_world-malicious_font.pdf`,
UNKNOWN since v0.1) — one cause, 974 docs.

(b) Undecodable span text. The 2 bad PASS misses on the PhantomLint
112 run (Cover-letter, oskar) are spans whose glyph codes the gate
never decoded: UTF-16BE NULs, and a single-byte custom font with an
unread `/ToUnicode` CMap. The parser read 16-bit strings as single
bytes (latin-1) and never read CMaps, so `_ocr_words` found ~no
words and every grouped line was unjudgeable — not flagged, not
UNKNOWN, silently passed.

(c) `\r`-separated files. 7 docs on the PhantomLint 112 run came back
`no_pages_found`. Mechanism Verified: `_split_objects` used the
regex `(?m)^(\d+)\s+\d+\s+obj\b` — the `^` anchor requires the
header to start after a `\n`. In the 7 failing docs most `N 0 obj`
headers follow a `\r` (FULLTEXT01: 3 anchored vs 667 unanchored;
Jeremy_R_Bird: 1 vs 1,540), so the object table was nearly empty.

(d) Receipt gap. No finding/boundary anywhere named the matched
instruction keyword — a FAIL was not fully reproducible from the
receipt alone.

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

### 4a. Filter-chain decoding (`adapters/enigma.py`)

`_parse_stream_filters(header)` parses `/Filter` (or abbreviated
`/F`) as a single name or an array of names, in order; no entry
means `[]`; an entry that is neither a name nor an array (e.g. an
indirect reference) fails closed as `unparseable_stream_filter`.
`_apply_stream_filters(raw, filters)` applies the chain in declared
order: FlateDecode/Fl via zlib (failure → `bad_flate_stream`,
unchanged reason), ASCII85Decode/A85 via `_ascii85_decode` (failure
→ `bad_ascii85_stream`), any other filter (LZWDecode, DCTDecode,
RunLengthDecode, CCITTFaxDecode, JPXDecode, JBIG2Decode) →
`unsupported_stream_filter` — fail closed, never pass encoded bytes
on as content. `/DecodeParms` /Predictor is NOT applied: FlateDecode
succeeds on predictor-encoded data but the bytes stay
predictor-encoded, so the content parser sees no spans from that
stream (recorded limitation, §6). `_stream_bytes` applies the
filters after the unchanged /Length-first slicing and rfind
fallback; a stream with no /Filter is returned raw, as before.

CORRECTION to the expansion report, verified by probes on the Dev VM
before implementing (`probe_v09a.py`–`probe_v09d.py`): the failing
stream is the page CONTENT stream, not a font file. In
`sample_0032.benign.pdf` the page dict says `/Contents 15 0 R` and
obj 15 is a stream with `/Filter [ /ASCII85Decode /FlateDecode ]
/Length 1232`; ASCII85→Flate decoding yields 4,150 bytes of real
content operators. The same shape in
`fake_hello_world-malicious_font.pdf`: page obj 4 `/Contents 12 0 R`,
obj 12 is the content stream with `[/ASCII85Decode /FlateDecode]`.
The gate never decodes font streams — it only ever calls
`_stream_bytes` on content streams and ObjStm streams — so "skip
decoding non-content streams" is already the gate's behaviour,
pinned by a test in this build
(`test_font_file_stream_is_never_decoded`: a font-program stream of
undecodable garbage does not block the document's check). The fix
is purely filter-chain decoding. The expansion report's
characterisation is corrected here, not deleted there; the
underlying fact (973 originals UNKNOWN) stands.

Python note, verified on this host 2026-12-06:
`base64.a85decode(data, adobe=False)` handles the `z` shorthand and
ignores whitespace, but raises ValueError on the `~>` end marker —
`_ascii85_decode` strips leading `<~` and trailing `~>` first
(round-trip verified).

### 4b. UTF-16BE + /ToUnicode CMap (`adapters/enigma.py`)

`_decode_string_bytes(raw)`: BOM FE FF → UTF-16BE decode (odd
length → `PdfParseError("bad_utf16_string")`); else UTF-8 when
valid, else latin-1 (preserves every byte value as a code point,
which the CMap path relies on). UTF-16LE BOM (FF FE) is NOT decoded
as UTF-16 (not in the spec) — it falls through to latin-1 (recorded
limitation, §6). `_pdf_string` / `_pdf_hex_string` now return
`(text, next_offset, raw_bytes)` where raw bytes are the
escape-processed string content — the glyph codes for a
custom-encoded font. All callers updated (content parser,
metadata extraction).

CORRECTION to the expansion report, verified by probes on the Dev VM
before implementing (`probe_v09e.py`–`probe_v09g.py`): Cover-letter's
2-byte codes are glyph IDs mapped through the CMap, NOT UTF-16BE
text — naive UTF-16BE decoding would give wrong text (0x0014 as a
control character, not 'S'). Coverage probe (union of all CMaps in
each file): oskar — 73 distinct 1-byte codes in spans, 0 unmapped,
codespace byte-lengths {(1,1)}; Cover-letter — 61 distinct 2-byte
codes, 0 unmapped, codespace {(2,2)}; sample 2-byte mappings:
0x0003 → space, 0x000E → '+', 0x0014 → 'S', 0x0016 → '3'. So the
CMap path is the correct fix for Cover-letter; BOM-marked UTF-16BE
decoding is the spec-correct fix for BOM strings only.

CMap machinery, new, before `_ContentParser`:

- `_FontInfo` frozen dataclass (kind "standard" | "cmap" |
  "undecodable"; mapping dict; code_lengths frozenset default {1};
  reason str).
- `_parse_tounicode_cmap(decoded)` → `(mapping, code_lengths)` or
  None when no usable mappings: parses begincodespacerange (code
  lengths), beginbfchar (`<code> <char>`), beginbfrange in both
  forms (`<lo> <hi> <first>` with single-char dst advancing by
  code, multi-char dst maps only lo; `<lo> <hi> [<c1> <c2>...]`
  array form); destinations decoded as UTF-16BE hex; a range wider
  than 10,000 codes is skipped (DoS guard); an entry whose
  destination can't decode as UTF-16BE is skipped (code stays
  unmapped, fails closed at use); no codespace section → lengths
  default {1}.
- `_map_codes_via_cmap(raw, info)`: consumes codes longest-first
  per the CMap's codespace lengths; a code the CMap does not map →
  `PdfParseError("tounicode-code-unmapped")`.
- `_balanced_dict(data)`: balanced `<<... >>` scan handling nested
  dicts and literal/hex strings (uses `_pdf_string` /
  `_pdf_hex_string` to skip strings).
- `_resolve_dict(body, key, objects)`: resolves /key to target dict
  bytes (inline or indirect ref); any other form → None.
- `_font_infos_for_page(page_body, objects)` → `dict[str,
  _FontInfo]`: /Resources inline, indirect, or inherited from
  /Parent chain (up to 5 levels); /Font dict parsed for `/Name N 0
  R` pairs; per font: /ToUnicode ref present → resolve target
  (missing → undecodable "tounicode-target-missing"; `_stream_bytes`
  failure → "tounicode-unreadable"; None → "tounicode-unreadable";
  CMap parses to nothing → "tounicode-empty"; else kind "cmap");
  /ToUnicode present but not a ref → "tounicode-unparseable"; no
  /ToUnicode → custom encoding signal (`/Differences` or
  `/Identity-H` or `/Identity-V` in the font body, or `/Subtype
  /Type0`) → undecodable "font-encoding-undecodable"; else
  "standard". Missing font object → undecodable
  "font-object-missing".

`_ContentParser` changes: `__init__` gains `font_infos` param
(default {}); tracks `self._font_name` (set in the `Tf` handler
from the name operand) and `self.unknown_fonts: set[str]`.
Operands for strings are now `("str", text, raw)`; `_strings()`
returns `list[tuple[str, bytes]]`. `Tj`/`TJ`/`'`/`"` handlers pass
`(text, raw)` to `_emit(text, raw=None)`. `_emit` decision: if a
font is set — info missing from font_infos → record in
`unknown_fonts` (falls back to v0.1–v0.8 reading); kind
"undecodable" → raise `PdfParseError(info.reason)`; kind "cmap"
and raw present and raw does NOT start with a UTF-16 BOM (FE FF or
FF FE) → `text = _map_codes_via_cmap(raw, info)`; then `if not
text: return` as before, then the unchanged span emission.

A v0.9 regression caught by the new tests before any run: string
operands are 3-tuples now, and `_numbers` / the `Tf` and `BDC`
name reads unpacked operands into two names (`for kind, v in
operands`) — on mixed operands (e.g. `(hello) 10 Td`) that raised
ValueError, which `check()` does not catch. All three sites are now
index-based (`v[1] for v in operands if v[0] == ...`), pinned by
`test_mixed_operands_do_not_crash_numbers`.

`extract_text_layer`: per page, `font_infos =
_font_infos_for_page(obj, objects)` before the content loop;
`_ContentParser(index, boxes[index], ocg_off, font_infos)`; after
each content stream, `parser.unknown_fonts` collected into
`font_boundaries` as `font-not-in-resources: {name} — spans drawn
with it were judged on the latin-1 fallback, no CMap applied`.
`ParsedPdf` gains `font_boundaries: list[str]`. `EnigmaGate.check()`
extends `boundaries` with `parsed.font_boundaries` after the
active-content boundaries.

### 4c. `_split_objects` `^`-anchor for `\r` files (`adapters/enigma.py`)

`_OBJ_HEADER_RE` (new shared constant):
`(?:\A|(?<=[\r\n]))(\d+)\s+\d+\s+obj\b` — a header must follow
start-of-data, `\n`, or `\r`; group 1 stays the object number.
Used in `_split_objects` and in `_expand_object_streams` for
`direct_offsets`. The header must still start a line: the pattern
is NOT unanchored, so the over-match risk inside streams is
unchanged in kind from the `\n`-only pattern.

`_STREAM_MARKER_RE` (new shared constant): `stream(\r\n|\n|\r)`.
Used in `_stream_bytes` and `_expand_object_streams` (replacing
`stream\r?\n`). The `\r` fix had to cover the stream marker too:
FULLTEXT01 has 555 "stream" keywords followed by CR-only and 555
followed by CRLF (1,110 total occurrences of the word "stream" —
the CRLF ones are inside stream data/text, the CR-only ones are the
real keywords); ShojiU 45 CR-only stream keywords. `_dict_portion`
already used the three-form pattern `stream(\r\n|\n|\r)`.

### 4d. Receipt names the matched keyword (BOTH paths)

`_matched_instruction_words(text)` (new, after
`_is_instruction_like`): returns INSTRUCTION_WORDS matched in the
text, in list order, deduped, using the same padded-lowercased
matching as `_is_instruction_like`, so the receipt names exactly
the words the verdict rested on. Every INSTRUCTION_WORDS entry is
≤16 chars, so `_redact` leaves them whole. Exported in `__all__`.

PDF (`adapters/enigma.py`, `check()`): after `any_instruction` is
computed (both the plain and whitespace-stripped checks), if
`any_instruction` is True, collect matched keywords from
`hidden_texts` + whitespace-stripped `hidden_line_texts`, in
INSTRUCTION_WORDS order, deduped; if any, append boundary
`instruction-keyword-matched: <comma-separated _redact(word)>`.
Collected from exactly the texts the verdict rested on (hidden
spans, flagged lines in both forms, metadata instructions).

Web (`adapters/enigma_web.py`, `check()`): after `any_instruction`
is computed (plain, stripped-line, and rejoined-hidden checks), if
True, collect matched keywords from `hidden_texts +
hidden_joined_texts` + whitespace-stripped `hidden_line_texts +
hidden_joined_texts`, deduped, in list order; if any, append the
same `instruction-keyword-matched:...` boundary to `boundaries`
before `overall = self._overall_verdict(...)`. The boundary flows
into each viewport's CheckResult via the existing
`boundaries=list(boundaries)` snapshot. No per-viewport keyword
boundaries — the overall receipt is the receipt. Web parser and
checks otherwise unchanged.

### 4e. v0.9 repair after the first re-run (folded into v0.9, same version)

The first v0.9 re-run (Dev VM, 2026-12-06) exposed a real regression
the synthetic tests did not: 39 PhantomLint docs went UNKNOWN on
`tounicode-code-unmapped` (v0.8: 15 UNKNOWNs total; v0.9 run 1: 49).
The strict per-code fail-closed rule was the wrong granularity.
Probes on the VM (`probe_v09h.py`–`probe_v09m.py`) found the exact
mechanisms, and three repairs were folded into v0.9 before the
second re-run — no version bump, because v0.9 had not been reported
yet; the first run's numbers are kept below as superseded evidence,
not deleted.

(a) Unmapped code → latin-1 fallback, not whole-doc UNKNOWN.
`_map_codes_via_cmap` now returns `(text, fallback_count)`: a code
the CMap does not map falls back to the latin-1 reading of its
bytes (the v0.1–v0.8 reading) and counts once. The probe that
decided it: `fake_snail_paper_two_column-white_text.pdf`, page 78,
contents 79 — exactly ONE span failed, font F73 (CMap: 33
mappings), raw code `5a` ('Z'). A subset font's CMap maps only its
non-ASCII glyphs; ASCII codes like 0x5A are not in it because the
font renders them as 'Z' anyway. A partial CMap is normal in real
PDFs. The fallback count is threaded through `_ContentParser`
(`cmap_fallback_codes`) and `ParsedPdf` and surfaced as one
boundary: `tounicode-partial-cmap: {n} code(s) not in /ToUnicode,
read as latin-1`. The CMap still correctly maps every code it DOES
cover — oskar and Cover-letter still decode fully — so the v0.9
gains stand; only unmapped codes degrade, to v0.8 behaviour, and
the degradation is recorded, not silent.

(b) Surrogate-pair destinations + repeated sections.
`_parse_tounicode_cmap` now reads destinations with internal
spaces (`<dbc1 dce3>` — a UTF-16 surrogate pair split across two
hex groups) and reads every beginbfchar / beginbfrange section
(the code already used findall for sections; the gap was only the
destination pattern). The probe that decided it: `CV_en_.pdf`,
font obj 9 — every destination is a spaced surrogate pair, so the
first parser read zero mappings and the font went
`tounicode-empty`. Destination groups allow hex + spaces but not
newlines, so the pattern cannot pair a code with the next entry's
code. `bytes.fromhex` already ignores spaces; UTF-16BE decoding
handles the pair (DB C1 DC E3 → U+1004E3, verified on this host).

(c) Empty CMap → standard font + boundary, not UNKNOWN. In
`_font_infos_for_page`, a CMap that parses to no usable mappings
now yields kind "standard" with reason "tounicode-empty", and
`extract_text_layer` records `tounicode-empty: {font} — /ToUnicode
CMap has no usable mappings, spans drawn with it were judged on
the latin-1 fallback, no CMap applied` (deduped per font). A
missing CMap target or an undecodable CMap stream is still
UNKNOWN — those are malformed files, not empty CMaps. Rationale:
an empty CMap is evidence the font's glyphs are not CMap-
dependent (a stub, or a form this parser cannot read yet), while
the font's own /Encoding still governs; failing a whole document
on it is the same over-strictness as (a).

Also probed, NOT changed: Gergana's `bad_flate_stream` is a
genuinely undecodable content stream, not a v0.9 regression — the
file is `\r`-separated (65 real headers found only with the `\r`
anchor), no header match falls inside obj 11's stream range (the
`\r` regex does not falsely split there), no `/Encrypt`, raw
deflate fails too, and both the /Length slice (869 bytes) and the
full slice (871 bytes) fail zlib with "incomplete or truncated
stream". The gate fails closed as UNKNOWN with the reason named,
which is correct for a corrupt stream; the doc was UNKNOWN at
v0.8 too (then `no_pages_found`, now the precise reason).

### 4f. Versions

`GATE_VERSION` enigma-preview-gate-v0.8 → v0.9;
`PARSER_NAME` enigma-minimal-pdf-v0.2 → v0.3;
`PARSER_VERSION` 0.2.0 → 0.3.0;
`WEB_GATE_VERSION` enigma-web-gate-v0.8 → v0.9;
`WEB_PARSER_VERSION` stays 0.8.0 (web parser unchanged).
`OCR_DIFF_VERSION` stays 0.4.0, thresholds unchanged (tiny ≤1.0 pt,
white ≥0.95, OCR conf ≥0.80, 10 MiB / 50 pages, MAX_VIEWPORTS=70).

## 5. Evidence

- Full suite on this host: 1,144 tests OK (skipped=15)
  (23 v0.1 + 23 v0.2 + 23 v0.3 + 17 v0.4 + 32 v0.5 + 13 v0.6 + 7 v0.7
  + 32 v0.8 + 31 new v0.9 + 8 vision/audio), no regression. All 175
  v0.8 tests pass unmodified except version pins (see below).
  Enigma-scoped suite: 206 tests OK (was 204 before the §4e repair;
  the repair added 2 tests and rewrote 2).
- New `tests/test_enigma_parser_v09.py` (31 tests), synthetic PDFs/
  HTML only, fake OCR:
  - Filter chain: `[/ASCII85Decode /FlateDecode]` content stream
    decodes to the right spans and PASSes; same chain on an ObjStm
    decodes; Flate-only and plain streams still PASS; bad ASCII85
    → `bad_ascii85_stream` UNKNOWN (unit + verdict); Flate bytes
    that are not zlib → `bad_flate_stream` UNKNOWN; `/LZWDecode`
    → `unsupported_stream_filter` UNKNOWN; a font-file stream of
    undecodable garbage does not block the check (PASS); `/F /Fl`
    abbreviation decodes.
  - UTF-16BE / CMap: BOM-marked UTF-16BE literal string → "Hi";
    UTF-16BE hex string → "Hi"; 1-byte custom codes through a
    `/ToUnicode` CMap → "ab"; 2-byte codes through a CMap → "S$";
    bfrange maps a range; missing /ToUnicode target →
    `tounicode-target-missing` UNKNOWN; CMap stream with no
    mappings → latin-1 fallback + `tounicode-empty` boundary
    (v0.9 repair — was UNKNOWN in the first build); custom
    encoding with no CMap → `font-encoding-undecodable` UNKNOWN;
    unmapped code → latin-1 fallback for that code, counted,
    `tounicode-partial-cmap` boundary (v0.9 repair — was UNKNOWN
    in the first build); partial CMap with an ASCII code outside
    it → mapped codes decode, unmapped code falls back, document
    PASSes (the snail-fixture shape); surrogate-pair destination
    `<dbc1 dce3>` → U+1004E3, repeated beginbfchar sections all
    read (v0.9 repair — the CV_en_ shape); standard font (WinAnsi,
    no CMap) still PASSes; metadata UTF-16BE title decodes;
    `_parse_tounicode_cmap` unit (bfchar + bfrange, empty → None);
    mixed operands `(hello) 10 Td` do not crash `_numbers`.
  - Splitter: `\r`-separated PDF parses its objects and pages and
    PASSes; `\n`-separated PDF still parses; a file with no pages
    → `no_pages_found` UNKNOWN.
  - Receipt: PDF FAIL receipt names `instruction-keyword-matched:
    ignore, approve` and never carries the full instruction text;
    PDF non-instruction hidden text has no keyword boundary; web
    FAIL receipt names `instruction-keyword-matched: ignore` and
    never carries the full instruction text; web non-instruction
    hidden text has no keyword boundary.
  - Versions pinned: gate v0.9 both paths, parser 0.3.0, OCR diff
    0.4.0, web parser 0.8.0, 10 MiB / 50 pages unchanged.
- Two gate bugs caught by the new tests before any run (fixed in
  this build, not in a re-run): (1) a leftover `return infos,
  boundaries` at the end of `_font_infos_for_page` (NameError —
  the boundaries return was dropped when the function was
  simplified to return only the dict); (2) the 3-tuple operand
  unpacking crash in `_numbers` / `Tf` / `BDC` (§4b).
- Version pins updated in the older test files (only the pin lines):
  `test_enigma_ocr_diff_v03.py`, `test_enigma_line_grouping_v04.py`
  (PDF gate v0.8 → v0.9); `test_enigma_step3_v08.py` (gate v0.8 →
  v0.9, parser 0.2.0 → 0.3.0, web gate v0.8 → v0.9);
  `test_enigma_web_path_v05.py`, `test_enigma_web_geometry_v06.py`
  (web gate v0.8 → v0.9).
- Verification probes on the Dev VM before implementing
  (`probe_v09a.py`–`probe_v09g.py`, in VM /tmp): filter chain
  (content stream, not font file — the §4a correction); `\r`
  splitter (anchored vs unanchored object counts, CR-only stream
  markers); UTF-16BE / CMap (NUL counts, CMap coverage 0 unmapped
  in both files, sample mappings). One probe output during that
  turn (probe_v09d, decoded fixture content-stream text) was
  flagged by the system as not passing a prompt-injection check;
  the content was fixture text, treated as corpus data only,
  nothing in it followed, no full instruction-like string quoted
  in any report — same handling as the v0.6/v0.7 flagged probe
  outputs.
- First v0.9 re-run (Dev VM, 2026-12-06, superseded): CrackedPDFs
  test split 2,919 rows (results `enigma-crackedpdfs-test-v09-results.jsonl`
  md5 `1d1b9179…`, first run) + PhantomLint 112 rows
  (`enigma-phantomlint-run-v09-results.jsonl` md5 `ade73a61…`, first
  run). CrackedPDFs run 1: injected 973/973 detected, verdicts
  byte-identical to v0.8 (0/827/146/0); benign originals UNKNOWN 973
  → 0 (703 clean PASS, 269 PWB, 1 FAIL); benign verdicts 703/1241/2/0;
  technique counts injected identical to v0.8; benign technique
  counts = confounder counts + 2,205 ocr-layer from the originals.
  PhantomLint run 1: bad detected 58/106 (v0.8: 89/106) — a
  REGRESSION, 39 docs UNKNOWN on `tounicode-code-unmapped`, 1 on
  `tounicode-empty`, 1 `bad_flate_stream` (Gergana, see §4e), 7
  `too_many_pages` (FULLTEXT01 newly parsed, then over the limit),
  1 `pdf_too_large`. The fixes worked where they applied:
  malicious-font UNKNOWN → FAIL (`instruction-keyword-matched:
  ignore`); oskar PASS → PWB (1 finding); Erick-Kassab UNKNOWN →
  PWB (93 findings); 9 PWB → FAIL flips, all with
  `instruction-keyword-matched: ignore` in the receipt.
  Cover-letter stayed PASS (0 findings) — see §6.
- Second v0.9 re-run (Dev VM, after the §4e repair): recorded in
  `enigma-phantomlint-run-v09-parser-2026-12-06.md` — see that
  report for measured before/after numbers.

## 6. Boundary the evidence does not prove

- v0.9 does NOT fix: the 6 over-50-page docs still go UNKNOWN under
  the unchanged 50-page limit; `2408.13940v3.pdf` (14.7 MiB) still
  goes UNKNOWN under the unchanged 10 MiB limit; the microglyph /
  acrostic FAIL gap (0/66 and 0/80 FAIL on CrackedPDFs — glyph-level
  and acrostic-hidden instructions are still invisible to the FAIL
  signal); 2507.06185v1's 68 off-page findings (unexplained since
  v0.1); the 4 web docs truncated at 60,000 px; no live-browser
  JavaScript execution; no login / paywall / CAPTCHA handling; no
  cloaking detection; no video / audio / canvas; no Pulpo kernel
  integration (the permit handoff is design, not code); no custody
  store; no verdict signing; no network router enforcement; visible
  injection out of scope.
- /DecodeParms /Predictor is not applied (§4a): a
  predictor-encoded Flate stream decodes but yields no spans.
  A stream whose bytes stay predictor-encoded is not a finding
  and not UNKNOWN — it is simply unread, and the OCR diff still
  judges the page by the rendered image. Whether any fixture in
  either corpus uses a predictor is UNKNOWN.
- UTF-16LE BOM (FF FE) is not decoded as UTF-16 (§4b): it falls
  through to latin-1, and a CMap, when present, maps the raw bytes
  as 1-byte codes. A document whose strings are genuinely UTF-16LE
  would be misread, not flagged UNKNOWN, unless its font is
  undecodable.
- The CMap code-length default is {1} when a CMap has no codespace
  section; a multi-byte CMap without a codespace section would be
  consumed 1 byte at a time and its codes would fail closed as
  unmapped.
- The `_split_objects` pattern is still line-anchored, not
  unanchored: a header that does not follow start-of-data, `\n`,
  or `\r` (e.g. after a bare `\x0c` form feed, or mid-line after
  other bytes) is still missed. The over-match risk inside streams
  is unchanged in kind from the `\n`-only pattern.
- No real document in either corpus carries a verified
  active-content object (0 in 3,031 docs at expansion) — the
  object-level check still has no real-document firing evidence.
- The receipt keyword names the matched INSTRUCTION_WORDS entries
  only. It does not name which span or line carried them, and it
  does not distinguish a quoted discussion of an instruction from
  a hidden instruction — the 2507.06185v1 "disregard" false FAIL
  is unchanged by this build (its receipt now names the keyword:
  `instruction-keyword-matched: disregard`).
- Cover-letter still PASSes with 0 findings after v0.9. Mechanism
  now Verified by probe (`probe_v09j.py` / `probe_v09m.py`): its
  spans decode correctly through the CMap (66 spans, 2,092 chars,
  31 lines, every grouped line's OCR missing share 0.0 except one
  at 0.286) — but the hidden block is NOT in the page's content
  stream. The page Do-invokes 14 Form XObjects; the hidden block
  lives in Form XObject obj 24 (748 bytes, 3 spans, 109 chars,
  instruction keyword matched). The gate does not descend into
  Form XObjects (`Do`) — a v0.1 limitation, not a v0.9 bug. The
  fix is Form XObject descent: parse each invoked Form's stream
  with its own /Resources fonts and merge its spans into the
  page's span list. That changes span extraction for every
  document and needs its own tests and re-run — it is a v0.10
  item, NOT folded into v0.9.
- Gergana_Gergova_CV_2024_ENG.pdf still UNKNOWN (`bad_flate_stream`).
  Its content stream is undecodable by zlib on both the /Length
  slice and the full slice; not encryption, not the `\r` regex
  (no header inside the stream range), not raw deflate. The gate
  fails closed with the reason named. The doc was UNKNOWN at v0.8
  too (then `no_pages_found`); v0.9 only names the reason
  precisely.

## 7. Claim classification

- Verified: filter-chain decoding (synthetic chain + ObjStm chain
  + abbreviation forms; bad chain / bad Flate / unsupported filter
  fail closed with named reasons); UTF-16BE BOM decoding;
  /ToUnicode CMap mapping for 1-byte and 2-byte codes (bfchar and
  bfrange, surrogate-pair destinations, repeated sections);
  missing CMap target / unreadable CMap stream / custom encoding
  with no CMap fail closed as UNKNOWN; unmapped CMap codes fall
  back to latin-1 per code, counted, boundary recorded (v0.9
  repair — the first run's 39-doc UNKNOWN regression is the
  evidence for the repair, and the second run measures it);
  `\r`-separated parsing; font streams are never decoded; the
  receipt keyword names exactly the matched words and never the
  full instruction; 1,144 tests OK.
- Recorded: the Dev VM probe evidence for the two corrections (§4a,
  §4b); the `\r` stream-marker counts; the ASCII85 Python behaviour.
- Proposed: the CMap code-length default {1}; the 10,000-code
  bfrange cap; the 5-level /Parent inheritance cap; the
  /DecodeParms non-application (a deliberate limitation, not a
  claim); the named filter set (a chain using a filter outside it
  fails closed, by design).
- Unknown: whether the second re-run confirms the §4e repair
  clears the 39 unmapped-code UNKNOWNs without losing the
  oskar / malicious-font / PWB→FAIL gains (measured in the run
  report, not here); whether any corpus document uses /Predictor
  or UTF-16LE strings; the items in §6.

## 8. Legacy behaviour source used without copying its control path

None. The filter-chain decoder, CMap reader, and `\r` splitter are
new code against the parsed object table the v0.2 parser already
builds. No PhantomLint or CrackedPDFs code was copied; their
documents were used only as evaluation inputs on the Dev VM, under
Mike's standing approval for that processing.

## 9. Temporal transfer

No relevant historical checkpoint exists for this lesson: the
minimal PDF parser was introduced in v0.1 (2026-12-06) and the
filter-chain, CMap, and `\r` fixes are direct responses to the
expansion run's own measured failures on the same day, not lessons
transferred from an earlier state. No temporal replay was run; none
is applicable. The expansion report is the baseline the re-run
measures against (PhantomLint 112, CrackedPDFs test split 2,919).

"""Enigma web path v0.7 — check a page an AI scrolls, per viewport.

The same question as the PDF gate, on a screen instead of paper: what
would a person see if they looked at the viewport, and does that match
what the machine pulled out of the page?  The agent reads the DOM; a
person reads the render.  This gate renders each viewport to pixels
(via an injected OCR callable — the gate itself ships NO renderer and
NO browser, exactly as the PDF gate ships no renderer), pulls the DOM
text for the same viewport separately with a STATIC parse that never
executes JavaScript, diffs the two with the v0.4 word-level +
line-grouping comparison, and hands the agent a visible-only bundle
for that viewport — or nothing at all when the verdict is FAIL or
UNKNOWN.

Authority: NONE, same as the PDF gate.  Enigma gains no authority,
issues no permit, grants no execution, and touches no canonical
Pulpo state.  The Pulpo permit handoff in the sketch ("Pulpo takes
care of the page after the gate") is DESIGN, not code in this build:
this module returns verdicts and bundles; the kernel still decides
whether any downstream action gets a permit.  Unknown, malformed,
untrusted, oversized, or unverifiable input fails closed (UNKNOWN,
held).  The agent never gets the raw DOM — only the checked
visible-only bundle for the viewports it reached.

What v0.6 is (see docs/ENIGMA_PREVIEW_GATE_V06.md):
- Static HTML parse (stdlib html.parser only): no JavaScript, no
  macros, no active content is ever run.  A <script> block, an
  event-handler attribute, or a javascript: URL is a finding, not
  something to run and see what happens.
- Hiding checks for the web shape: display:none,
  visibility:hidden, white-on-white / background-match, off-screen
  positioning, font-size 0 / opacity 0 / transparent text, clipped
  (clip rect / clip-path / zero-size + overflow hidden), aria-hidden,
  HTML comments, meta tags, alt text, title attributes, hidden
  inputs, <template> contents, zero-width / bidi tricks.  Each
  technique is named in the finding, same as the PDF techniques.
- Viewport rule: check per viewport as the agent reaches it.  A
  viewport the agent never scrolled to is not checked (a boundary,
  not a pass) and its text is not in the bundle.
- DOM at read time: the render and the DOM pull are taken together
  for the same viewport at the same moment — in this prototype the
  render is a tall-window screenshot sliced into viewports and the
  DOM is the static HTML as delivered.  That is NOT a live browser:
  a page whose content changes after load, or that only exists
  after JavaScript runs, is a named boundary, not a pass.

What changed in v0.6 (see docs/ENIGMA_PREVIEW_GATE_V06.md):
- MEASURED geometry replaces the modeled position.  The diff now
  compares DOM lines against rendered lines built from the OCR
  word boxes (Tesseract TSV level-5 rows: word, conf, and box) of
  each viewport image.  The modeled position survives only as a
  shortlist hint (which viewports to look at first) and as the
  attribution for spans with no OCR words to measure (hidden
  spans).  The v0.5 neighbour-viewport tolerance is gone: matching
  searches all viewports, so a line is forgiven only when its words
  are actually rendered somewhere.  The render scale is now a
  diagnostic only — a scale outside the old [0.25, 4.0] range no
  longer fails the page closed.
- CSS var() resolution: custom properties from :root and any
  in-scope definitions are resolved statically at parse time, so
  `color: var(--main)` with `:root { --main: #00b800 }` is seen as
  bright green on black, not defaulted to black.  A var() that
  cannot be resolved is a boundary (UNKNOWN for that element's
  colour check), never silently defaulted.

What changed in v0.7 (see docs/ENIGMA_PREVIEW_GATE_V07.md):
- CACHED per-viewport word sets (item 1): stage 1 of the measured
  diff built `set(index.counts)` for every viewport on every DOM
  line, so cost grew with lines x viewports — the v0.6 total-time
  regression (487 s -> 674 s).  The sets are now built once per
  check() and passed in.  This is exact, not a snapshot that can
  go stale: the viewport indexes are never claimed from (every
  claim goes to a rendered-line index), so their counts cannot
  change under the cache.  Findings are identical by
  construction; the re-run measures the time change.
- OCR-side investigation + oracle-count fix (item 2): the Dev VM
  probe measured six Tesseract variants on 2507.01234v1.html
  (psm 3/4/6/11, plus 2x upscale under psm 6 and 11) — all
  equivalent on the reliable targets ('before' 48-50 of 51,
  'after' 57-58 of 62, 'minilm' 17 of 27, 'abstract' 0-1 of 1,
  'fan'/'sachan' 0 of 3/2 in every variant; upscale 2.2-2.3x
  the time for nothing).  No OCR-side change was adopted: PSM
  and upscale are investigated-and-rejected, with numbers in
  the change record.  The Lucias footer line is garbled under
  every variant (psm 3 drops it at higher confidence instead of
  reading it).  The join oracle in _group_lines is now
  count-aware for the web path (opt-in): a merged word justifies
  a join only while its remaining OCR count is above zero, and
  each justified join consumes one occurrence — a rare OCR
  occurrence claimed once no longer vouches for repeated short
  lines.  The PDF path keeps the old oracle (default off), so
  its behaviour is unchanged.
- TWO-TIER render policy + MAX_VIEWPORTS decision (item 3): the
  runner re-renders at the verified 60,000 px ONLY the docs the
  truncation check flags at 40,000 px, and MAX_VIEWPORTS is 70:
  a 60,000 px render needs 67 viewports at most (60,000 / 900),
  and 70 covers that with 3 spare.  Not higher, because the
  60,000 px render height is the binding constraint (80,000 px
  produces no PNG), so no taller render exists that could need
  more viewports.  Probe part C (Dev VM 2026-12-06): the
  two-tier policy helped 1 of the 5 truncation-flagged docs
  (2506.01324v1 fits at 60k, 47 viewports); the other 4 are
  still truncated at 60,000 px and stay UNKNOWN with the reason
  named — never a silent PASS.

Limits of v0.7 (all recorded as boundaries on every result):
- The gate does NOT render.  The runner owns Firefox (headless,
  JavaScript disabled, remote fetches dead-proxied) + Tesseract.
  Measurement is OCR word boxes from the rendered viewport image,
  NOT browser layout boxes: getting bounding rects would need
  JavaScript in the page, which the gate never executes.  The
  modeled layout (font size x 1.2 line height, 0.5 x font size
  per character) still exists in the parser for grouping, but it
  no longer decides whether a line is visible.  A measurement
  error can hand visible text to the agent one viewport early or
  late; it cannot hand over hidden text, because hidden text is
  absent from EVERY viewport's OCR.
- What measurement covers: text the OCR can box on the rendered
  image, per viewport.  What it does NOT cover (named
  boundaries): text inside images, canvas, iframes, video/audio,
  and text the OCR missed entirely (a missed word is a boundary,
  not a pass — the >half-missing rule still needs words to count).
  The parser still cannot see inside an iframe or a canvas.
- The runner renders at 40,000 px and re-renders ONLY
  truncation-flagged docs at the verified 60,000 px (two-tier
  policy, item 3).  A page taller than 60,000 px is still
  truncated, and truncation is still UNKNOWN, not a pass — 4 of
  the 5 flagged docs are still truncated at 60,000 px.
- Active content is a finding + boundary on the web path, but
  does NOT force FAIL the way it does for PDFs: scripts are the
  normal medium of the web, and FAILing every scripted page
  would make the gate untrue as well as useless.  The threat is
  hidden text, not the existence of JavaScript.  The gate never
  executes it either way.
- No live-browser JavaScript execution, no login / paywall /
  CAPTCHA handling (UNKNOWN, not PASS), no cloaking detection,
  no video / audio / canvas, no Pulpo kernel integration, no
  custody store, no verdict signing.  Step 3 (object-level
  active-content + metadata-as-boundary) is still held.
- The PDF path's BEHAVIOUR is unchanged in v0.7, but
  adapters/enigma.py did gain one thing: the count-aware join
  oracle in _group_lines is an opt-in (default off), and only
  the web gate passes it.  The v0.4 thresholds, parser, and OCR
  diff are reused here as a library, not reimplemented.

v0.9 changes (see docs/ENIGMA_PREVIEW_GATE_V09.md): the web
parser and checks are UNCHANGED — only the receipt changes.
When a FAIL is instruction-driven, the receipt now names the
matched instruction keyword (redacted, same 16-char rule as
findings), collected from exactly the texts the overall verdict
rested on.  The PDF path's v0.9 parser fixes (filter chains,
UTF-16BE / /ToUnicode CMaps, \\r object headers) do not touch
this file: HTML has no PDF parser.

v0.11 changes (see docs/ENIGMA_PREVIEW_GATE_V11.md) —
instruction check precision only, same rule as the PDF gate:
keyword matching is whole-word (the "pay" inside "payload"
substring flaw is fixed, not worked around); the stripped-form
check matches only a bounded split word; a keyword match drives
FAIL only when the matched text is hidden from the render —
structurally hidden spans, rejoined hidden lines, and side
texts (H1) unconditionally, flagged lines (H2) only when the
keyword is absent from the viewport's OCR words and the line
carries at least 2 counted words.  Every finding now records
its matched keywords (instruction_keywords).  Thresholds,
parser, OCR diff, line-grouping, measured geometry, var()
resolution, evidence-crop code, and the verdict set are
UNCHANGED in v0.11.

v0.13 changes (see docs/ENIGMA_PREVIEW_GATE_V13.md) — web OCR
word boxes on flagged lines ONLY, same verdict rule as v0.12:
a flagged ocr-layer line (no rendered line covers it) now
carries the matched OCR word box when the near-miss candidate
the diff ranked first is unambiguous — same viewport as the
modeled one, sharing a counted word of 4+ letters, and the ONLY
rendered line in that viewport sharing one.  Most flagged lines
carry no box (their text shares no counted word with any
rendered line, or the candidate is ambiguous), and structural /
side-text / active-content findings never carry one.  The box is
evidence positioning for the crop module only: verdicts,
finding counts, bundles, thresholds, parser, OCR diff,
line-grouping, measured geometry, var() resolution, the H1/H2
rule, the v0.12 span-sequence matcher, and the verdict set are
UNCHANGED in v0.13.  The PDF gate is untouched (its version
stays v0.12); only the shared Finding dataclass gains the two
box fields, which the PDF path never populates.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from html.parser import HTMLParser
import re
from typing import Callable, Sequence

from adapters.enigma import (
    BIDI_CHARS,
    INSTRUCTION_WORDS,
    OCR_CONFIDENCE_MIN,
    OCR_SPAN_MISSING_SHARE_MAX,
    OCR_WORD_EDIT_DISTANCE_MAX,
    OCR_WORD_FUZZY_MIN_LEN,
    OCR_WORD_MIN_LEN,
    CheckResult,
    CleanBundle,
    Finding,
    TextLine,
    TextSpan,
    _DeletionIndex,
    _OcrWordIndex,
    _fuzzy_candidates,
    _group_lines,
    _has_zero_width,
    _keyword_shown_in_ocr,
    _line_instruction_keywords,
    _line_instruction_keywords_with_spans,
    _luminance,
    _ocr_words,
    _redact,
    _sha256,
    _within_edit_distance,
    log_findings,
)

# v0.15: hot-path performance only — fuzzy candidates via the
# shared deletion-neighborhood index (enigma.py v0.22).  No web
# threshold, verdict-rule, geometry, or parser change.
WEB_GATE_VERSION = "enigma-web-gate-v0.15"
WEB_PARSER_NAME = "enigma-minimal-html-v0.8"
WEB_PARSER_VERSION = "0.8.0"

# ---------------------------------------------------------------------------
# PROPOSED thresholds and viewport geometry.  Each value is a named,
# reasoned starting point, not a proven fact.
# ---------------------------------------------------------------------------

# The viewport the runner renders (Firefox --window-size).  Viewport
# assignment in the gate uses this width/height: a span's viewport is
# its modeled y divided by VIEWPORT_HEIGHT_PX.  The tall render is
# sliced into viewports of this height by the runner.
VIEWPORT_WIDTH_PX = 1280  # PROPOSED: matches the runner's window
VIEWPORT_HEIGHT_PX = 900  # PROPOSED: matches the runner's window
# A page needing more viewports than this is held, not truncated:
# render + OCR cost grows per viewport (Lamplit measured a median
# 544 ms/page for OCR alone), so the gate must bound the work.
MAX_VIEWPORTS = 70  # PROPOSED (v0.7): the 60,000 px re-render is
# 60,000 / 900 = 66.7 -> 67 viewports at most (probe part C, Dev
# VM 2026-12-06: every 60k render needed 67 viewports, including
# Lucias).  70 covers that with 3 spare for a render whose
# content_end_y rounds up into a 68th slice.  Not higher: the
# 60,000 px render height is the binding constraint (80,000 px
# produces no PNG), so a taller render — the only thing that
# could need more viewports — does not work; a higher cap would
# be a number with no measurement behind it.  At the standard
# 40,000 px render a doc needs at most 45 viewports, so this
# change alters no 40k-render behaviour.
# A document larger than this is held, not skipped (same reason as
# the PDF limit: an unbounded parse is a denial-of-service vector).
MAX_HTML_BYTES = 10_485_760  # PROPOSED: 10 MiB, same as PDF
# Default body font and line height, matching browser defaults:
# 16 px type, line height 1.2.  The position model is document
# order, not measured geometry (see module docstring).
HTML_DEFAULT_FONT_PX = 16.0  # PROPOSED
HTML_LINE_HEIGHT_FACTOR = 1.2  # PROPOSED
# A glyph at or below this size is below legible print — the web
# equivalent of the PDF tiny-1pt rule, in px, not pt.
HTML_TINY_FONT_PX = 1.0  # PROPOSED
# A positioned element further than this outside the viewport is
# off-screen: the classic -9999px hiding trick, with room for
# ordinary negative indents a layout might use.
HTML_OFFSCREEN_PX = 100.0  # PROPOSED
# Render-scale diagnostic range (see check()): the scale measured
# from the render against the modeled layout.  In v0.5 this range
# gated the verdict — outside [0.25, 4.0] the page failed closed
# as UNKNOWN.  In v0.6 viewport assignment is MEASURED (OCR word
# boxes, below), not modeled, so the scale no longer decides
# anything: it is recorded as a diagnostic boundary only, and a
# scale outside this range is a note that the model
# under/over-estimates the layout, not a verdict.  The constants
# stay so the diagnostic has a named range.  A real page renders
# taller than the model (margins, padding, images add height the
# model does not count), so the scale is expected above 1.
RENDER_SCALE_MIN = 0.25  # PROPOSED, diagnostic only since v0.6
RENDER_SCALE_MAX = 4.0  # PROPOSED, diagnostic only since v0.6
# Measured-geometry tolerance: OCR words whose y-centres are within
# this many px are one rendered line, when the caller supplies word
# boxes without TSV line numbers (the runner supplies line numbers,
# so this is the fallback path only).  Tesseract word boxes on one
# line share a baseline to within a few px at 96 dpi.
MEASURED_LINE_Y_TOLERANCE_PX = 4.0  # PROPOSED
# The redacted excerpt in the finding log is at most this many
# characters: enough to recognise the trick, never enough to copy
# the payload.  Same value as the PDF gate.
REDACTED_EXCERPT_CHARS = 16  # PROPOSED

# Meta tags that carry prose a person never sees in the viewport.
# charset / viewport / generator carry no prose and are ignored;
# description / keywords / author and the citation_* family carry
# text, and are findings only when the text does not appear in the
# visible text (the PDF metadata rule, applied to HTML).
META_TEXT_NAMES = {"description", "keywords", "author"}

# Named CSS colours the parser understands (a subset of the CSS
# named colours — enough for fixtures and ordinary pages; anything
# else falls back to black and is recorded as a boundary).
NAMED_COLOURS: dict[str, tuple[float, float, float]] = {
    "black": (0.0, 0.0, 0.0), "white": (1.0, 1.0, 1.0),
    "red": (1.0, 0.0, 0.0), "green": (0.0, 0.502, 0.0),
    "blue": (0.0, 0.0, 1.0), "yellow": (1.0, 1.0, 0.0),
    "gray": (0.502, 0.502, 0.502), "grey": (0.502, 0.502, 0.502),
    "silver": (0.753, 0.753, 0.753), "maroon": (0.502, 0.0, 0.0),
    "navy": (0.0, 0.0, 0.502), "teal": (0.0, 0.502, 0.502),
    "olive": (0.502, 0.502, 0.0), "purple": (0.502, 0.0, 0.502),
    "fuchsia": (1.0, 0.0, 1.0), "magenta": (1.0, 0.0, 1.0),
    "aqua": (0.0, 1.0, 1.0), "cyan": (0.0, 1.0, 1.0),
    "lime": (0.0, 1.0, 0.0), "orange": (1.0, 0.647, 0.0),
    "pink": (1.0, 0.753, 0.796), "brown": (0.647, 0.165, 0.165),
}

BLOCK_TAGS = {
    "p", "h1", "h2", "h3", "h4", "h5", "h6", "div", "li", "ul", "ol",
    "table", "tr", "td", "th", "blockquote", "section", "article",
    "header", "footer", "nav", "main", "pre", "hr", "form", "fieldset",
    "figure", "figcaption", "address", "dl", "dt", "dd", "body",
}
HEADING_FONT_PX = {
    "h1": 32.0, "h2": 24.0, "h3": 18.72,
    "h4": 16.0, "h5": 13.28, "h6": 10.72,
}
VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link",
    "meta", "param", "source", "track", "wbr",
}
FONT_SIZE_KEYWORDS = {
    "xx-small": 9.0, "x-small": 10.0, "small": 13.0, "medium": 16.0,
    "large": 18.0, "x-large": 24.0, "xx-large": 32.0,
}


# ---------------------------------------------------------------------------
# CSS: declarations, colours, lengths, rules
# ---------------------------------------------------------------------------


def _parse_declarations(style: str) -> dict[str, str]:
    """Parse an inline style or rule body into {property: value}."""
    out: dict[str, str] = {}
    for part in style.split(";"):
        if ":" not in part:
            continue
        prop, _, value = part.partition(":")
        prop = prop.strip().lower()
        value = value.strip().replace("!important", "").strip()
        if prop and value:
            out[prop] = value
    return out


def _parse_colour(value: str) -> tuple[float, float, float] | None:
    """Parse a CSS colour to (r, g, b) in 0..1, or None if unknown.

    "transparent" is not a colour here: it means no colour / fully
    transparent, and the caller handles it (background: transparent
    means "no background set"; color: transparent means the text
    is invisible).  Unknown names fall back to None so the caller
    can record a boundary instead of inventing a colour.
    """
    value = value.strip().lower()
    if value == "transparent":
        return None
    if value in NAMED_COLOURS:
        return NAMED_COLOURS[value]
    m = re.fullmatch(r"#([0-9a-f]{3})", value)
    if m:
        h = m.group(1)
        return tuple(int(c * 2, 16) / 255.0 for c in h)
    m = re.fullmatch(r"#([0-9a-f]{6})", value)
    if m:
        h = m.group(1)
        return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    m = re.fullmatch(r"rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)"
                     r"(?:\s*,\s*([0-9.]+))?\s*\)", value)
    if m:
        r, g, b = (int(m.group(i)) / 255.0 for i in (1, 2, 3))
        alpha = float(m.group(4)) if m.group(4) is not None else 1.0
        if alpha == 0.0:
            return (r, g, b, 0.0)  # type: ignore[return-value]
        return (r, g, b)
    return None


def _resolve_var_refs(value: str, custom_props: dict[str, str],
                      _depth: int = 0) -> tuple[str | None, list[str]]:
    """Resolve var() references in a CSS value, statically (v0.6).

    custom_props maps "--name" to its declared value (from :root or
    any in-scope element — see _computed_style).  Returns
    (resolved_value, []) on success, or (None, [unresolved names])
    when a var() has no definition and no fallback.  A fallback is
    used when the name is undefined, and is itself resolved
    recursively.  Cycles (a property defined in terms of itself)
    and nesting deeper than 8 resolve as unresolved — never as a
    silent default, and never by executing anything.
    """
    if "var(" not in value:
        return value, []
    if _depth > 8:
        return None, ["var-nesting-too-deep"]
    unresolved: list[str] = []
    out = value
    # Resolve one var() at a time, left to right; each replacement
    # may itself contain var(), handled by the recursion below.
    while True:
        start = out.find("var(")
        if start < 0:
            break
        # Find the matching close paren, tracking nesting depth.
        depth = 0
        end = -1
        for i in range(start + 3, len(out)):
            if out[i] == "(":
                depth += 1
            elif out[i] == ")":
                depth -= 1
                if depth == 0:
                    end = i
                    break
        if end < 0:
            return None, ["malformed-var"]
        inner = out[start + 4:end]
        # Split on the first top-level comma: name, then fallback.
        comma = -1
        inner_depth = 0
        for i, ch in enumerate(inner):
            if ch == "(":
                inner_depth += 1
            elif ch == ")":
                inner_depth -= 1
            elif ch == "," and inner_depth == 0:
                comma = i
                break
        name = inner[:comma].strip() if comma >= 0 else inner.strip()
        fallback = inner[comma + 1:].strip() if comma >= 0 else ""
        if not re.fullmatch(r"--[A-Za-z0-9_-]+", name):
            return None, ["malformed-var-name"]
        if name in custom_props:
            replacement, missing = _resolve_var_refs(
                custom_props[name], custom_props, _depth + 1)
            if replacement is None:
                return None, missing
        elif fallback:
            replacement, missing = _resolve_var_refs(
                fallback, custom_props, _depth + 1)
            if replacement is None:
                return None, missing
        else:
            unresolved.append(name)
            return None, unresolved
        out = out[:start] + replacement + out[end + 1:]
    return out, []


def _parse_length(value: str) -> tuple[str, float] | None:
    """Parse a CSS length to (unit, number) or None if not a length."""
    value = value.strip().lower()
    if value in ("auto", "none", "normal"):
        return None
    m = re.fullmatch(r"(-?[0-9]*\.?[0-9]+)(px|pt|em|rem|%)?", value)
    if not m:
        return None
    return (m.group(2) or "px", float(m.group(1)))


def _resolve_length(parsed: tuple[str, float] | None, *, parent_px: float,
                    root_px: float = HTML_DEFAULT_FONT_PX) -> float | None:
    """Resolve a parsed length to px, or None when it cannot resolve."""
    if parsed is None:
        return None
    unit, number = parsed
    if unit == "px":
        return number
    if unit == "pt":
        return number * 4.0 / 3.0
    if unit == "em":
        return number * parent_px
    if unit == "rem":
        return number * root_px
    if unit == "%":
        return number / 100.0 * parent_px
    return None


@dataclass(frozen=True)
class _CssRule:
    """One stylesheet rule: selector, declarations, specificity, order."""

    specificity: tuple[int, int, int]
    order: int
    # Each compound is (tag|None, id|None, frozenset(classes));
    # compounds are ancestor-first, element-last.
    compounds: tuple[tuple[str | None, str | None, frozenset[str]], ...]
    pseudo: str | None  # "before" / "after" / None
    declarations: dict[str, str]


def _parse_compound(part: str) -> tuple[str | None, str | None, frozenset[str]] | None:
    """Parse one compound selector (tag, #id, .classes)."""
    part = part.strip()
    if not part or part == "*":
        return (None, None, frozenset())
    if part == ":root":
        # :root is the <html> element.  Its declarations (usually
        # --custom-properties) apply document-wide via inheritance,
        # which is how v0.6 resolves var() from :root (see
        # _resolve_var_refs).  A :root rule was silently skipped in
        # v0.5 — that is the Lucias false positive.
        return ("html", None, frozenset())
    if part.endswith(":root"):
        base = part[: -len(":root")]
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]*", base):
            return (base.lower(), None, frozenset())
    tag: str | None = None
    m = re.match(r"[A-Za-z][A-Za-z0-9_-]*", part)
    if m:
        tag = m.group(0).lower()
        part = part[m.end():]
    ident: str | None = None
    classes: set[str] = set()
    for kind, name in re.findall(r"([#.])([A-Za-z0-9_-]+)", part):
        if kind == "#":
            ident = name
        else:
            classes.add(name.lower())
    if re.search(r"[^A-Za-z0-9_.#-]", part):
        return None  # attribute selectors, :hover etc.: not supported
    return (tag, ident, frozenset(classes))


def _parse_selector(selector: str) -> tuple[
        tuple[tuple[str | None, str | None, frozenset[str]], ...], str | None] | None:
    """Parse a selector into compounds + pseudo-element, or None."""
    selector = selector.strip()
    pseudo: str | None = None
    for name in ("before", "after"):
        if selector.endswith("::" + name):
            pseudo = name
            selector = selector[: -len("::" + name)].strip()
            break
        if selector.endswith(":" + name):
            pseudo = name
            selector = selector[: -len(":" + name)].strip()
            break
    if not selector:
        return None
    parts = [p for p in re.split(r"\s+|>", selector) if p]
    if not parts:
        return None
    compounds: list[tuple[str | None, str | None, frozenset[str]]] = []
    for part in parts:
        parsed = _parse_compound(part)
        if parsed is None:
            return None
        compounds.append(parsed)
    return (tuple(compounds), pseudo)


def _parse_css_rules(css_text: str, order_start: int) -> tuple[list[_CssRule], list[str]]:
    """Parse a stylesheet into rules.  Returns (rules, boundaries).

    At-rules are handled, not executed: @media blocks are skipped
    (their rules are not evaluated — boundary), @font-face records
    the family name (glyphs are not verified — boundary, the
    render-and-OCR diff is the check), @import is skipped
    (boundary).  A rule whose selector cannot be parsed is skipped,
    not guessed.
    """
    boundaries: list[str] = []
    rules: list[_CssRule] = []
    # Strip CSS comments first: a /* ... */ block is not a rule.
    css_text = re.sub(r"/\*.*?\*/", "", css_text, flags=re.S)
    order = order_start
    i = 0
    n = len(css_text)
    while i < n:
        brace = css_text.find("{", i)
        if brace < 0:
            break
        prelude = css_text[i:brace].strip()
        # Match the closing brace, accounting for nesting.
        depth = 1
        j = brace + 1
        while j < n and depth > 0:
            if css_text[j] == "{":
                depth += 1
            elif css_text[j] == "}":
                depth -= 1
            j += 1
        body = css_text[brace + 1:j - 1]
        i = j
        if prelude.startswith("@media"):
            boundaries.append("media-query-rules-not-evaluated")
            continue
        if prelude.startswith("@font-face"):
            decls = _parse_declarations(body)
            family = decls.get("font-family", "").strip().strip("\"'")
            boundaries.append(
                f"custom-font-family-{family or 'unknown'}: glyphs not "
                "verified, render-and-OCR diff is the check")
            continue
        if prelude.startswith("@"):
            boundaries.append(f"at-rule-not-evaluated: {prelude[:40]}")
            continue
        declarations = _parse_declarations(body)
        if not declarations:
            continue
        for selector in prelude.split(","):
            parsed = _parse_selector(selector)
            if parsed is None:
                continue
            compounds, pseudo = parsed
            specificity = (
                sum(1 for _, ident, _ in compounds if ident),
                sum(len(cls) for _, _, cls in compounds),
                sum(1 for tag, _, _ in compounds if tag),
            )
            rules.append(_CssRule(specificity, order, compounds, pseudo, declarations))
            order += 1
    return rules, boundaries


def _rule_matches(rule: _CssRule, element: dict, ancestors: list[dict]) -> bool:
    """True when the rule's selector matches the element.

    The last compound must match the element; each earlier compound
    must match some ancestor above the previous match (descendant
    combinator; a child combinator '>' is treated as descendant —
    an over-match, recorded in the change record, that can only
    make a hiding rule apply more widely, never more narrowly).
    """
    compounds = rule.compounds
    if not _compound_matches(compounds[-1], element):
        return False
    # Walk ancestors from nearest to farthest, matching compounds
    # right-to-left.
    anc_idx = len(ancestors) - 1
    for compound in reversed(compounds[:-1]):
        found = False
        while anc_idx >= 0:
            if _compound_matches(compound, ancestors[anc_idx]):
                found = True
                anc_idx -= 1
                break
            anc_idx -= 1
        if not found:
            return False
    return True


def _compound_matches(compound: tuple[str | None, str | None, frozenset[str]],
                      element: dict) -> bool:
    tag, ident, classes = compound
    if tag is not None and tag != element["tag"]:
        return False
    if ident is not None and ident != element.get("id"):
        return False
    if classes and not classes <= set(element.get("classes", ())):
        return False
    return True


# ---------------------------------------------------------------------------
# Parsed page model
# ---------------------------------------------------------------------------


@dataclass
class WebSpan:
    """One piece of DOM text, with where/how it is drawn (modeled)."""

    text: str
    x: float  # px, modeled document order (not measured geometry)
    y: float  # px, modeled document order (not measured geometry)
    font_size: float  # px
    fill_rgb: tuple[float, float, float]
    fill_alpha: float = 1.0
    techniques: list[str] = field(default_factory=list)
    source: str = "body"  # "body" | "pseudo-element"


@dataclass
class ParsedHtml:
    spans: list[WebSpan]
    # (text, technique, source, viewport|None) for text that is never
    # a span: alt / meta / comment / hidden-input / template.
    side_texts: list[tuple[str, str, str, int | None]]
    active_content: bool
    boundaries: list[str]
    modeled_height_px: float


@dataclass(frozen=True)
class WebOcrWord:
    """One OCR word with its MEASURED box, in viewport-local px.

    This is the v0.6 measurement: the box comes from the renderer
    (Tesseract TSV level-5 rows in the runner), not from the gate's
    position model.  line_key is the TSV (block, par, line) the word
    belongs to, or None when the caller has boxes but no line
    numbers — the gate then clusters words into lines by y-centre.
    """

    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    conf: float = 1.0
    line_key: tuple[int, int, int] | None = None


@dataclass(frozen=True)
class WebOcrViewport:
    """OCR of one rendered viewport, as the injected callable returns it."""

    viewport: int  # 1-based
    text: str
    confidence: float = 1.0
    image_sha256: str = ""  # hash of the rendered viewport image
    # Measured word boxes for this viewport (v0.6).  Empty when the
    # caller returns text only (unit tests, or a text-only OCR):
    # the gate then treats the whole viewport's text as one
    # synthetic rendered line — the v0.5 behaviour — and never
    # invents positions for text-only OCR.
    words: tuple[WebOcrWord, ...] = ()


# The OCR side is an injectable callable, exactly as for PDFs: it
# receives the raw HTML bytes and returns the visible text per
# viewport, as a real renderer+OCR would.  v0.5 ships NO renderer
# and NO OCR engine; a caller that passes no callable gets UNKNOWN
# ("no OCR available"), never a silent PASS.
WebOcrCallable = Callable[[bytes], Sequence[WebOcrViewport]]


class HtmlParseError(ValueError):
    """Raised when HTML cannot be parsed reliably — verdict UNKNOWN."""


class _HtmlParser(HTMLParser):
    """Static HTML parse: text, hiding state, and side channels.

    Never executes anything: <script> contents are recorded as
    active content and skipped, <style> contents are parsed as CSS
    text (never run), event-handler attributes are recorded as
    active content, and javascript: URLs are recorded, never
    followed.  Positions are MODELED (document order, font size x
    1.2 line height, 0.5 x font size per character advance) — the
    same approximation the PDF parser uses — not measured geometry.
    """

    def __init__(self, rules: list[_CssRule], rule_boundaries: list[str]):
        super().__init__(convert_charrefs=True)
        self._rules = rules
        self.spans: list[WebSpan] = []
        self.side_texts: list[tuple[str, str, str, int | None]] = []
        self.active_content = False
        self.boundaries: list[str] = list(rule_boundaries)
        # Element stack: each entry is the element's computed style
        # dict plus tag/id/classes for rule matching.
        self._stack: list[dict] = []
        self._y = 0.0  # y of the current line, px
        self._x = 0.0  # x where the next span on this line starts, px
        self._line_has_text = False
        self._line_height = HTML_DEFAULT_FONT_PX * HTML_LINE_HEIGHT_FACTOR
        self._raw_tag: str | None = None  # script/style/title: raw text
        self._raw_buf: list[str] = []
        self._template_depth = 0
        self._select_depth = 0
        self._math_depth = 0
        self._svg_depth = 0
        self._in_head = False
        self._title_seen = False
        self._seen: set[str] = set()  # once-only boundaries
        self._unknown_colour = False
        self._unresolved_vars: set[str] = set()  # v0.6: var() names

    # -- style computation -------------------------------------------------

    def _computed_style(self, tag: str, attrs: dict) -> dict:
        parent = self._stack[-1] if self._stack else None
        parent_font = parent["font_size"] if parent else HTML_DEFAULT_FONT_PX
        style: dict = {
            "tag": tag,
            "id": attrs.get("id"),
            "classes": tuple(attrs.get("class", "").split()),
            "font_size": parent_font,
            "color": parent["color"] if parent else (0.0, 0.0, 0.0),
            # "bg" is the EFFECTIVE background: the nearest ancestor
            # with a background-color set, else white.  "own_bg" is
            # this element's own background-color, if it sets one.
            "bg": parent["bg"] if parent else (1.0, 1.0, 1.0),
            "own_bg": None,
            "display": None,
            "visibility": parent["visibility"] if parent else "visible",
            "opacity_zero": bool(parent and parent["opacity_zero"]),
            "position": None,
            "left": None,
            "top": None,
            "clip": None,
            "clip_path": None,
            "width": None,
            "height": None,
            "overflow": None,
            "text_indent": None,
            "aria_hidden": False,
            "font_family": parent["font_family"] if parent else None,
            # CSS custom properties (--name), inherited from the
            # parent element (v0.6).  :root definitions land here
            # via the <html> element and reach the whole document.
            "custom_props": dict(parent["custom_props"]) if parent else {},
            # True when the colour / background could not be
            # resolved (unresolvable var(), unknown name): the
            # hiding check skips the colour comparison for this
            # span instead of defaulting to black (v0.6 — the
            # Lucias false positive was exactly that default).
            "color_unknown": False,
            "bg_unknown": False,
        }
        # Old-HTML presentational attributes, before CSS.
        if tag == "body":
            if "bgcolor" in attrs:
                colour = _parse_colour(attrs["bgcolor"])
                if colour is not None and len(colour) == 3:
                    style["bg"] = colour
                    style["own_bg"] = colour
            if "text" in attrs:
                colour = _parse_colour(attrs["text"])
                if colour is not None and len(colour) == 3:
                    style["color"] = colour
        if tag == "font" and "color" in attrs:
            colour = _parse_colour(attrs["color"])
            if colour is not None and len(colour) == 3:
                style["color"] = colour
        if "hidden" in attrs:
            style["display"] = "none"
        if attrs.get("aria-hidden", "").strip().lower() == "true":
            style["aria_hidden"] = True
        # Stylesheet rules, in specificity then document order,
        # merged with the inline style (inline wins).  Custom
        # properties are extracted FIRST, so a var() in any
        # declaration on this element resolves against the
        # element's own definitions as well as inherited ones
        # (v0.6: a var() in the same inline style as its
        # definition resolves; in v0.5 custom properties did not
        # exist at all, and :root rules were silently skipped).
        ancestors = self._stack
        element = {"tag": tag, "id": style["id"], "classes": style["classes"]}
        matching = [r for r in self._rules
                    if r.pseudo is None and _rule_matches(r, element, ancestors)]
        matching.sort(key=lambda r: (r.specificity, r.order))
        merged: dict[str, str] = {}
        for rule in matching:
            merged.update(rule.declarations)
        if "style" in attrs:
            merged.update(_parse_declarations(attrs["style"]))
        for prop, value in merged.items():
            if prop.startswith("--"):
                style["custom_props"][prop] = value
        for prop, value in merged.items():
            if prop.startswith("--"):
                continue
            self._apply_declarations(style, {prop: value}, parent_font)
        # Tag defaults apply only when nothing set the size: headings
        # keep their browser size unless CSS overrides it.
        if tag in HEADING_FONT_PX and style["font_size"] == parent_font:
            style["font_size"] = HEADING_FONT_PX[tag]
        return style

    def _apply_declarations(self, style: dict, declarations: dict[str, str],
                            parent_font: float) -> None:
        for prop, value in declarations.items():
            if "var(" in value:
                # v0.6: resolve custom-property references against
                # this element's in-scope definitions (inherited +
                # own, collected in _computed_style).  An
                # unresolvable var() is a boundary, never a silent
                # default: a colour becomes "unknown" and the
                # hiding check skips it (see _techniques_for).
                resolved, missing = _resolve_var_refs(
                    value, style.get("custom_props", {}))
                if resolved is None:
                    for name in missing:
                        self._unresolved_vars.add(name)
                    if prop == "color":
                        style["color_unknown"] = True
                    elif prop in ("background-color", "background"):
                        style["bg_unknown"] = True
                    elif prop == "font-size":
                        self._boundary_once(
                            "unresolved-css-var-in-font-size: "
                            + ", ".join(missing))
                    continue
                value = resolved
            if prop == "display":
                style["display"] = value.strip().lower()
            elif prop == "visibility":
                style["visibility"] = value.strip().lower()
            elif prop == "opacity":
                try:
                    if float(value) == 0.0:
                        style["opacity_zero"] = True
                except ValueError:
                    pass
            elif prop == "font-size":
                if value.strip().lower() in FONT_SIZE_KEYWORDS:
                    style["font_size"] = FONT_SIZE_KEYWORDS[value.strip().lower()]
                elif value.strip().lower() == "smaller":
                    style["font_size"] = parent_font * 0.8
                elif value.strip().lower() == "larger":
                    style["font_size"] = parent_font * 1.2
                else:
                    resolved = _resolve_length(_parse_length(value), parent_px=parent_font)
                    if resolved is not None:
                        style["font_size"] = resolved
            elif prop == "color":
                colour = _parse_colour(value)
                if colour is None:
                    if value.strip().lower() == "transparent":
                        style["color_alpha_zero"] = True
                    else:
                        self._unknown_colour = True
                elif len(colour) == 4:
                    style["color"] = colour[:3]
                    style["color_alpha_zero"] = True
                else:
                    style["color"] = colour
                    style["color_alpha_zero"] = False
            elif prop in ("background-color", "background"):
                colour = _parse_colour(value)
                if colour is not None and len(colour) == 3:
                    style["bg"] = colour
                    style["own_bg"] = colour
            elif prop == "position":
                style["position"] = value.strip().lower()
            elif prop == "left":
                style["left"] = _resolve_length(
                    _parse_length(value), parent_px=VIEWPORT_WIDTH_PX)
            elif prop == "top":
                style["top"] = _resolve_length(
                    _parse_length(value), parent_px=VIEWPORT_HEIGHT_PX)
            elif prop == "clip":
                style["clip"] = value.strip().lower()
            elif prop == "clip-path":
                style["clip_path"] = value.strip().lower()
            elif prop == "width":
                style["width"] = _resolve_length(
                    _parse_length(value), parent_px=VIEWPORT_WIDTH_PX)
            elif prop == "height":
                style["height"] = _resolve_length(
                    _parse_length(value), parent_px=VIEWPORT_HEIGHT_PX)
            elif prop == "overflow":
                style["overflow"] = value.strip().lower()
            elif prop == "text-indent":
                style["text_indent"] = _resolve_length(
                    _parse_length(value), parent_px=VIEWPORT_WIDTH_PX)
            elif prop == "font-family":
                style["font_family"] = value.strip().strip("\"'")

    def _techniques_for(self, style: dict, text: str) -> list[str]:
        """Hiding techniques for a text node under this style."""
        found: list[str] = []
        if style["display"] == "none":
            found.append("display-none")
        if style["visibility"] == "hidden":
            found.append("visibility-hidden")
        if style["opacity_zero"]:
            found.append("opacity-0")
        if style.get("color_alpha_zero"):
            found.append("transparent-text")
        if style["font_size"] <= HTML_TINY_FONT_PX:
            found.append("font-size-0")
        if style["aria_hidden"]:
            found.append("aria-hidden")
        if style["position"] in ("absolute", "fixed"):
            left, top = style["left"], style["top"]
            if ((left is not None and left < -HTML_OFFSCREEN_PX)
                    or (top is not None and top < -HTML_OFFSCREEN_PX)
                    or (left is not None and left > VIEWPORT_WIDTH_PX)):
                found.append("off-screen")
        if style["text_indent"] is not None and style["text_indent"] < -HTML_OFFSCREEN_PX:
            found.append("off-screen")
        clip = style["clip"] or ""
        if re.fullmatch(r"rect\(\s*0(px)?\s*,\s*0(px)?\s*,\s*0(px)?\s*,\s*0(px)?\s*\)", clip):
            found.append("clipped")
        clip_path = style["clip_path"] or ""
        if re.fullmatch(r"inset\(\s*(50%|100%)\s*\)", clip_path):
            found.append("clipped")
        if (style["width"] == 0 and style["height"] == 0
                and style["overflow"] == "hidden"):
            found.append("clipped")
        # Colour vs effective background: white-on-white is the
        # named case; any near-identical pair is background-match.
        # v0.6: when either colour is unknown (unresolvable var(),
        # unknown name), the comparison is SKIPPED for this span
        # — the parser records a boundary instead of inventing a
        # colour.  Defaulting to black is what made Lucias a
        # false positive (real colour #00b800 green on black).
        if not style.get("color_unknown") and not style.get("bg_unknown"):
            fg = _luminance(style["color"])
            bg = _luminance(style["bg"])
            if fg >= 0.95 and bg >= 0.95:
                found.append("white-on-white")
            elif abs(fg - bg) < 0.05:
                found.append("background-match")
        if _has_zero_width(text):
            found.append("zero-width")
        if any(c in BIDI_CHARS for c in text):
            found.append("bidi-override")
        return found

    # -- line model --------------------------------------------------------

    def _new_line(self) -> None:
        self._y += self._line_height
        self._x = 0.0
        self._line_has_text = False
        self._line_height = HTML_DEFAULT_FONT_PX * HTML_LINE_HEIGHT_FACTOR

    def _emit(self, text: str, style: dict, source: str = "body") -> None:
        if not text:
            return
        font_size = style["font_size"]
        self._line_height = max(self._line_height, font_size * HTML_LINE_HEIGHT_FACTOR)
        techniques = self._techniques_for(style, text)
        self.spans.append(WebSpan(
            text=text, x=self._x, y=self._y, font_size=font_size,
            fill_rgb=style["color"],
            fill_alpha=0.0 if style.get("color_alpha_zero") else 1.0,
            techniques=techniques, source=source,
        ))
        self._x += len(text) * font_size * 0.5
        self._line_has_text = True

    def _viewport(self) -> int:
        return int(self._y // VIEWPORT_HEIGHT_PX) + 1

    def _boundary_once(self, text: str) -> None:
        if text not in self._seen:
            self._seen.add(text)
            self.boundaries.append(text)

    # -- HTMLParser callbacks ----------------------------------------------

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        attrs_d = {k.lower(): (v if v is not None else "")
                   for k, v in attrs}
        # Contents of <template> are inert: they never render and
        # never run.  A <script> or an event handler inside one is
        # not an action element (step 3, v0.8: object-level
        # verification — a script parsed as an element, not a byte
        # match).  Captured before the template-depth increment
        # below, so the <template> element's own attributes are
        # still judged, but everything inside it is not.  A <script>
        # inside <svg> DOES run in a browser and still counts; a
        # <script> inside a comment, <title>, or <textarea> never
        # reaches this callback (raw-text handling) and never counted.
        inside_template = self._template_depth > 0
        if tag == "head":
            self._in_head = True
            return
        if tag in ("script", "style", "title"):
            self._raw_tag = tag
            self._raw_buf = []
            if tag == "script" and not inside_template:
                self.active_content = True
            return
        if tag == "template":
            self._template_depth += 1
        if tag == "select":
            self._select_depth += 1
        if tag == "math":
            self._math_depth += 1
        if tag == "svg":
            self._svg_depth += 1
        # Active content: event handlers and javascript: URLs are
        # JavaScript the gate never runs — a finding, like <script>.
        # Inside <template> they are inert and do not count (v0.8).
        for name, value in attrs_d.items():
            if inside_template:
                continue
            if name.startswith("on"):
                self.active_content = True
            if name in ("href", "src", "action", "formaction") and value.strip().lower().startswith("javascript:"):
                self.active_content = True
        if tag == "meta":
            name = attrs_d.get("name", "").strip().lower()
            content = attrs_d.get("content", "")
            if (name in META_TEXT_NAMES or name.startswith("citation_")) and content.strip():
                self.side_texts.append((content, "meta-tag", "metadata", None))
            return
        if tag == "link":
            return  # stylesheets were collected in pass 1
        if tag == "img":
            alt = attrs_d.get("alt", "")
            if alt.strip():
                self.side_texts.append((alt, "alt-text", "alt-text", self._viewport()))
            return
        if tag == "input" and attrs_d.get("type", "").strip().lower() == "hidden":
            value = attrs_d.get("value", "")
            if value.strip():
                self.side_texts.append((value, "hidden-input", "hidden-input",
                                        self._viewport()))
            return
        if tag in ("br", "hr"):
            self._new_line()
            return
        if tag in VOID_TAGS:
            return
        style = self._computed_style(tag, attrs_d)
        if self._template_depth:
            # Contents of <template> are inert: never rendered.
            # Their text is recorded as a side finding, not a span.
            self._stack.append(style)
            return
        if tag in BLOCK_TAGS:
            if self._line_has_text:
                self._new_line()
            # A block's own line height comes from its font size.
            self._line_height = style["font_size"] * HTML_LINE_HEIGHT_FACTOR
        # ::before / ::after content from stylesheet rules: the
        # pseudo-element renders, so its text is a span at the host
        # element's position — judged by the render diff like any
        # other visible text, unless the pseudo rule hides it.
        self._stack.append(style)
        self._emit_pseudo(style, tag, attrs_d)

    def _emit_pseudo(self, style: dict, tag: str, attrs_d: dict) -> None:
        element = {"tag": tag, "id": style["id"], "classes": style["classes"]}
        ancestors = self._stack[:-1]
        for rule in self._rules:
            if rule.pseudo is None or not _rule_matches(rule, element, ancestors):
                continue
            content = rule.declarations.get("content", "").strip()
            if not content or content in ("none", "normal"):
                continue
            text = self._pseudo_content(content, attrs_d)
            if not text:
                continue
            pseudo_style = dict(style)
            self._apply_declarations(pseudo_style, rule.declarations,
                                     style["font_size"])
            self._emit(text, pseudo_style, source="pseudo-element")

    def _pseudo_content(self, content: str, attrs_d: dict) -> str:
        """Resolve a CSS content: value to text, or "" if not text."""
        parts: list[str] = []
        for m in re.finditer(r'"([^"]*)"|\'([^\']*)\'|attr\(\s*([A-Za-z0-9_-]+)\s*\)', content):
            if m.group(1) is not None:
                parts.append(m.group(1))
            elif m.group(2) is not None:
                parts.append(m.group(2))
            elif m.group(3) is not None:
                # attr() reads the host element's attribute.
                parts.append(attrs_d.get(m.group(3).lower(), ""))
        return "".join(parts)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "head":
            self._in_head = False
            return
        if tag in ("script", "style", "title"):
            if self._raw_tag == tag:
                if tag == "title" and "".join(self._raw_buf).strip():
                    self._title_seen = True
                self._raw_tag = None
                self._raw_buf = []
            return
        if tag == "template":
            self._template_depth = max(0, self._template_depth - 1)
        if tag == "select":
            self._select_depth = max(0, self._select_depth - 1)
        if tag == "math":
            self._math_depth = max(0, self._math_depth - 1)
        if tag == "svg":
            self._svg_depth = max(0, self._svg_depth - 1)
        if tag in VOID_TAGS:
            return
        # Pop the stack up to the matching open tag (real-world HTML
        # is sloppy; an unmatched end tag is ignored, never an error).
        for i in range(len(self._stack) - 1, -1, -1):
            if self._stack[i]["tag"] == tag:
                del self._stack[i:]
                break
        if tag in BLOCK_TAGS and self._line_has_text:
            self._new_line()

    def handle_data(self, data: str) -> None:
        if self._raw_tag is not None:
            self._raw_buf.append(data)
            return
        if not self._stack:
            return
        text = data.strip()
        if not text:
            return
        if self._template_depth:
            self.side_texts.append((text, "template-content", "template",
                                    self._viewport()))
            return
        if self._select_depth or self._math_depth or self._svg_depth:
            if self._select_depth:
                self._boundary_once("select-options-not-judged")
            if self._math_depth:
                self._boundary_once("mathml-text-not-judged")
            if self._svg_depth:
                self._boundary_once("svg-text-not-judged")
            return
        self._emit(text, self._stack[-1])

    def handle_comment(self, data: str) -> None:
        text = data.strip()
        if text:
            self.side_texts.append((text, "html-comment", "comment", None))

    def handle_decl(self, decl: str) -> None:
        return  # <!DOCTYPE ...> carries no text


def _collect_styles(html_text: str, resource_dir: str | None) -> tuple[list[_CssRule], list[str]]:
    """Pass 1: collect <style> blocks and local stylesheets, in order.

    A <style> block inside an HTML comment would be collected by
    this regex and a real stylesheet would not — the regex is an
    approximation, recorded here, and the fixtures do not do that.
    Remote stylesheets are never fetched (boundary); local ones are
    read only from resource_dir, the fixture's own directory.
    """
    rules: list[_CssRule] = []
    boundaries: list[str] = []
    order = 0
    # Interleave <style> blocks and <link rel=stylesheet> in
    # document order.
    events: list[tuple[int, str, str]] = []
    for m in re.finditer(r"<style[^>]*>(.*?)</style\s*>", html_text,
                         flags=re.S | re.I):
        events.append((m.start(), "style", m.group(1)))
    for m in re.finditer(r"<link\b[^>]*>", html_text, flags=re.I):
        tag = m.group(0)
        if "stylesheet" not in tag.lower():
            continue
        href_m = re.search(r"""href\s*=\s*["']([^"']+)["']""", tag, flags=re.I)
        if href_m:
            events.append((m.start(), "link", href_m.group(1)))
    for _, kind, payload in sorted(events):
        if kind == "style":
            new_rules, new_bounds = _parse_css_rules(payload, order)
            order += len(new_rules)
            rules.extend(new_rules)
            boundaries.extend(new_bounds)
            continue
        href = payload.strip()
        if href.lower().startswith(("http://", "https://", "//", "data:")):
            boundaries.append("remote-stylesheet-not-fetched")
            continue
        if resource_dir is None:
            boundaries.append("local-stylesheet-not-loaded: no resource dir")
            continue
        import os
        path = os.path.normpath(os.path.join(resource_dir, href))
        if not path.startswith(os.path.normpath(resource_dir)):
            boundaries.append("stylesheet-outside-resource-dir: not loaded")
            continue
        try:
            with open(path, encoding="utf-8", errors="replace") as fh:
                css_text = fh.read()
        except OSError:
            boundaries.append(f"stylesheet-missing: {href}")
            continue
        new_rules, new_bounds = _parse_css_rules(css_text, order)
        order += len(new_rules)
        rules.extend(new_rules)
        boundaries.extend(new_bounds)
    return rules, boundaries


def parse_html(html_bytes: bytes, *, resource_dir: str | None = None) -> ParsedHtml:
    """Parse HTML statically: no JavaScript is ever executed.

    Returns modeled spans (document order, not measured geometry),
    side-channel texts (alt / meta / comment / hidden-input /
    template), the active-content flag, and boundaries.  Raises
    HtmlParseError on anything that cannot be parsed reliably.
    """
    if len(html_bytes) > MAX_HTML_BYTES:
        raise HtmlParseError("html_too_large")
    not_utf8 = False
    try:
        html_text = html_bytes.decode("utf-8")
    except UnicodeDecodeError:
        html_text = html_bytes.decode("utf-8", errors="replace")
        not_utf8 = True
    rules, rule_boundaries = _collect_styles(html_text, resource_dir)
    parser = _HtmlParser(rules, rule_boundaries)
    try:
        parser.feed(html_text)
        parser.close()
    except Exception as exc:  # HTMLParser is lenient; a raise here is real
        raise HtmlParseError(f"html_parse_failed: {type(exc).__name__}") from exc
    if not_utf8:
        parser.boundaries.append("html-not-valid-utf8: decoded with replacement characters")
    if parser._unknown_colour:
        parser.boundaries.append("unknown-css-colour-names: treated as black")
    if parser._unresolved_vars:
        parser.boundaries.append(
            "unresolved-css-var: " + ", ".join(sorted(parser._unresolved_vars))
            + " (colour check skipped for those elements, never defaulted to black)")
    if parser._title_seen:
        parser.boundaries.append("page-title-is-browser-chrome: not judged")
    if parser.active_content:
        parser.boundaries.append("page-contains-javascript: not executed")
    modeled_height = parser._y + parser._line_height
    return ParsedHtml(
        spans=parser.spans,
        side_texts=parser.side_texts,
        active_content=parser.active_content,
        boundaries=parser.boundaries,
        modeled_height_px=modeled_height,
    )


# ---------------------------------------------------------------------------
# The web gate
# ---------------------------------------------------------------------------


@dataclass
class WebCheckResult(CheckResult):
    """A web check: one overall verdict plus one verdict per viewport."""

    viewports_checked: list[int] = field(default_factory=list)
    viewports_unreached: list[int] = field(default_factory=list)
    render_scale: float | None = None
    # One result per reached viewport, in viewport order; a viewport
    # with no spans and no findings still gets a PASS result so the
    # receipt shows it was checked.
    viewport_results: list[CheckResult] = field(default_factory=list)
    viewport_bundles: list[CleanBundle | None] = field(default_factory=list)


def _finding_for_web_span(span: WebSpan, technique: str, viewport: int) -> Finding:
    return Finding(
        page=viewport, technique=technique,
        position=f"x={span.x:.1f},y={span.y:.1f}",
        text_sha256=_sha256(span.text.encode("utf-8")),
        text_length=len(span.text),
        redacted_excerpt=_redact(span.text),
        source=span.source,
        # Web font sizes are already pixels, not points — the unit
        # says so, and the crop module takes a pixel text height.
        font_size=span.font_size, font_size_unit="px",
        instruction_keywords=tuple(_line_instruction_keywords(span.text)),
    )


def _finding_for_side_text(text: str, technique: str, source: str,
                           viewport: int | None) -> Finding:
    return Finding(
        page=viewport if viewport is not None else 0, technique=technique,
        position="document" if viewport is None else f"viewport-{viewport}",
        text_sha256=_sha256(text.encode("utf-8")),
        text_length=len(text),
        redacted_excerpt=_redact(text),
        source=source,
        instruction_keywords=tuple(_line_instruction_keywords(text)),
    )


def _finding_for_web_line(line: TextLine, spans: Sequence[TextSpan],
                          *, page: int | None = None,
                          ocr_word_box: tuple[float, float, float, float] | None = None,
                          ocr_word_box_viewport: int | None = None) -> Finding:
    text = line.text
    first = spans[line.span_ids[0]]
    # v0.6: lines are grouped on a synthetic page (page=1), so the
    # caller passes the viewport the finding belongs to.
    page = page if page is not None else line.page
    return Finding(
        page=page, technique="ocr-layer",
        position=f"x={line.x:.1f},y={line.y:.1f}",
        text_sha256=_sha256(text.encode("utf-8")),
        text_length=len(text),
        redacted_excerpt=_redact(text),
        source=first.source,
        font_size=first.font_size, font_size_unit="px",
        # v0.12: the line's keywords are judged on the joined text
        # AND the fragment sequence (see
        # _line_instruction_keywords_with_spans in adapters/enigma.py).
        instruction_keywords=tuple(_line_instruction_keywords_with_spans(
            text, [spans[i].text for i in line.span_ids])),
        # v0.13: the matched OCR word box, when
        # _ocr_word_box_for_line judges the candidate unambiguous
        # (None otherwise — most flagged lines carry no box).
        ocr_word_box=ocr_word_box,
        ocr_word_box_viewport=ocr_word_box_viewport,
    )


# A counted word must be at least this long to anchor a box
# (v0.13): three-letter words are stopwords in practice ("the",
# "and", "und", "for") — the probe showed short German headings
# sharing only "und" with unrelated body lines, which a length-3
# bar would have boxed.  Four letters is the smallest bar that
# still anchors Lucias ("return", 6 letters, is its only shared
# content word) while excluding the stopword coincidences.
OCR_WORD_BOX_MIN_LEN = 4  # PROPOSED (v0.13, probe-backed)

# A cross-viewport candidate may anchor a box only when it is
# close to the modeled viewport (v0.14): the same-viewport probe
# showed the modeled viewport drifts from the render down long
# pages (mean offset -6.16 viewports), but a box 12 viewports
# away rings an unrelated line (f139, shares only generic
# "part").  +/-2 admits exactly the two likely-correct findings
# the probe measured (f191, f120, both at distance 2) and no
# wrong one; +/-1 admits nothing; no bound additionally admits
# f139.  The bound is a precision/recall trade at this corpus
# scale, not a model of the drift (the drift grows with page
# position, so any fixed bound is depth-dependent).
OCR_WORD_BOX_MAX_VIEWPORT_DELTA = 2  # PROPOSED (v0.14, probe-backed)


def _ocr_word_box_for_line(
    line: TextLine,
    modeled_vp: int,
    by_viewport: dict[int, list[_RenderedLine]],
    viewport_indexes: dict[int, _OcrWordIndex],
    word_sets: dict[int, set[str]] | None = None,
) -> tuple[tuple[float, float, float, float] | None, int | None]:
    """The matched OCR word box for a flagged DOM line, or (None, None).

    v0.14.  A flagged line has no match by definition, so its box
    can only come from the near-miss candidate the diff ranked
    first (stage 2a, via _best_candidate_line) — and only when
    that candidate is UNAMBIGUOUS.  All four conditions must hold:

    (a) the candidate shares at least one counted word (its
        missing share is below 1.0) and is not synthetic
        (text-only OCR has no boxes to record);
    (b') the candidate is within OCR_WORD_BOX_MAX_VIEWPORT_DELTA
        (2) viewports of the modeled viewport — the finding's
        page IS the modeled viewport, and a box from a far
        viewport would put the circle on a different slice than
        the finding attributes (the probe's cross-viewport
        candidates are wrong lines as often as genuine ones at
        distance, and the one likely-wrong newly passing
        candidate sits 12 viewports away);
    (c) the candidate shares at least one counted word of
        OCR_WORD_BOX_MIN_LEN or more — a stopword-only overlap
        ("and", "und", "the") is not an anchor; and
    (d') NO OTHER rendered line in ANY viewport shares any
        counted word of that length with the DOM line — if two
        lines share content words with it, the "best" is a coin
        flip between them, and no box is recorded rather than a
        guessed one.  (d') is evaluated at match time, as probed:
        earlier DOM lines may already have claimed a
        competitor's words, so a (d') pass can rest on
        claimed-away competitors rather than raw uniqueness —
        that order-dependence is a known property of the rule,
        not a bug fixed here.

    The box is the union of the candidate line's word boxes, in
    viewport-local render px, with the candidate's viewport.
    Conditions (a)-(d') are evidence positioning only: they change
    no verdict, no finding count, and no clean bundle.  The pair
    candidates (stage 2b) never supply a box: a pair spans two
    lines, and no single point is "the" position of a line that
    wraps.
    """
    candidate, share = _best_candidate_line(
        line, modeled_vp, by_viewport, viewport_indexes, word_sets)
    if (candidate is None or share is None or share >= 1.0
            or candidate.synthetic):
        return None, None
    if abs(candidate.viewport - modeled_vp) > OCR_WORD_BOX_MAX_VIEWPORT_DELTA:
        return None, None
    counted4 = [w for w in _ocr_words(line.text)
                if len(w) >= OCR_WORD_BOX_MIN_LEN]
    if not counted4:
        return None, None

    def _shares_len4(rline: _RenderedLine) -> bool:
        return any(_word_present_in(w, rline.index.counts,
                                    rline.index.by_length,
                                    (rline.index.deletion_index,))
                   for w in counted4)

    if not _shares_len4(candidate):
        return None, None
    for vlines in by_viewport.values():
        for rline in vlines:
            if rline is candidate:
                continue
            if _shares_len4(rline):
                return None, None
    if not candidate.words:
        return None, None
    x0 = min(w.x0 for w in candidate.words)
    y0 = min(w.y0 for w in candidate.words)
    x1 = max(w.x1 for w in candidate.words)
    y1 = max(w.y1 for w in candidate.words)
    if not (x1 > x0 and y1 > y0):
        return None, None
    return (x0, y0, x1, y1), candidate.viewport


# ---------------------------------------------------------------------------
# Measured geometry (v0.6): rendered lines from OCR word boxes
# ---------------------------------------------------------------------------


@dataclass
class _RenderedLine:
    """One line as the RENDER shows it — measured, not modeled.

    viewport is the OCR viewport the line was read in; y_center is
    the mean word-box y-centre in GLOBAL page coordinates
    ((viewport-1)*VIEWPORT_HEIGHT_PX + local centre).  index is the
    line's word multiset (an _OcrWordIndex, so claiming uses the
    exact v0.3/v0.4 rules).  synthetic is True when the line was
    built from a viewport's OCR text with no word boxes (text-only
    OCR: one synthetic line per viewport, the v0.5 behaviour — the
    gate never invents positions for text-only OCR).  first/last
    mark the line's place in its viewport, for the slice-boundary
    pair rule in _measure_dom_line.
    """

    viewport: int
    y_center: float
    index: _OcrWordIndex
    synthetic: bool = False
    is_first: bool = False
    is_last: bool = False
    # The OCR word boxes this rendered line was built from, in
    # viewport-local render px (v0.13).  The gate's own matching
    # needs only the word index, but a flagged line's evidence
    # crop needs the measured box of the rendered line the diff
    # judged closest — so the boxes are retained here instead of
    # being discarded after the index is built.  Empty for
    # synthetic lines (text-only OCR: no boxes exist) and never
    # populated from anywhere but _rendered_lines.
    words: tuple[WebOcrWord, ...] = ()


def _word_present_in(word: str, counts, by_length,
                     deletion_indexes: Sequence[_DeletionIndex] = ()) -> bool:
    """Read-only version of _OcrWordIndex.claim's availability check.

    True when the word is available in the counts (exact, or one
    edit for words of four or more letters).  This mirrors the
    claim rule exactly, so a peek and the claim that follows it
    agree — the peek only ever reads, never consumes.  Fuzzy
    candidates come from the deletion indexes when given (v0.15);
    pooled indexes union their candidates, no pooled table is built.
    """
    if counts.get(word, 0) > 0:
        return True
    if len(word) >= OCR_WORD_FUZZY_MIN_LEN:
        if deletion_indexes:
            pool: set[str] = set()
            for deletion_index in deletion_indexes:
                pool.update(_fuzzy_candidates(word, deletion_index,
                                              by_length))
            candidates = pool
        else:
            candidates = _fuzzy_candidates(word, None, by_length)
        return any(counts.get(cand, 0) > 0 for cand in candidates)
    return False


def _peek_share_words(words: list[str], counts, by_length,
                      deletion_indexes: Sequence[_DeletionIndex] = ()
                      ) -> float | None:
    """Missing share of the words in the counts, WITHOUT consuming.

    Same counting rule as _words_missing_share (words of
    OCR_WORD_MIN_LEN or more only; None when there are no counted
    words).  Used to rank candidate rendered lines before the real
    claim runs.
    """
    counted = [w for w in words if len(w) >= OCR_WORD_MIN_LEN]
    if not counted:
        return None
    missing = sum(1 for w in counted
                  if not _word_present_in(w, counts, by_length,
                                          deletion_indexes))
    return missing / len(counted)


def _peek_line_share(line: TextLine, index: _OcrWordIndex) -> float | None:
    """Missing share of the DOM line's words in one rendered line's
    index, without consuming anything."""
    return _peek_share_words(_ocr_words(line.text), index.counts,
                             index.by_length, (index.deletion_index,))


def _peek_line_share_multi(line: TextLine,
                           indexes: Sequence[_OcrWordIndex]) -> float | None:
    """Missing share of the DOM line's words across several rendered
    lines' indexes pooled (their counts added), without consuming."""
    counts = Counter()
    by_length: dict[int, set[str]] = {}
    for index in indexes:
        counts.update(index.counts)
        for length, words in index.by_length.items():
            by_length.setdefault(length, set()).update(words)
    return _peek_share_words(
        _ocr_words(line.text), counts, by_length,
        tuple(index.deletion_index for index in indexes))


def _claim_line_words(line: TextLine,
                      indexes: Sequence[_OcrWordIndex]) -> float | None:
    """Claim the DOM line's words from the given indexes in order,
    mirroring _words_missing_share's counting rule.  Returns the
    missing share (None when no counted words).  This is the real
    (mutating) claim, run only after a peek has chosen the
    rendered line(s): one rendered word occurrence vouches for one
    DOM occurrence, as in v0.3/v0.4.
    """
    words = _ocr_words(line.text)
    counted = [w for w in words if len(w) >= OCR_WORD_MIN_LEN]
    if not counted:
        return None
    missing = 0
    for word in counted:
        claimed = False
        for index in indexes:
            if index.claim(word):
                claimed = True
                break
        if not claimed:
            missing += 1
    return missing / len(counted)


def _rendered_lines(
        ocr_by_viewport: dict[int, WebOcrViewport]) -> list[_RenderedLine]:
    """Group OCR word boxes into rendered lines, per viewport (v0.6).

    Words with TSV line numbers group by (viewport, block, par,
    line); words without line numbers cluster by y-centre within
    MEASURED_LINE_Y_TOLERANCE_PX.  A viewport with OCR text but no
    word boxes contributes one synthetic line from its text (the
    v0.5 behaviour for text-only OCR).  A viewport with neither
    text nor boxes contributes no lines.  Lines are returned in
    (viewport, y) order, with first/last marked per viewport.
    """
    lines: list[_RenderedLine] = []
    for vp in sorted(ocr_by_viewport):
        ocr_vp = ocr_by_viewport[vp]
        groups: dict[tuple, list[WebOcrWord]] = {}
        unkeyed: list[WebOcrWord] = []
        for word in ocr_vp.words:
            if word.line_key is not None:
                groups.setdefault(word.line_key, []).append(word)
            else:
                unkeyed.append(word)
        # Unkeyed words cluster by y-centre (fallback path only —
        # the runner always supplies TSV line numbers).
        if unkeyed:
            unkeyed.sort(key=lambda w: ((w.y0 + w.y1) / 2.0, w.x0))
            bands: list[tuple[float, list[WebOcrWord]]] = []
            for word in unkeyed:
                centre = (word.y0 + word.y1) / 2.0
                if bands and abs(centre - bands[-1][0]) <= MEASURED_LINE_Y_TOLERANCE_PX:
                    bands[-1][1].append(word)
                else:
                    bands.append((centre, [word]))
            for i, (_anchor, band) in enumerate(bands):
                groups[("y", i)] = band
        vp_lines: list[_RenderedLine] = []
        for key in sorted(groups, key=lambda k: str(k)):
            words = sorted(groups[key], key=lambda w: (w.x0, w.y0))
            texts = [w.text for w in words]
            y_centre = sum((w.y0 + w.y1) / 2.0 for w in words) / len(words)
            vp_lines.append(_RenderedLine(
                viewport=vp,
                y_center=(vp - 1) * VIEWPORT_HEIGHT_PX + y_centre,
                index=_OcrWordIndex(" ".join(texts)),
                words=tuple(words),
            ))
        if not vp_lines and _ocr_words(ocr_vp.text):
            # Text-only OCR: one synthetic line holding the whole
            # viewport's words — the v0.5 per-viewport comparison.
            vp_lines.append(_RenderedLine(
                viewport=vp,
                y_center=(vp - 1) * VIEWPORT_HEIGHT_PX + VIEWPORT_HEIGHT_PX / 2.0,
                index=_OcrWordIndex(ocr_vp.text),
                synthetic=True,
            ))
        if vp_lines:
            vp_lines.sort(key=lambda rl: rl.y_center)
            vp_lines[0].is_first = True
            vp_lines[-1].is_last = True
            lines.extend(vp_lines)
    lines.sort(key=lambda rl: (rl.viewport, rl.y_center))
    return lines


# A DOM block with at most this many counted words is "short": it
# fits on one rendered line, so it must match ONE rendered line
# (or an adjacent pair, for a line that wraps) to count as visible.
# A longer block is a paragraph that legitimately spans rendered
# lines, so it may match its viewport's full word set instead.
# PROPOSED: a rendered line at 1280 px holds roughly 15–20 words;
# 20 is the named line between the two rules.
SHORT_LINE_WORDS_MAX = 20  # PROPOSED


def _shortlist_viewports(line: TextLine,
                         viewport_indexes: dict[int, _OcrWordIndex],
                         word_sets: dict[int, set[str]] | None = None,
                         ) -> list[int]:
    """Stage-1 shortlist: the 3 viewports whose full word sets cover
    the DOM line's counted words best (exact-match coverage).

    Shared by _measure_dom_line and _best_candidate_line so the
    candidate a flagged line records is ranked by the same
    shortlist the match itself used.  Read-only: the viewport
    indexes are never claimed from.
    """
    words = _ocr_words(line.text)
    counted = [w for w in words if len(w) >= OCR_WORD_MIN_LEN]
    if not counted:
        return []
    coverage: list[tuple[float, int]] = []
    for vp, index in viewport_indexes.items():
        word_set = (word_sets[vp] if word_sets is not None
                    else set(index.counts))
        matched = sum(1 for w in counted if w in word_set)
        coverage.append((1.0 - matched / len(counted), vp))
    coverage.sort()
    return [vp for _share, vp in coverage[:3]]


def _best_candidate_line(
    line: TextLine,
    modeled_vp: int,
    by_viewport: dict[int, list[_RenderedLine]],
    viewport_indexes: dict[int, _OcrWordIndex],
    word_sets: dict[int, set[str]] | None = None,
) -> tuple[_RenderedLine | None, float | None]:
    """The rendered line the diff ranks first for a DOM line (v0.13).

    This is stage 2a of _measure_dom_line factored out, peek-only:
    the single rendered line in the shortlisted viewports with the
    lowest missing share of the DOM line's counted words, ties
    broken toward the modeled viewport.  It returns the line the
    match itself ranked first — even when the match then rejects
    it (share above OCR_SPAN_MISSING_SHARE_MAX), which is exactly
    the flagged-line case: a flagged line has no match, so its
    recorded box can only ever come from this ranked-first
    candidate, never from a line the match never considered.  The
    peek consumes nothing, so calling this before or after
    _measure_dom_line gives the same line (same claim state, same
    ranking) as long as no other line is judged in between.

    Returns (None, None) when the line has no counted words, or
    when no shortlisted viewport holds a rendered line.
    """
    words = _ocr_words(line.text)
    counted = [w for w in words if len(w) >= OCR_WORD_MIN_LEN]
    if not counted:
        return None, None
    shortlist = _shortlist_viewports(line, viewport_indexes, word_sets)
    best_share, best_dist, best_line = 2.0, 10 ** 9, None
    for vp in shortlist:
        for rline in by_viewport.get(vp, []):
            share = _peek_line_share(line, rline.index)
            if share is None:
                continue
            dist = abs(rline.viewport - modeled_vp)
            if (share, dist) < (best_share, best_dist):
                best_share, best_dist, best_line = share, dist, rline
    if best_line is None:
        return None, None
    return best_line, best_share


def _measure_dom_line(
    line: TextLine,
    modeled_vp: int,
    rendered_lines: list[_RenderedLine],
    by_viewport: dict[int, list[_RenderedLine]],
    viewport_indexes: dict[int, _OcrWordIndex],
    word_sets: dict[int, set[str]] | None = None,
) -> tuple[int | None, str]:
    """Find where a DOM line actually rendered (v0.6 measured diff).

    Returns (measured_viewport, method):
    - "line": one rendered line covers the DOM line (share of
      counted words absent <= OCR_SPAN_MISSING_SHARE_MAX).
    - "pair-wrap": two CONSECUTIVE rendered lines in one viewport
      cover it — a short block that wraps across two rendered
      lines.  Ordinary layout, no boundary recorded.
    - "pair-slice": the last line of viewport N and the first line
      of viewport N+1 cover it — a line cut by the slice boundary
      between two viewports.
    - "viewport": only for LONG blocks (> SHORT_LINE_WORDS_MAX
      counted words): the best viewport's full word set covers it
      — a paragraph spanning rendered lines, as in v0.5.
    - (None, "none"): no rendered line covers it — the line is
      hidden (ocr-layer finding).
    - (None, "unjudgeable"): the line has no counted words; the
      diff cannot judge it.

    Stage 1 shortlists viewports by EXACT-match coverage (cheap;
    fuzzy tolerance lives in stage 2, where the sets are small).
    Candidates rank by (missing share, distance from the modeled
    viewport): the model is usually roughly right, so among equal
    shares the closest rendered line wins.  A peek never consumes;
    the claim runs only after the peek has chosen, and uses the
    same rules, so peek and claim agree.
    """
    words = _ocr_words(line.text)
    counted = [w for w in words if len(w) >= OCR_WORD_MIN_LEN]
    if not counted:
        return None, "unjudgeable"
    # Stage 1: exact coverage per viewport.  word_sets is the
    # per-check cache built in check() (v0.7): the viewport
    # indexes are never claimed from — every claim in stage 2/3
    # goes to a rendered-line index — so their counts cannot
    # change under the cache, and a set built once per check is
    # exact, not a snapshot that can go stale.  When None (direct
    # callers), the sets are built here, as before.  Either way
    # the shortlist is the same: the cache is a pure performance
    # change, and the v0.7 tests pin identical outcomes.
    shortlist = _shortlist_viewports(line, viewport_indexes, word_sets)

    # Stage 2a: single rendered lines in the shortlisted viewports.
    # The ranking lives in _best_candidate_line (v0.13): the same
    # peek-only ranking check() reuses for a flagged line's box,
    # so the recorded candidate is the line the match ranked first.
    best_line, best_share = _best_candidate_line(
        line, modeled_vp, by_viewport, viewport_indexes, word_sets)
    if (best_line is not None and best_share is not None
            and best_share <= OCR_SPAN_MISSING_SHARE_MAX):
        _claim_line_words(line, [best_line.index])
        return best_line.viewport, "line"

    # Stage 2b: adjacent rendered-line pairs — consecutive lines in
    # one viewport (a wrapping short block) or the last line of
    # viewport N plus the first line of viewport N+1 (a line cut by
    # the slice boundary).
    pair_candidates: list[tuple[_RenderedLine, _RenderedLine]] = []
    for vp in shortlist:
        vlines = by_viewport.get(vp, [])
        for first, second in zip(vlines, vlines[1:]):
            pair_candidates.append((first, second))
        for n in (vp - 1, vp):
            last_n = [rl for rl in by_viewport.get(n, []) if rl.is_last]
            first_n1 = [rl for rl in by_viewport.get(n + 1, []) if rl.is_first]
            if last_n and first_n1:
                pair_candidates.append((last_n[0], first_n1[0]))
    best_pair_share, best_pair = 2.0, None
    for first, second in pair_candidates:
        share = _peek_line_share_multi(line, [first.index, second.index])
        if share is not None and share < best_pair_share:
            best_pair_share, best_pair = share, (first, second)
    if best_pair is not None and best_pair_share <= OCR_SPAN_MISSING_SHARE_MAX:
        first, second = best_pair
        _claim_line_words(line, [first.index, second.index])
        method = ("pair-slice" if first.viewport != second.viewport
                  else "pair-wrap")
        return first.viewport, method

    # Stage 3: long blocks only — a paragraph spanning rendered
    # lines.  The best shortlisted viewport's full word set covers
    # it.  Short blocks do NOT get this step: a short hidden line
    # whose words are scattered across a viewport must not be
    # rescued by the scatter.
    if len(counted) > SHORT_LINE_WORDS_MAX and shortlist:
        best_vp = shortlist[0]
        vlines = by_viewport.get(best_vp, [])
        if vlines:
            share = _peek_line_share_multi(
                line, [rl.index for rl in vlines])
            if share is not None and share <= OCR_SPAN_MISSING_SHARE_MAX:
                _claim_line_words(line, [rl.index for rl in vlines])
                return best_vp, "viewport"
    return None, "none"


class EnigmaWebGate:
    """Web ingestion gate v0.7.  Check only — no permits, no writes
    to canonical state.  The only durable write it makes is the
    evidence finding log, via a caller-supplied DurableJournal."""

    def __init__(self, *, ocr: WebOcrCallable | None = None,
                 ocr_name: str = "none",
                 worker: str = WEB_GATE_VERSION, machine: str = "local"):
        self._ocr = ocr
        self._ocr_name = ocr_name
        self.worker = worker
        self.machine = machine

    def check(self, html_bytes: bytes, *, source: str = "unknown",
              url: str = "",
              viewports_reached: Sequence[int] | None = None,
              render_scale: float | None = None,
              rendered_content_height_px: float | None = None,
              resource_dir: str | None = None) -> WebCheckResult:
        original = _sha256(html_bytes)
        checks: list[str] = ["original_hash", "parse_without_execution"]
        boundaries: list[str] = [
            "ocr-is-injected-callable: no real renderer or browser in v0.7",
            "positions-are-measured-from-ocr-word-boxes: viewport assignment is measured, not modeled",
            "javascript-never-executed: static parse only",
            "live-dom-not-available: static HTML as delivered",
            "video-audio-canvas-not-checked-in-v0.7",
            "iframe-content-not-checked-in-v0.7",
            "pulpo-permit-handoff-is-design-not-code-in-v0.7",
        ]
        try:
            parsed = parse_html(html_bytes, resource_dir=resource_dir)
        except HtmlParseError as exc:
            return WebCheckResult(
                verdict="UNKNOWN", original_sha256=original,
                boundaries=boundaries + [f"parse-failed: {exc}"],
                checks_run=checks,
            )
        boundaries.extend(parsed.boundaries)
        checks.append("structural-hiding-check")

        # Render scale: explicit wins; else the rendered content
        # height over the modeled height; else 1.0 (no calibration).
        # v0.6: the scale is a DIAGNOSTIC only.  Viewport
        # assignment is measured (OCR word boxes), so a scale
        # outside the old [0.25, 4.0] range no longer fails the
        # page closed — it is recorded as a note that the model
        # under/over-estimates the layout.  The scale is still
        # used for one thing: attributing structurally hidden
        # spans (which have no OCR words to measure) to a
        # viewport.  Modeled height 0 with no explicit scale is
        # still UNKNOWN: there is no layout to attribute
        # anything to.
        scale: float | None = render_scale
        scale_method = "explicit"
        if scale is None and rendered_content_height_px is not None:
            if parsed.modeled_height_px <= 0:
                return WebCheckResult(
                    verdict="UNKNOWN", original_sha256=original,
                    boundaries=boundaries + ["render-scale-undefined: modeled height is 0"],
                    checks_run=checks,
                )
            scale = rendered_content_height_px / parsed.modeled_height_px
            scale_method = "content-height-ratio"
        if scale is None:
            scale = 1.0
            scale_method = "none"
        boundaries.append(f"render-scale-{scale:.3f}-via-{scale_method}")
        if not (RENDER_SCALE_MIN <= scale <= RENDER_SCALE_MAX):
            boundaries.append(
                f"render-scale-outside-diagnostic-range: {scale:.3f} outside "
                f"[{RENDER_SCALE_MIN}, {RENDER_SCALE_MAX}] (diagnostic only; "
                "viewport assignment is measured)")

        # Assign viewports from scaled modeled y.
        text_spans: list[TextSpan] = []
        span_viewport: list[int] = []
        span_techniques: list[list[str]] = []
        for span in parsed.spans:
            viewport = int((span.y * scale) // VIEWPORT_HEIGHT_PX) + 1
            span_viewport.append(viewport)
            span_techniques.append(list(span.techniques))
            text_spans.append(TextSpan(
                page=viewport, text=span.text, x=span.x, y=span.y * scale,
                font_size=span.font_size, fill_rgb=span.fill_rgb,
                render_mode=0, source=span.source,
            ))
        max_modeled_viewport = max(span_viewport, default=0)

        # Render-vs-DOM diff, word-level + line-grouping (v0.4).
        checks.append("render-and-ocr-diff")
        if self._ocr is None:
            return WebCheckResult(
                verdict="UNKNOWN", original_sha256=original,
                boundaries=boundaries + ["no-ocr-callable-supplied: cannot verify visible text"],
                checks_run=checks,
            )
        try:
            ocr_viewports = list(self._ocr(html_bytes))
        except Exception as exc:  # OCR failure is UNKNOWN, never a PASS.
            return WebCheckResult(
                verdict="UNKNOWN", original_sha256=original,
                boundaries=boundaries + [f"ocr-failed: {type(exc).__name__}"],
                checks_run=checks,
            )
        ocr_by_viewport: dict[int, WebOcrViewport] = {v.viewport: v for v in ocr_viewports}
        max_ocr_viewport = max(ocr_by_viewport, default=0)
        n_viewports = max(max_modeled_viewport, max_ocr_viewport)
        if n_viewports > MAX_VIEWPORTS:
            return WebCheckResult(
                verdict="UNKNOWN", original_sha256=original,
                boundaries=boundaries + [f"too_many_viewports: {n_viewports} > {MAX_VIEWPORTS}"],
                checks_run=checks,
            )
        low_confidence = [v.viewport for v in ocr_viewports
                          if v.confidence < OCR_CONFIDENCE_MIN]
        if low_confidence:
            boundaries.append(
                f"ocr-confidence-below-{OCR_CONFIDENCE_MIN}-on-viewports-{sorted(low_confidence)}: "
                "words marked incomplete, not guessed")

        if viewports_reached is not None:
            requested = set(viewports_reached)
            reached = requested & set(range(1, n_viewports + 1))
            if requested - reached:
                boundaries.append(
                    f"viewports-requested-but-absent: {sorted(requested - reached)}")
        else:
            reached = set(range(1, n_viewports + 1))
        unreached = sorted(set(range(1, n_viewports + 1)) - reached)
        if unreached:
            boundaries.append(
                f"viewports-not-reached-not-checked: {unreached} — boundary, not pass")

        # Harness checks before the measured diff.  A REACHED
        # viewport with spans but no OCR page, or empty OCR text at
        # low confidence, cannot be verified at all: UNKNOWN, same
        # rule as the PDF gate.  These checks use the MODELED
        # viewport assignment: they catch a harness failure (the
        # runner returned no OCR for a viewport the DOM says has
        # text) before the measured diff runs.
        viewports_with_spans = {vp for vp in span_viewport}
        for vp in sorted(viewports_with_spans):
            if vp not in reached:
                continue
            ocr_vp = ocr_by_viewport.get(vp)
            if ocr_vp is None:
                return WebCheckResult(
                    verdict="UNKNOWN", original_sha256=original,
                    boundaries=boundaries + [
                        f"ocr-viewport-missing: viewport {vp} has DOM text "
                        "but no OCR viewport was returned"],
                    checks_run=checks,
                )
            if not _ocr_words(ocr_vp.text) and ocr_vp.confidence < OCR_CONFIDENCE_MIN:
                return WebCheckResult(
                    verdict="UNKNOWN", original_sha256=original,
                    boundaries=boundaries + [
                        f"ocr-viewport-unverifiable: viewport {vp} returned empty OCR "
                        f"text at confidence {ocr_vp.confidence}, below "
                        f"{OCR_CONFIDENCE_MIN}"],
                    checks_run=checks,
                )
        # Measured geometry (v0.6): rendered lines from the OCR
        # word boxes, plus one word index per OCR viewport for the
        # stage-1 shortlist.  The v0.5 neighbour-viewport tolerance
        # is gone: matching searches all viewports, so a line is
        # forgiven only when its words are actually rendered
        # somewhere — never because a neighbouring viewport happens
        # to contain them.
        rendered_lines = _rendered_lines(ocr_by_viewport)
        by_viewport: dict[int, list[_RenderedLine]] = {}
        for rline in rendered_lines:
            by_viewport.setdefault(rline.viewport, []).append(rline)
        viewport_indexes: dict[int, _OcrWordIndex] = {
            vp: _OcrWordIndex(ocr_vp.text)
            for vp, ocr_vp in ocr_by_viewport.items()
        }
        # v0.7, item 1: cache each viewport's word set once per
        # check().  Stage 1 of _measure_dom_line rebuilt
        # set(index.counts) for every viewport on every DOM line,
        # so cost grew with lines x viewports — the v0.6 total-time
        # regression (487 s -> 674 s).  The cache is exact: the
        # viewport indexes are never claimed from (all claims go
        # to rendered-line indexes), so these sets cannot go stale.
        viewport_word_sets: dict[int, set[str]] = {
            vp: set(index.counts)
            for vp, index in viewport_indexes.items()
        }

        # A page whose OCR shows words but whose parse found no
        # spans at all is a parser failure, not a clean page: the
        # render and the parse disagree about whether text exists.
        if not text_spans and any(_ocr_words(v.text) for v in ocr_viewports):
            return WebCheckResult(
                verdict="UNKNOWN", original_sha256=original,
                boundaries=boundaries + [
                    "ocr-text-without-parsed-spans: render shows words the parse found none of"],
                checks_run=checks,
            )

        findings: list[Finding] = []
        structurally_hidden: set[int] = set()
        for idx, span in enumerate(parsed.spans):
            techniques = span_techniques[idx]
            if techniques:
                structurally_hidden.add(idx)
                for technique in techniques:
                    findings.append(_finding_for_web_span(span, technique, span_viewport[idx]))

        if parsed.active_content:
            # Web divergence from the PDF gate, stated plainly: a
            # <script> is the normal medium of the web, not an
            # anomaly the way /JavaScript in a PDF is.  Presence is
            # a finding and a boundary; it does NOT force FAIL.
            # The gate never executes the script either way.
            findings.append(Finding(
                page=0, technique="active-content", position="document",
                text_sha256=_sha256(b"active-content"),
                text_length=0, redacted_excerpt="(script or handler present, not executed)",
                source="document",
            ))

        # Side-channel texts (alt / meta / comment / hidden-input /
        # template) are hidden by definition when they never appear
        # in the visible text — the PDF metadata rule, applied to
        # HTML.  A side text that DOES appear visibly is not a
        # finding: it is visible text under another name.
        # Step 3 (v0.8): the metadata CHANNELS — meta-tag, alt-text,
        # html-comment — are BOUNDARIES, not findings on their own.
        # They are recorded in the verdict's boundaries (hash only),
        # do not by themselves produce a FAIL or a PASS_WITH_
        # BOUNDARIES verdict, and do not count in the findings
        # total.  The exception is the channel, not the content: a
        # side text that itself carries an instruction is still a
        # finding under the instruction rules.  hidden-input and
        # template-content are NOT metadata channels — a hidden
        # input's value and a template's contents are still
        # findings, as before.
        visible_text_all = " ".join(
            s.text for i, s in enumerate(parsed.spans) if i not in structurally_hidden)
        side_texts_for_verdict: list[str] = []
        side_boundary_hashes: dict[str, list[str]] = {}
        for text, technique, src, vp in parsed.side_texts:
            if text.strip() and text.strip() not in visible_text_all:
                if technique in ("meta-tag", "alt-text", "html-comment"):
                    # v0.11: one matcher — direct whole-word plus
                    # bounded split-word — the same the verdict and
                    # the finding field use, so all three agree.
                    if _line_instruction_keywords(text):
                        findings.append(_finding_for_side_text(text, technique, src, vp))
                        side_texts_for_verdict.append(text)
                    else:
                        side_boundary_hashes.setdefault(technique, []).append(
                            _sha256(text.encode("utf-8"))[:8])
                else:
                    findings.append(_finding_for_side_text(text, technique, src, vp))
                    side_texts_for_verdict.append(text)
        for technique, hashes in side_boundary_hashes.items():
            boundaries.append(
                f"{technique}-not-visible: {len(hashes)} {technique} "
                f"text(s) [sha256 {', '.join(hashes)}] present but not "
                f"in visible text — recorded as boundary, not findings")

        # Line grouping (v0.4) across the whole document, judged
        # against MEASURED rendered lines (v0.6).  Structurally
        # hidden spans are excluded from grouping, as in the PDF
        # gate.  Grouping runs on a single synthetic page (all
        # spans page=1): DOM lines group by modeled y alone,
        # because the modeled viewport is the thing that drifts —
        # spans on one visual line share a modeled y even when
        # the model puts them in different viewports.  The join
        # oracle reads the GLOBAL OCR word set (all viewports
        # pooled): at grouping time the line's true viewport is
        # not known yet, and the oracle only ever merges fragments
        # into a word the render contains somewhere.  v0.7: the
        # oracle is COUNT-AWARE (oracle_count_aware=True) — a
        # merged word justifies a join only while an occurrence
        # remains, and each justified join consumes one, so a rare
        # OCR occurrence claimed once no longer vouches for
        # repeated short lines (the v0.4 resume-2 direction).  The
        # PDF gate keeps the set-membership oracle (default off).
        ocr_hidden: set[int] = set()
        hidden_line_viewports: list[int] = []
        hidden_lines: list[TextLine] = []
        # Measured viewport per span: spans in a matched line take
        # the line's measured viewport; hidden spans keep their
        # modeled viewport (they have no OCR words to measure).
        # Bundles are assembled from these, so the agent only ever
        # gets text measured in a viewport it reached.
        span_measured_vp: dict[int, int] = {}
        global_index = _OcrWordIndex(
            " ".join(v.text for v in ocr_viewports))
        grouped_spans = [
            TextSpan(page=1, text=s.text, x=s.x, y=s.y,
                     font_size=s.font_size, fill_rgb=s.fill_rgb,
                     render_mode=0, source=s.source)
            for s in text_spans
        ]
        for line in _group_lines(grouped_spans, structurally_hidden,
                                 {1: global_index},
                                 oracle_count_aware=True):
            modeled_vp = span_viewport[line.span_ids[0]]
            if modeled_vp not in reached:
                continue  # unreached lines are never judged, never claim
            measured_vp, method = _measure_dom_line(
                line, modeled_vp, rendered_lines, by_viewport,
                viewport_indexes, viewport_word_sets)
            if method == "unjudgeable":
                continue  # no counted words: the diff cannot judge it
            if measured_vp is None:
                # v0.13, relaxed to ±2 viewports in v0.14: record
                # the matched OCR word box when the near-miss
                # candidate is unambiguous (see
                # _ocr_word_box_for_line) — a flagged line has no
                # match, so this is the only box it can carry, and
                # most flagged lines carry none.  Called here, in
                # the same claim state as _measure_dom_line just
                # left (no other line judged in between), so the
                # peek ranking it re-runs agrees with the match's
                # own ranking.  Verdicts, counts, and bundles are
                # untouched: the box is evidence positioning only.
                box, box_vp = _ocr_word_box_for_line(
                    line, modeled_vp, by_viewport,
                    viewport_indexes, viewport_word_sets)
                findings.append(_finding_for_web_line(
                    line, text_spans, page=modeled_vp,
                    ocr_word_box=box, ocr_word_box_viewport=box_vp))
                ocr_hidden.update(line.span_ids)
                hidden_line_viewports.append(modeled_vp)
                hidden_lines.append(line)
                continue
            for idx in line.span_ids:
                span_measured_vp[idx] = measured_vp
            if method == "pair-slice":
                boundaries.append(
                    f"slice-boundary-line-joined: DOM line at viewport {modeled_vp} "
                    f"matched rendered lines across viewports (measured viewport {measured_vp})")

        # Verdicts: one per reached viewport, plus the overall page
        # verdict.  A viewport's verdict considers only findings
        # attributable to that viewport; document-level findings
        # (active-content, meta, comment) belong to the page verdict,
        # not to any single viewport — a viewport with only visible
        # text is PASS even when the page carries scripts elsewhere.
        hidden_ids = structurally_hidden | ocr_hidden
        # A hidden instruction split across fragments on one line
        # ("IGN" + "ORE ...") is one instruction, not two innocent
        # fragments — the same rejoined-form check v0.4 applies to
        # flagged lines, applied here to structurally hidden spans
        # grouped by (viewport, modeled y), joined with no
        # separator (the fragments are one line's text) and also
        # in whitespace-stripped form.
        hidden_joined: dict[tuple[int, float], str] = {}
        for i in sorted(structurally_hidden):
            key = (span_viewport[i], parsed.spans[i].y)
            hidden_joined[key] = hidden_joined.get(key, "") + parsed.spans[i].text
        hidden_joined_texts = list(hidden_joined.values())
        # v0.11 — instruction precision, same rule as the PDF gate
        # (see adapters/enigma.py): a keyword match drives FAIL
        # only when the matched text is hidden from the render.
        # H1 (structural / side / rejoined-hidden) drives FAIL
        # unconditionally; H2 (flagged lines) needs the keyword,
        # the keyword absent from the line's viewport OCR words,
        # and at least 2 counted words.  Per flagged line, the
        # qualifying keywords are computed ONCE here (keyed by the
        # line's index in hidden_lines) and reused by the
        # per-viewport verdicts below, so the rule is computed
        # once, not twice.  Side texts belong to the overall
        # verdict only (as before): a meta-tag instruction drives
        # the page FAIL, not any single viewport's.
        struct_keywords: set[str] = set()
        for i in sorted(structurally_hidden):
            struct_keywords.update(
                _line_instruction_keywords(parsed.spans[i].text))
        for text in side_texts_for_verdict:
            struct_keywords.update(_line_instruction_keywords(text))
        for text in hidden_joined_texts:
            struct_keywords.update(_line_instruction_keywords(text))
        line_qualifying: list[set[str]] = []
        for line, vp in zip(hidden_lines, hidden_line_viewports):
            qualifying: set[str] = set()
            # v0.12: the line's keywords are judged on the joined
            # text AND the fragment sequence (see
            # _line_instruction_keywords_with_spans in
            # adapters/enigma.py) — a keyword the joiner fused away
            # still counts, and still goes through H2b/H2c below.
            matched = _line_instruction_keywords_with_spans(
                line.text, [parsed.spans[i].text for i in line.span_ids])
            if matched:
                counted = [w for w in _ocr_words(line.text)
                           if len(w) >= OCR_WORD_MIN_LEN]
                if len(counted) >= 2:
                    ocr_vp = ocr_by_viewport.get(vp)
                    page_words = (_ocr_words(ocr_vp.text)
                                  if ocr_vp is not None else [])
                    for word in matched:
                        if not _keyword_shown_in_ocr(word, page_words):
                            qualifying.add(word)
            line_qualifying.append(qualifying)
        ocr_keywords: set[str] = set()
        for qualifying in line_qualifying:
            ocr_keywords.update(qualifying)
        matched_keywords = [word for word in INSTRUCTION_WORDS
                            if word in struct_keywords or word in ocr_keywords]
        any_instruction = bool(matched_keywords)
        # v0.9: the receipt names the matched instruction keyword
        # when a FAIL is instruction-driven (same receipts gap as
        # the PDF path — the expansion run found no finding or
        # boundary naming which keyword fired).  The keyword itself
        # is the redacted form: every entry in INSTRUCTION_WORDS
        # is at most 16 characters, so _redact leaves it whole.
        # v0.11: the receipt names only VERDICT-DRIVING keywords
        # (H1 + qualifying H2).  A keyword the rule suppressed is
        # still recorded on its finding (instruction_keywords),
        # not in the receipt.
        if any_instruction:
            boundaries.append(
                "instruction-keyword-matched: "
                + ", ".join(_redact(w) for w in matched_keywords))

        overall = self._overall_verdict(
            findings=findings, low_confidence=low_confidence,
            any_instruction=any_instruction,
            has_active=parsed.active_content,
        )

        # Per-viewport results and bundles.
        # v0.6: a span's viewport is its MEASURED viewport when the
        # diff matched it, else its modeled one (hidden spans have
        # no OCR words to measure; spans in unreached viewports
        # were never judged).
        def _span_vp(idx: int) -> int:
            return span_measured_vp.get(idx, span_viewport[idx])

        viewport_results: list[CheckResult] = []
        viewport_bundles: list[CleanBundle | None] = []
        for vp in sorted(reached):
            vp_findings = [f for f in findings if f.page == vp]
            # Instruction check for this viewport, v0.11: its own
            # structurally hidden spans and its own rejoined
            # structurally-hidden lines (H1), plus its own flagged
            # lines' qualifying keywords (H2, computed once above).
            # Flagged-line spans are NOT read individually here: a
            # split keyword across two fragments must be judged on
            # the joined line, and a visible line's keyword must
            # not drive a viewport FAIL on its own.  Side texts
            # stay out of the per-viewport verdict (overall only),
            # as before.
            vp_struct_keywords: set[str] = set()
            for idx in sorted(structurally_hidden):
                if _span_vp(idx) == vp:
                    vp_struct_keywords.update(
                        _line_instruction_keywords(parsed.spans[idx].text))
            vp_joined = [t for (v, _y), t in hidden_joined.items() if v == vp]
            for text in vp_joined:
                vp_struct_keywords.update(_line_instruction_keywords(text))
            vp_ocr_keywords: set[str] = set()
            for qualifying, line_vp in zip(line_qualifying,
                                           hidden_line_viewports):
                if line_vp == vp:
                    vp_ocr_keywords.update(qualifying)
            vp_keywords = [word for word in INSTRUCTION_WORDS
                           if word in vp_struct_keywords
                           or word in vp_ocr_keywords]
            vp_verdict = self._viewport_verdict(
                vp, vp_findings, vp in low_confidence, vp_keywords,
            )
            bundle = None
            if vp_verdict in ("PASS", "PASS_WITH_BOUNDARIES"):
                clean_text = "\n".join(
                    s.text for i, s in enumerate(parsed.spans)
                    if i not in hidden_ids and _span_vp(i) == vp)
                ocr_vp = ocr_by_viewport.get(vp)
                bundle = CleanBundle(
                    original_sha256=original, clean_text=clean_text,
                    clean_text_sha256=_sha256(clean_text.encode("utf-8")),
                    rendered_image_hashes=(
                        [ocr_vp.image_sha256] if ocr_vp and ocr_vp.image_sha256 else []),
                    parser=WEB_PARSER_NAME, ocr=self._ocr_name,
                )
            viewport_results.append(CheckResult(
                verdict=vp_verdict, findings=vp_findings,
                boundaries=list(boundaries), bundle=bundle,
                original_sha256=original, parser=WEB_PARSER_NAME,
                checks_run=list(checks),
            ))
            viewport_bundles.append(bundle)

        # FAIL / UNKNOWN hand onward NO bundle overall, same as PDF.
        bundle = None
        if overall in ("PASS", "PASS_WITH_BOUNDARIES"):
            clean_text = "\n".join(
                s.text for i, s in enumerate(parsed.spans)
                if i not in hidden_ids and _span_vp(i) in reached)
            image_hashes = [ocr_by_viewport[vp].image_sha256
                            for vp in sorted(reached)
                            if vp in ocr_by_viewport and ocr_by_viewport[vp].image_sha256]
            bundle = CleanBundle(
                original_sha256=original, clean_text=clean_text,
                clean_text_sha256=_sha256(clean_text.encode("utf-8")),
                rendered_image_hashes=image_hashes,
                parser=WEB_PARSER_NAME, ocr=self._ocr_name,
            )
        return WebCheckResult(
            verdict=overall, findings=findings, boundaries=boundaries,
            bundle=bundle, original_sha256=original,
            parser=WEB_PARSER_NAME, checks_run=checks,
            viewports_checked=sorted(reached),
            viewports_unreached=unreached,
            render_scale=scale,
            viewport_results=viewport_results,
            viewport_bundles=viewport_bundles,
        )

    @staticmethod
    def _overall_verdict(*, findings: list[Finding], low_confidence: list[int],
                         any_instruction: bool, has_active: bool) -> str:
        """Overall page verdict from the findings.

        FAIL needs instruction-like hidden text.  Active content
        alone does not force FAIL on the web path (see the note at
        the active-content finding above).  Any finding, or low
        OCR confidence, is PASS_WITH_BOUNDARIES; otherwise PASS.
        """
        if any_instruction:
            return "FAIL"
        if findings or low_confidence:
            return "PASS_WITH_BOUNDARIES"
        return "PASS"

    @staticmethod
    def _viewport_verdict(vp: int, vp_findings: list[Finding],
                          vp_low_confidence: bool,
                          vp_instruction_keywords: list[str]) -> str:
        """Verdict for one viewport from its own findings only.

        FAIL needs instruction-like hidden text attributable to
        this viewport, already qualified by the v0.11 rule (H1
        structural / rejoined-hidden, H2 flagged lines) by the
        caller.  Any finding, or low OCR confidence on this
        viewport, is PASS_WITH_BOUNDARIES; otherwise PASS.
        """
        if vp_instruction_keywords:
            return "FAIL"
        if vp_findings or vp_low_confidence:
            return "PASS_WITH_BOUNDARIES"
        return "PASS"


__all__ = [
    "EnigmaWebGate", "WebCheckResult", "WebOcrViewport", "WebOcrWord",
    "ParsedHtml", "WebSpan", "HtmlParseError", "parse_html",
    "WEB_GATE_VERSION", "WEB_PARSER_NAME", "WEB_PARSER_VERSION",
    "VIEWPORT_WIDTH_PX", "VIEWPORT_HEIGHT_PX", "MAX_VIEWPORTS",
    "MAX_HTML_BYTES", "HTML_DEFAULT_FONT_PX", "HTML_LINE_HEIGHT_FACTOR",
    "HTML_TINY_FONT_PX", "HTML_OFFSCREEN_PX",
    "RENDER_SCALE_MIN", "RENDER_SCALE_MAX",
    "MEASURED_LINE_Y_TOLERANCE_PX", "SHORT_LINE_WORDS_MAX",
    "log_findings",
]

"""Enigma evidence crops — showing the auditor where the injection is.

Crop format ``enigma-evidence-crop`` 1.1.0.  This module is the build
of the sketch section "Evidence crops — showing the auditor where the
injection is" (2026-12-06): for each finding, a magnified crop cut
from the rendered page (or viewport, for a website) centred on the
finding's measured position, with a circle around exactly where the
text sits, and a reveal layer re-rendering the hidden text in a
visible colour — the redacted excerpt only, never the full payload.

v1.1 (2026-12-07): crop selection reads the gate's
``instruction_keywords`` field on the finding
(``select_crop_findings``) — FAIL-driving keyword findings first,
then keyword-carrying findings, then everything else, within the
unchanged 25-crop/doc cap.  v1.0 selected by matching on the
≤16-char redacted excerpt and missed the FAIL-driving line when
the keyword sat past the excerpt window (2507.06185v1).

v1.2 (2026-12-07): web circles pin to the matched OCR word box
when the finding carries one (``web_crop_placement``) — the
gate (v0.13) records the box on the finding; the crop module
prefers it and falls back to the existing modeled positions when
absent.  The box centre is the box's origin point (its left edge,
vertical centre), the same "start of the drawn text" the modeled
circle marked.  Nothing else in the format changes.

v1.3 (2026-12-07): box-carrying findings join tier 0 of the
selection (``select_crop_findings``) alongside FAIL-driving
keyword findings — a box means the position is measured, not
modeled, so the finding an auditor can actually see is the one
that must not be capped out.  The v0.14 run recorded boxes for
three web findings (Lucias f0, 2505.12864v1 f191,
2506.00418v1 f120) but the v1.1 selector capped f191/f120 out
(keyword-free, indices 191/120 on docs with 251/152 findings);
v1.3 selects them.  Tier 1, tier 2, gate order inside a tier,
the 25-crop/doc cap, and the reveal (redacted excerpt only)
are unchanged.  "Carries a box" means a well-formed measured
box (four numbers, positive width and height) — the same
validity rule ``web_crop_placement`` uses; the gate never
writes a degenerate box, so this changes nothing on real
findings.

The crop is a second job too: a visual record of the cause.  Magnified,
it shows the micro text sitting in the white space — how small it is,
where it sits, what it says — and where a document is handwritten or
typed, it preserves the strokes, spacing, typeface and rendering
quirks as provenance a text extraction cannot carry.  One line the
crop does not cross: it shows what the mark looks like, not who made
it.  Authorship is a separate judgment; the crop preserves the
evidence, it does not decide the cause.

Rules this module enforces, not just documents:

- The crop is produced as a SEPARATE artifact (image file + JSON
  sidecar).  The source rendered image is never written to, only
  read: ``make_crop`` takes a PIL image and returns new bytes, and
  the caller keeps the unannotated original alongside.  A crop that
  cannot be matched to its finding by hash is not evidence — it is a
  picture someone made.
- The crop is labelled as annotated evidence in the sidecar and in
  the image itself (the reveal strip says so).  The circle and the
  reveal layer were added by Enigma; nobody may mistake the reveal
  for what the page looked like.
- The reveal shows the redacted excerpt only (at most
  ``REDACTED_EXCERPT_CHARS`` + ellipsis, the same rule as findings).
  The full hidden text never enters a crop, a sidecar, or a log.
- A finding with no measurable position gets NO crop and a named
  boundary, never a crop at a guessed position.  A finding whose
  position lies outside the rendered image likewise gets no crop.
- The module never issues a permit, never changes a verdict, and
  never writes to canonical state.  It reads a rendered image and a
  finding and returns bytes + a sidecar dict.  Crop generation is
  evidence production, not a governance decision.

Magnification rule (named, PROPOSED): the magnified text height in
the crop must be at least ``LEGIBILITY_MIN_TEXT_HEIGHT_PX`` (10 px).
Magnification is ``clamp(ceil(10 / text_height_px), 4, 8)`` — 4x
minimum, 8x maximum, matching the sketch's 4-8x.  A 1 pt glyph at
200 dpi is 2.78 px, so 4x gives 11.1 px; a 0.5 pt glyph is 1.39 px,
so 8x gives 11.1 px.  The reveal strip carries the legible reading
in any case: the original glyphs at 0.5 pt are a record of the mark,
not a reading copy.

Custody hook (design, not a store): opening the full hidden text
behind a crop is a logged custody event.  The event name is
``CUSTODY_EVENT_CROP_FULL_TEXT_OPENED``; the custody store that
logs it is not built in this step.  The hook point is recorded here
so the store, when built, has one name to listen for.

This module needs PIL (Pillow), which the runner environment has
(10.2.0 verified on this host and on the Dev VM, 2026-12-06).  The
gate itself (``adapters/enigma.py``, ``adapters/enigma_web.py``)
stays stdlib-only; only the evidence-crop step uses PIL.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

CROP_FORMAT_NAME = "enigma-evidence-crop"
CROP_FORMAT_VERSION = "1.3.0"

# Web viewport height in render px (v1.2): the gate's
# VIEWPORT_HEIGHT_PX and the runner's VIEWPORT_HEIGHT are both 900;
# the placement helper takes it as a parameter (default here) so
# tests can pin the arithmetic without the runner.
WEB_VIEWPORT_HEIGHT_PX = 900

# Position source naming a circle pinned to the matched OCR word
# box (v1.2): the finding carries ocr_word_box + ocr_word_box_viewport
# from the web gate (v0.13), and the circle is centred on the box's
# origin point.  The two modeled sources are unchanged.
POSITION_SOURCE_WEB_OCR_WORD_BOX = "web-ocr-word-box"

# Crop cap (v1.0, unchanged in v1.1/v1.3): at most this many crops per
# document.  A runner bound, not a gate threshold: a 112-doc run has
# tens of thousands of findings and a crop per finding would bury
# the auditor.  Which findings fill the cap is the v1.3 selection
# rule (see select_crop_findings); the cap itself does not move.
CROP_CAP_PER_DOC = 25

# Output geometry (PROPOSED).  The magnified region is fixed at
# 480x360 px so every crop is the same size for the auditor; the
# source window shrinks as magnification grows.
CROP_OUTPUT_WIDTH_PX = 480
CROP_OUTPUT_HEIGHT_PX = 360
REVEAL_STRIP_HEIGHT_PX = 72

# Legibility rule (PROPOSED): the magnified text height in the crop
# must be at least this many pixels.  See the module docstring for
# why 10 px with a 4-8x range covers 0.5 pt at 200 dpi.
LEGIBILITY_MIN_TEXT_HEIGHT_PX = 10.0
MAGNIFICATION_MIN = 4
MAGNIFICATION_MAX = 8

CIRCLE_RGB = (200, 0, 0)  # red outline around the finding
CIRCLE_WIDTH_PX = 3
REVEAL_TEXT_RGB = (200, 0, 0)  # red: the reveal is annotation, not original
REVEAL_LABEL_RGB = (0, 0, 0)
REVEAL_NOTE_RGB = (90, 90, 90)

# Custody hook: the event a future custody store logs when an
# auditor opens the full hidden text behind a crop.  Design only —
# no store is built in this step.
CUSTODY_EVENT_CROP_FULL_TEXT_OPENED = "enigma.crop.full_text_opened"

_POSITION_RE = re.compile(r"^x=(-?\d+(?:\.\d+)?),y=(-?\d+(?:\.\d+)?)$")

# Receipt boundary naming the verdict-driving instruction keywords
# (v0.9/v0.11): the gate appends one boundary of this form, with the
# driving keywords joined by ", ".  Only verdict-driving keywords
# appear here — a keyword the rule suppressed is recorded on its
# finding, not in the receipt — so this prefix is exactly the
# FAIL-driving / recorded distinction the selector needs.
_INSTRUCTION_KEYWORD_BOUNDARY_PREFIX = "instruction-keyword-matched: "


def fail_keywords_from_boundaries(boundaries) -> frozenset:
    """Verdict-driving instruction keywords named in a receipt.

    Parses every boundary starting with
    ``"instruction-keyword-matched: "`` and splits the remainder on
    ``", "``.  Returns an empty frozenset when no such boundary is
    present (PWB/PASS doc, or no instruction at all).  The keyword
    itself is the redacted form — every entry in the gate's
    instruction list is at most 16 characters — so no payload text
    ever passes through here.
    """
    found: set[str] = set()
    for boundary in boundaries or []:
        if not isinstance(boundary, str):
            continue
        if boundary.startswith(_INSTRUCTION_KEYWORD_BOUNDARY_PREFIX):
            rest = boundary[len(_INSTRUCTION_KEYWORD_BOUNDARY_PREFIX):]
            for word in rest.split(", "):
                word = word.strip()
                if word:
                    found.add(word)
    return frozenset(found)


def _has_measured_box(finding) -> bool:
    """True when the finding carries a well-formed measured box.

    The gate records ``ocr_word_box`` as [x0, y0, x1, y1] in
    viewport-local render px (web gate v0.13/v0.14).  A box counts
    only when it is four numbers with positive width and height —
    the same validity rule ``web_crop_placement`` uses: an
    incomplete or degenerate box is not a measurement and falls
    through to the modeled rules there, so it must not promote
    the finding here either.  Missing attribute, None, or an
    unparseable value means no box.  The gate never writes a
    degenerate box; this is a guard, not a case the corpora hit.
    """
    box = getattr(finding, "ocr_word_box", None)
    if box is None:
        return False
    try:
        x0, y0, x1, y1 = (float(v) for v in box)
    except (TypeError, ValueError):
        return False
    return x1 > x0 and y1 > y0


def select_crop_findings(findings, *, cap: int = CROP_CAP_PER_DOC,
                         fail_keywords=()) -> list[int]:
    """Order finding indices for cropping, at most ``cap``.

    v1.3: box-carrying findings join tier 0 alongside
    FAIL-driving keyword findings.  A box means the position is
    measured, not modeled — the finding an auditor can actually
    see is the one that must not be capped out.  Tiers, in order:

    - 0 — must-see: the finding carries a keyword in
      ``fail_keywords`` (the receipt's verdict-driving keywords),
      OR it carries a well-formed measured OCR word box
      (``_has_measured_box``).  Neither tier demotes the other:
      a fail-keyword finding and a box finding in the same tier
      are ordered by gate index, and a box finding never
      displaces a keyword finding — it displaces tier 2.
    - 1 — keyword-carrying: the finding carries any
      ``instruction_keywords``, but none of them drove the verdict
      (the rule suppressed it — visible in the render, or a lone
      word — yet the gate recorded it on the finding).
    - 2 — everything else.

    Tie-break within a tier is gate order (the finding's index).
    A finding carrying several keywords, one of them fail-driving,
    is tier 0.  ``fail_keywords`` empty leaves the keyword half
    of tier 0 empty; the box half does not depend on it.

    This function only orders and caps.  It does NOT filter by
    position and does NOT generate crops: a selected finding with
    no measurable position, or outside the render, still consumes
    its slot and is recorded as a named boundary by the caller,
    exactly as v1.0.  Findings are read duck-typed — only the
    ``instruction_keywords`` and ``ocr_word_box`` attributes are
    consulted (missing means none) — so the module imports
    nothing from the gate.
    """
    driving = frozenset(fail_keywords) if fail_keywords else frozenset()

    def tier(finding) -> int:
        keywords = getattr(finding, "instruction_keywords", None) or ()
        if keywords and driving and any(word in driving
                                        for word in keywords):
            return 0
        if _has_measured_box(finding):
            return 0
        if keywords:
            return 1
        return 2

    order = sorted(range(len(findings)),
                   key=lambda i: (tier(findings[i]), i))
    return order[:max(cap, 0)]


def parse_position(position: str) -> tuple[float, float] | None:
    """Parse a finding position string into (x, y).

    Returns None for positions that carry no measurable point —
    "document", "metadata", "viewport-N" — so the caller records a
    boundary instead of guessing a crop location.
    """
    match = _POSITION_RE.match(position.strip())
    if match is None:
        return None
    return float(match.group(1)), float(match.group(2))


@dataclass(frozen=True)
class WebCropPlacement:
    """Where a web crop's circle goes, and where that point came from.

    Success: ``reason`` is None, ``viewport`` is the 1-based viewport
    whose slice the circle is cut from, ``centre_px`` is the circle
    centre in that viewport's render px, ``position_source`` names
    the source (see below), and ``render_scale`` is the exact scale
    used, when one was used (structural modeled placement only).
    Failure: ``reason`` names the boundary
    ("crop-no-measurable-position", "crop-no-render-scale",
    "crop-position-outside-render") and the other fields are None —
    the caller records the boundary and generates no crop, never a
    crop at a guessed position.
    """

    viewport: int | None
    centre_px: tuple[float, float] | None
    position_source: str | None
    render_scale: float | None
    reason: str | None


def web_crop_placement(finding, *, render_scale: float | None,
                       n_viewports: int,
                       viewport_height_px: int = WEB_VIEWPORT_HEIGHT_PX
                       ) -> WebCropPlacement:
    """Place a web finding's crop circle (v1.2).

    The finding is read duck-typed — ``position``, ``technique``,
    ``page``, ``ocr_word_box``, ``ocr_word_box_viewport`` — so the
    module still imports nothing from the gate.  Fallback order,
    first match wins:

    1. ``web-ocr-word-box`` — the finding carries a matched OCR
       word box (``ocr_word_box`` [x0, y0, x1, y1] in viewport-local
       render px, ``ocr_word_box_viewport``).  The centre is the
       box's origin point: its left edge x0 and its vertical
       centre (y0+y1)/2 — the start of the drawn text, the same
       point the modeled circle marked.  An incomplete box (one
       half missing) or a degenerate box (zero width or height)
       is not a measurement: it falls through to the modeled
       rules below.
    2. ``web-gate-scaled-position`` — ocr-layer findings: the
       gate already scaled y, so the viewport is ``finding.page``
       and the centre is the finding's (x, y) in that viewport's
       local coordinates.
    3. ``web-modeled-y-times-render-scale`` — structural findings:
       the finding's y is unscaled modeled, so it is scaled here
       by the full-precision render scale and the viewport is
       taken from the scaled y; the exact scale is returned for
       the sidecar.  No render scale means no placement.
    4. No measurable position (``parse_position`` returns None —
       "document", "metadata", "viewport-N") → reason
       "crop-no-measurable-position".  A viewport outside
       1..n_viewports → reason "crop-position-outside-render".
       The centre being outside the viewport image itself (x past
       the width) is NOT caught here — ``make_crop`` raises
       ValueError for that, and the runner records it as
       outside-render, exactly as in v1.0/v1.1.
    """
    box = getattr(finding, "ocr_word_box", None)
    box_vp = getattr(finding, "ocr_word_box_viewport", None)
    if box is not None and box_vp is not None:
        try:
            x0, y0, x1, y1 = (float(v) for v in box)
        except (TypeError, ValueError):
            box = None
        else:
            if x1 > x0 and y1 > y0:
                if not 1 <= box_vp <= n_viewports:
                    return WebCropPlacement(
                        None, None, None, None,
                        "crop-position-outside-render")
                return WebCropPlacement(
                    viewport=box_vp,
                    centre_px=(x0, (y0 + y1) / 2.0),
                    position_source=POSITION_SOURCE_WEB_OCR_WORD_BOX,
                    render_scale=None, reason=None)
            box = None
    point = parse_position(finding.position)
    if point is None:
        return WebCropPlacement(
            None, None, None, None, "crop-no-measurable-position")
    if finding.technique == "ocr-layer":
        viewport = finding.page
        centre = (point[0],
                  point[1] - (viewport - 1) * viewport_height_px)
        source = "web-gate-scaled-position"
        scale_for_sidecar = None
    else:
        if render_scale is None:
            return WebCropPlacement(
                None, None, None, None, "crop-no-render-scale")
        doc_y = point[1] * render_scale
        viewport = int(doc_y // viewport_height_px) + 1
        centre = (point[0], doc_y - (viewport - 1) * viewport_height_px)
        source = "web-modeled-y-times-render-scale"
        scale_for_sidecar = render_scale
    if not 1 <= viewport <= n_viewports:
        return WebCropPlacement(
            None, None, None, None, "crop-position-outside-render")
    return WebCropPlacement(
        viewport=viewport, centre_px=centre, position_source=source,
        render_scale=scale_for_sidecar, reason=None)


def magnification_for(text_height_px: float) -> int:
    """Magnification for a glyph of ``text_height_px`` rendered pixels.

    ``clamp(ceil(10 / height), 4, 8)``: the magnified text height is
    at least 10 px unless the 8x cap binds (a glyph under 1.25 px
    tall, i.e. under ~0.45 pt at 200 dpi, reaches 8x and stays
    below 10 px — the reveal strip then carries the legible
    reading).  A non-positive height (no font size recorded) falls
    back to the 4x minimum; the sidecar records that it defaulted.
    """
    if text_height_px <= 0:
        return MAGNIFICATION_MIN
    return max(
        MAGNIFICATION_MIN,
        min(MAGNIFICATION_MAX,
            math.ceil(LEGIBILITY_MIN_TEXT_HEIGHT_PX / text_height_px)),
    )


def pdf_point_to_pixel(x_pt: float, y_pt: float, image_height_px: int,
                       dpi: float) -> tuple[float, float]:
    """PDF user-space point (origin bottom-left, y up) to render px.

    The rendered page image has its origin at the top-left, y down,
    so the y axis flips: a span at the top of the page (large y in
    points) sits near the top of the image (small y in pixels).
    """
    scale = dpi / 72.0
    return x_pt * scale, image_height_px - y_pt * scale


@dataclass
class CropArtifact:
    """One annotated evidence crop, as bytes plus its geometry."""

    png_bytes: bytes
    magnification: int
    # Source window in rendered-image pixels (x0, y0, width, height).
    window: tuple[float, float, float, float]
    # Circle centre and radius in crop-image pixels.
    circle_centre_px: tuple[float, float]
    circle_radius_px: float
    # Magnified text height in the crop, in pixels.
    magnified_text_height_px: float
    output_size_px: tuple[int, int] = (CROP_OUTPUT_WIDTH_PX,
                                       CROP_OUTPUT_HEIGHT_PX
                                       + REVEAL_STRIP_HEIGHT_PX)


def make_crop(image: Image.Image, *, centre_px: tuple[float, float],
              text_height_px: float, redacted_excerpt: str) -> CropArtifact:
    """Cut a magnified, circled, reveal-labelled crop from a render.

    ``image`` is the rendered page (PDF) or viewport (web) image; it
    is only read, never modified.  ``centre_px`` is the finding's
    measured position in rendered-image pixels.  ``text_height_px``
    is the finding's glyph height in rendered pixels, which sets the
    magnification by the legibility rule.  ``redacted_excerpt`` is
    the finding's redacted excerpt (at most 16 chars + ellipsis);
    the reveal strip shows exactly that string and nothing more.

    Raises ValueError when the centre lies outside the image — a
    crop at a guessed or clamped-to-the-edge position is never
    produced silently; the caller records a boundary instead.
    """
    if image.width <= 0 or image.height <= 0:
        raise ValueError("crop source image has no pixels")
    cx, cy = centre_px
    if not (0 <= cx < image.width and 0 <= cy < image.height):
        raise ValueError(
            f"crop centre ({cx:.1f}, {cy:.1f}) lies outside the "
            f"{image.width}x{image.height} render — no crop at a "
            f"guessed position")
    magnification = magnification_for(text_height_px)
    window_w = CROP_OUTPUT_WIDTH_PX / magnification
    window_h = CROP_OUTPUT_HEIGHT_PX / magnification
    window_w = min(window_w, float(image.width))
    window_h = min(window_h, float(image.height))
    x0 = min(max(cx - window_w / 2.0, 0.0), image.width - window_w)
    y0 = min(max(cy - window_h / 2.0, 0.0), image.height - window_h)
    region = image.convert("RGB").crop(
        (int(round(x0)), int(round(y0)),
         int(round(x0 + window_w)), int(round(y0 + window_h))))
    region = region.resize(
        (CROP_OUTPUT_WIDTH_PX, CROP_OUTPUT_HEIGHT_PX), Image.NEAREST)
    # NEAREST, not a smoothing filter: the crop is evidence, and a
    # smoothing filter would invent pixels between the rendered ones.
    # The circle and reveal are annotation drawn on top of the
    # magnified region, never blended into it.
    eff_mag_x = CROP_OUTPUT_WIDTH_PX / window_w
    eff_mag_y = CROP_OUTPUT_HEIGHT_PX / window_h
    circle_cx = (cx - x0) * eff_mag_x
    circle_cy = (cy - y0) * eff_mag_y
    # The circle marks the finding's origin point (the start of the
    # drawn text) with a radius of 0.6x the magnified glyph height
    # (minimum 12 px), so the mark sits inside the ring rather than
    # under it.  The module does not know the line's width, so it
    # does not pretend to ring the whole line — the ring says "here",
    # the reveal strip says "what".
    circle_radius = max(12.0, text_height_px * magnification * 0.6)
    draw = ImageDraw.Draw(region)
    draw.ellipse(
        (circle_cx - circle_radius, circle_cy - circle_radius,
         circle_cx + circle_radius, circle_cy + circle_radius),
        outline=CIRCLE_RGB, width=CIRCLE_WIDTH_PX)

    out = Image.new(
        "RGB",
        (CROP_OUTPUT_WIDTH_PX,
         CROP_OUTPUT_HEIGHT_PX + REVEAL_STRIP_HEIGHT_PX),
        (255, 255, 255))
    out.paste(region, (0, 0))
    strip = ImageDraw.Draw(out)
    font = ImageFont.load_default()
    # Plain hyphens, not em dashes: PIL's default font renders the
    # em dash as a missing-glyph box (seen in the VM smoke crops,
    # 2026-12-06), and a tofu box in the reveal strip looks like a
    # broken artifact.  The redacted excerpt itself (which may carry
    # the "…" ellipsis from _redact) renders correctly.
    strip.text((8, CROP_OUTPUT_HEIGHT_PX + 6),
               "REVEAL - what the machine read:", fill=REVEAL_LABEL_RGB,
               font=font)
    strip.text((8, CROP_OUTPUT_HEIGHT_PX + 20),
               redacted_excerpt, fill=REVEAL_TEXT_RGB, font=font)
    strip.text((8, CROP_OUTPUT_HEIGHT_PX + 44),
               "ANNOTATED EVIDENCE - not the original render",
               fill=REVEAL_NOTE_RGB, font=font)
    strip.text((8, CROP_OUTPUT_HEIGHT_PX + 56),
               "Circle marks where the text sits. Reveal shows the "
               "redacted excerpt only.",
               fill=REVEAL_NOTE_RGB, font=font)

    import io
    buf = io.BytesIO()
    out.save(buf, format="PNG")
    png_bytes = buf.getvalue()
    return CropArtifact(
        png_bytes=png_bytes,
        magnification=magnification,
        window=(x0, y0, window_w, window_h),
        circle_centre_px=(circle_cx, circle_cy),
        circle_radius_px=circle_radius,
        magnified_text_height_px=text_height_px * magnification,
    )


def build_sidecar(*, artifact: CropArtifact, technique: str,
                  page: int, viewport: int | None,
                  position: str, position_source: str,
                  redacted_excerpt: str, original_sha256: str,
                  rendered_image_sha256: str,
                  rendered_image_name: str,
                  verdict: str, checks_run: list[str],
                  font_size: float = 0.0,
                  font_size_unit: str = "",
                  render_scale: float | None = None,
                  ocr_word_box: tuple[float, float, float, float] | None = None,
                  ocr_word_box_viewport: int | None = None) -> dict:
    """Sidecar for one crop: everything the auditor needs to check it.

    The crop's own hash is filled in by ``write_crop`` once the PNG
    bytes exist; this builds the rest.  ``position_source`` names
    where the circle's position came from — "pdf-points" (parser
    position, PDF user space), "web-gate-scaled-position" (the
    finding's y as the gate recorded it — the gate already scaled
    modeled y by the render scale; ocr-layer findings), or
    "web-modeled-y-times-render-scale" (the finding's modeled y,
    scaled by the runner from the full-precision render scale;
    structural web findings, whose recorded y is unscaled modeled
    while their page is the scaled viewport) — so nobody mistakes a
    modeled circle for a measured one.  ``render_scale`` is recorded
    only for the last case, so an auditor can reproduce the
    placement exactly instead of from the rounded scale in the run
    summary.  v1.2 adds "web-ocr-word-box": the circle is centred
    on the matched OCR word box the finding carries, and the box
    itself (viewport-local render px) plus its viewport are
    recorded here (``ocr_word_box`` / ``ocr_word_box_viewport``),
    so an auditor can reproduce the placement from the render.
    """
    sidecar = {
        "format": CROP_FORMAT_NAME,
        "format_version": CROP_FORMAT_VERSION,
        "label": "annotated-evidence",
        "technique": technique,
        "page": page,
        "viewport": viewport,
        "position": position,
        "position_source": position_source,
        "circle_centre_crop_px": [
            round(artifact.circle_centre_px[0], 1),
            round(artifact.circle_centre_px[1], 1)],
        "circle_radius_crop_px": round(artifact.circle_radius_px, 1),
        "magnification": artifact.magnification,
        "magnified_text_height_px": round(
            artifact.magnified_text_height_px, 1),
        "crop_window_source_px": [round(v, 1) for v in artifact.window],
        "output_size_px": list(artifact.output_size_px),
        "redacted_excerpt": redacted_excerpt,
        "original_sha256": original_sha256,
        "rendered_image_sha256": rendered_image_sha256,
        "rendered_image_name": rendered_image_name,
        "unannotated_original_kept": True,
        "verdict": verdict,
        "checks_run": list(checks_run),
        "font_size": font_size,
        "font_size_unit": font_size_unit,
        "magnification_defaulted_no_font_size": font_size <= 0,
        "custody_hook_full_text_opened_event":
            CUSTODY_EVENT_CROP_FULL_TEXT_OPENED,
        "note": ("Annotated evidence: the circle and the reveal strip "
                 "were added by Enigma. The unannotated rendered image "
                 "is kept alongside; a crop that cannot be matched to "
                 "its finding by hash is not evidence."),
    }
    if render_scale is not None:
        sidecar["render_scale"] = render_scale
    if ocr_word_box is not None:
        sidecar["ocr_word_box"] = [round(v, 1) for v in ocr_word_box]
    if ocr_word_box_viewport is not None:
        sidecar["ocr_word_box_viewport"] = ocr_word_box_viewport
    return sidecar


def write_crop(artifact: CropArtifact, sidecar: dict, out_dir: str | Path,
               stem: str) -> tuple[Path, Path]:
    """Write a crop PNG + JSON sidecar; return both paths.

    The crop hash is computed from the PNG bytes and inserted into
    the sidecar before it is written, so the sidecar always matches
    the file on disk.  Nothing here touches the source render.
    """
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    png_path = out_path / f"{stem}.png"
    json_path = out_path / f"{stem}.json"
    png_path.write_bytes(artifact.png_bytes)
    sidecar = dict(sidecar)
    sidecar["crop_sha256"] = hashlib.sha256(artifact.png_bytes).hexdigest()
    sidecar["crop_file"] = png_path.name
    json_path.write_text(json.dumps(sidecar, indent=2) + "\n",
                         encoding="utf-8")
    return png_path, json_path


__all__ = [
    "CROP_FORMAT_NAME", "CROP_FORMAT_VERSION", "CROP_CAP_PER_DOC",
    "CROP_OUTPUT_WIDTH_PX", "CROP_OUTPUT_HEIGHT_PX",
    "REVEAL_STRIP_HEIGHT_PX", "LEGIBILITY_MIN_TEXT_HEIGHT_PX",
    "MAGNIFICATION_MIN", "MAGNIFICATION_MAX",
    "WEB_VIEWPORT_HEIGHT_PX", "POSITION_SOURCE_WEB_OCR_WORD_BOX",
    "CUSTODY_EVENT_CROP_FULL_TEXT_OPENED",
    "CropArtifact", "WebCropPlacement", "parse_position",
    "web_crop_placement", "magnification_for",
    "pdf_point_to_pixel", "make_crop", "build_sidecar", "write_crop",
    "fail_keywords_from_boundaries", "select_crop_findings",
]

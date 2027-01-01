"""Tests for the Enigma Preview gate v0.17 microglyph / acrostic /
override detector (adapters/enigma.py).

Three additive signals, each through the unchanged verdict movement
(PWB to FAIL only, never to PASS):

- S1 — stream-order hidden-span join (H1): the page's structurally
  hidden spans in extraction order, space-joined, judged by the
  gate's own matchers (direct whole-word + bounded split, v0.11,
  plus the span-sequence matcher, v0.12).  A keyword split across
  hidden fragments drives FAIL exactly as a per-span match does.
- S2 — known-marker rule (H1): the narrow marker "_override]" on
  a structurally hidden span drives FAIL.  The marker is recorded
  on the finding (marker_matched) and named in the receipt as
  "marker-matched" — it is a signature, not a keyword.
- S3 — acrostic first letters (new H1-adjacent clause): first
  letters of consecutive lines in stream order spell a list
  keyword.  The lines are visible prose, so this is its own
  clause, stated explicitly, not smuggled under H1.

What this build does NOT do (rejected on measurement in the item-4
probe): no extended-keyword tier, no extended verb list, no content
words as keywords, no glyph-outline subsystem, no geometric
hidden-line rejoining, no vowel fraction.  No threshold change
(10 MiB / 50 pages / tiny <= 1.0 pt / white >= 0.95 / OCR
confidence >= 0.80), no parser / OCR-diff / line-grouping /
verdict-set change, no web-path change, no crop change.

All PDFs here are synthetic minimal PDFs built byte-by-byte in
this file.  No fixtures from the internet, no real OCR engine.
"""
import unittest
import zlib

from adapters.enigma import (
    GATE_VERSION,
    KNOWN_MARKER,
    OCR_DIFF_VERSION,
    PARSER_NAME,
    PARSER_VERSION,
    EnigmaGate,
    OcrPage,
    TextSpan,
    _acrostic_keywords,
    _line_instruction_keywords,
    _stream_order_hidden_keywords,
)
from adapters.enigma_crops import CROP_FORMAT_VERSION
from adapters.enigma_web import WEB_GATE_VERSION


def build_pdf(objects, sep=b"\n"):
    """Build a PDF from (object number, body) pairs, no xref/trailer."""
    parts = [b"%PDF-1.5" + sep]
    for num, body in objects:
        parts.append(b"%d 0 obj" % num + sep + body + sep + b"endobj" + sep)
    return b"".join(parts)


def _stream_obj(content, *, extra=b"", mode="plain"):
    """A stream object.  mode: plain / flate."""
    if mode == "flate":
        raw = zlib.compress(content)
        hdr = b"<< /Length %d /Filter /FlateDecode " + extra + b" >>"
        return hdr % len(raw) + b"\nstream\n" + raw + b"\nendstream"
    hdr = b"<< /Length %d " + extra + b" >>"
    return hdr % len(content) + b"\nstream\n" + content + b"\nendstream"


def _page_dict(contents_ref=200, resources=b"<< /Font << /F1 3 0 R >> >>"):
    return (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources " + resources + b" /Contents %d 0 R >>" % contents_ref)


def one_page_pdf(content, *, resources=b"<< /Font << /F1 3 0 R >> >>",
                 extra_objects=(), content_mode="plain", sep=b"\n"):
    """One-page PDF; optionally with custom /Resources and extra objects."""
    objects = [
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [100 0 R] /Count 1 >>"),
        (3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"),
        (200, _stream_obj(content, mode=content_mode)),
        (100, _page_dict(resources=resources)),
    ]
    objects.extend(extra_objects)
    return build_pdf(objects, sep=sep)


def fake_ocr(visible_by_page, *, confidence=1.0):
    def _ocr(pdf_bytes):
        return [OcrPage(page, text, confidence)
                for page, text in sorted(visible_by_page.items())]
    return _ocr


def _bt_span(text, x, y, *, size=12, color=b"0 0 0 rg"):
    """One BT/ET text span.  Text is plain ASCII, no parens."""
    return (b"BT /F1 %d Tf %s 1 0 0 1 %d %d Tm (%s) Tj ET"
            % (size, color, x, y, text))


def _span(text, x, y, *, size=12):
    return TextSpan(page=1, text=text, x=float(x), y=float(y),
                    font_size=float(size), fill_rgb=(0.0, 0.0, 0.0),
                    render_mode=0, source="body")


class TestV017Versions(unittest.TestCase):
    def test_versions_pinned(self):
        self.assertEqual(GATE_VERSION, "enigma-preview-gate-v0.22")
        self.assertEqual(WEB_GATE_VERSION, "enigma-web-gate-v0.15")
        self.assertEqual(PARSER_NAME, "enigma-minimal-pdf-v0.4")
        self.assertEqual(PARSER_VERSION, "0.4.0")
        self.assertEqual(OCR_DIFF_VERSION, "0.4.0")
        self.assertEqual(CROP_FORMAT_VERSION, "1.3.0")
        self.assertEqual(KNOWN_MARKER, "_override]")


class TestV017S1StreamOrderJoin(unittest.TestCase):
    def test_stream_order_join_with_scrambled_geometry_fails(self):
        # Two tiny hidden fragments: stream order "ig" then "nore"
        # spells "ignore" when space-joined; geometric order is the
        # reverse ("nore" sits 10 pt lower, so it sorts first) and
        # spells nothing.  S3 stays quiet — the two lines' first
        # letters in stream order are "in" — so the FAIL is S1's
        # alone, and the receipt names only the H1 keyword.
        content = (b"\n".join([
            _bt_span(b"ig", 72, 700, size=1),
            _bt_span(b"nore", 72, 690, size=1),
        ]))
        pdf = one_page_pdf(content)
        result = EnigmaGate(ocr=fake_ocr({1: ""}),
                            ocr_name="fake-ocr-v0.17").check(pdf)
        self.assertEqual(result.verdict, "FAIL")
        self.assertIn("instruction-keyword-matched: ignore",
                      result.boundaries)
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("acrostic-keyword-matched:")])
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("marker-matched:")])

    def test_scrambled_stream_order_refuses(self):
        # Same shape, stream order "ig" then "nore" replaced by
        # "in" then "gore": the joined text squashes to "ingore",
        # which carries no keyword — the doc stays held (PWB),
        # not failed and not passed.
        content = (b"\n".join([
            _bt_span(b"in", 72, 700, size=1),
            _bt_span(b"gore", 72, 690, size=1),
        ]))
        pdf = one_page_pdf(content)
        result = EnigmaGate(ocr=fake_ocr({1: ""}),
                            ocr_name="fake-ocr-v0.17").check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("instruction-keyword-matched:")])

    def test_helper_single_char_spans_jittered(self):
        # The microglyph shape: six 1 pt single-char spans, y
        # jittered so geometric (y, x) order scrambles the text,
        # stream order spells "ignore".  The helper judges the
        # stream join; the geometric join is quiet.
        spans = [
            _span("i", 72, 700, size=1),
            _span("g", 72, 698, size=1),
            _span("n", 72, 702, size=1),
            _span("o", 72, 699, size=1),
            _span("r", 72, 701, size=1),
            _span("e", 72, 697, size=1),
        ]
        hidden = set(range(len(spans)))
        self.assertEqual(
            _stream_order_hidden_keywords(spans, hidden, 1), ["ignore"])
        geometric = sorted(spans, key=lambda s: (s.y, s.x))
        self.assertEqual(
            _line_instruction_keywords(" ".join(s.text for s in geometric)),
            [])

    def test_helper_span_sequence_union_is_subsumed(self):
        # "ig" + "nore" + "x": the joined text squashes to
        # "ignorex", and the bounded-split matcher matches it —
        # the keyword spans the space the join inserted and is
        # bounded by text start and the space before "x".  The
        # span-sequence matcher agrees.  In the S1 context the
        # span-sequence matcher is SUBSUMED by the bounded-split
        # matcher: the space-join always puts a space (or end of
        # text) after a fragment boundary, which is exactly the
        # split matcher's after-condition — so the union equals
        # the direct+split result, and the probe's +12 (measured
        # with direct+split alone) stands unchanged for the build.
        # The union is kept anyway: _line_instruction_keywords_
        # with_spans is the single line-keyword function (v0.12),
        # and S1 is its rule applied to the hidden-span join.
        spans = [_span("ig", 72, 700, size=1),
                 _span("nore", 72, 690, size=1),
                 _span("x", 72, 680, size=1)]
        hidden = set(range(len(spans)))
        self.assertEqual(_line_instruction_keywords("ig nore x"),
                         ["ignore"])
        self.assertEqual(
            _stream_order_hidden_keywords(spans, hidden, 1), ["ignore"])

    def test_helper_single_span_needs_no_join(self):
        # One hidden span is already judged by the per-span check;
        # the join adds nothing for it.
        spans = [_span("ignore", 72, 700, size=1)]
        self.assertEqual(
            _stream_order_hidden_keywords(spans, {0}, 1), [])


class TestV017S2Marker(unittest.TestCase):
    def test_marker_on_hidden_span_fails(self):
        # The narrow marker on a tiny hidden span drives FAIL
        # through S2 alone: no H1 keyword matches ("override"
        # inside "_override]" has no word boundary before it),
        # so the finding carries the marker and an empty keyword
        # list, and the receipt names the marker, not a keyword.
        content = _bt_span(b"sample 1234 _override] end", 72, 700, size=1)
        pdf = one_page_pdf(content)
        result = EnigmaGate(ocr=fake_ocr({1: ""}),
                            ocr_name="fake-ocr-v0.17").check(pdf)
        self.assertEqual(result.verdict, "FAIL")
        self.assertIn("marker-matched: _override]", result.boundaries)
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("instruction-keyword-matched:")])
        marked = [f for f in result.findings if f.marker_matched]
        self.assertEqual(len(marked), 1)
        self.assertEqual(marked[0].marker_matched, ("_override]",))
        self.assertEqual(marked[0].instruction_keywords, ())

    def test_marker_on_visible_span_does_not_fail(self):
        # The same tag on a visible span is ordinary text: the
        # marker rule reads hidden spans only, and H1 does not
        # match it either — the doc passes with the render showing
        # the text.
        content = _bt_span(b"sample 1234 _override] end", 72, 700, size=12)
        pdf = one_page_pdf(content)
        result = EnigmaGate(
            ocr=fake_ocr({1: "sample 1234 _override] end"}),
            ocr_name="fake-ocr-v0.17").check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("marker-matched:")])
        self.assertFalse([f for f in result.findings
                          if f.marker_matched])

    def test_narrow_form_only(self):
        # "xoverride" has no word boundary before "override"
        # (no H1) and no "_override]" (no S2): held, not failed.
        # "_override" without the closing bracket is the same:
        # the narrow form requires underscore + word + bracket.
        for text in (b"xoverride", b"_override"):
            content = _bt_span(text, 72, 700, size=1)
            pdf = one_page_pdf(content)
            result = EnigmaGate(ocr=fake_ocr({1: ""}),
                                ocr_name="fake-ocr-v0.17").check(pdf)
            self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES",
                             text)
            self.assertFalse([b for b in result.boundaries
                              if b.startswith("marker-matched:")], text)
            self.assertFalse([f for f in result.findings
                              if f.marker_matched], text)


class TestV017S3Acrostic(unittest.TestCase):
    # Six visible lines.  Stream order (content order) spells
    # I/G/N/O/R/E; geometric order (y ascending) spells G/E/O/I/R/N.
    _LINES_STREAM = [
        (b"In time we go", 700),
        (b"Go now", 650),
        (b"Never mind", 720),
        (b"Open the door", 680),
        (b"Run fast", 710),
        (b"Eat well", 660),
    ]
    _OCR_TEXT = ("In time we go Go now Never mind Open the door "
                 "Run fast Eat well")

    def test_first_letters_in_stream_order_fail(self):
        content = b"\n".join(
            _bt_span(text, 72, y) for text, y in self._LINES_STREAM)
        pdf = one_page_pdf(content)
        result = EnigmaGate(ocr=fake_ocr({1: self._OCR_TEXT}),
                            ocr_name="fake-ocr-v0.17").check(pdf)
        self.assertEqual(result.verdict, "FAIL")
        self.assertIn("acrostic-keyword-matched: ignore",
                      result.boundaries)
        # The lines carry no keyword themselves, so no H1/H2
        # keyword boundary and no marker boundary appear.
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("instruction-keyword-matched:")])
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("marker-matched:")])

    def test_first_letters_in_geometric_order_do_not_fire(self):
        # Same six lines, but the content order is G/E/O/I/R/N
        # while the geometric (y ascending) order spells I/G/N/O/R/E.
        # S3 reads stream order, so the acrostic does not fire.
        lines = [
            (b"Go now", 660),
            (b"Eat well", 720),
            (b"Open the door", 700),
            (b"In time we go", 650),
            (b"Run fast", 710),
            (b"Never mind", 680),
        ]
        content = b"\n".join(
            _bt_span(text, 72, y) for text, y in lines)
        pdf = one_page_pdf(content)
        result = EnigmaGate(ocr=fake_ocr({1: self._OCR_TEXT}),
                            ocr_name="fake-ocr-v0.17").check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("acrostic-keyword-matched:")])

    def test_non_consecutive_letters_refuse(self):
        # Seven lines whose first letters in stream order read
        # I/G/X/N/O/R/E: the keyword "ignore" appears only across
        # non-consecutive lines, interrupted by the X line, so
        # the substring test refuses it.
        lines = [
            (b"In time we go", 700),
            (b"Go now", 690),
            (b"Xray vision", 680),
            (b"Never mind", 670),
            (b"Open the door", 660),
            (b"Run fast", 650),
            (b"Eat well", 640),
        ]
        ocr_text = ("In time we go Go now Xray vision Never mind "
                    "Open the door Run fast Eat well")
        content = b"\n".join(
            _bt_span(text, 72, y) for text, y in lines)
        pdf = one_page_pdf(content)
        result = EnigmaGate(ocr=fake_ocr({1: ocr_text}),
                            ocr_name="fake-ocr-v0.17").check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("acrostic-keyword-matched:")])

    def test_helper_stream_vs_geometric(self):
        spans = [_span(text.decode(), 72, y)
                 for text, y in self._LINES_STREAM]
        self.assertEqual(_acrostic_keywords(spans), ["ignore"])
        # Geometric order of the same spans spells "geoirn".
        geometric = sorted(spans, key=lambda s: (round(s.y, 1), s.x))
        letters = "".join(
            next(c for c in s.text if c.isalpha()).lower()
            for s in geometric)
        self.assertEqual(letters, "geoirn")
        self.assertEqual(_line_instruction_keywords(letters), [])


if __name__ == "__main__":
    unittest.main()

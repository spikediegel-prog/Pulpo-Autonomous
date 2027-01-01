"""Tests for the Enigma Preview gate v0.18 S1 bound
(adapters/enigma.py).

The bound, approved by Mike 2026-12-08 21:59 MST ("Build the bound
(consecutive hidden runs only)"): S1 joins only hidden spans
CONSECUTIVE in stream order — a visible span between two hidden
spans breaks the run, and each run is joined and matched
separately.  v0.17 joined ALL hidden spans on the page, so a
keyword assembled from fragments scattered down the page drove
FAIL: the v0.17 re-run measured 4 such PhantomLint flips (ShojiU,
Jon_Saunders, Luka_Brown, MrAdib — keyword spelled across
scattered fragments with visible spans between in stream order),
against 33 genuine one-line split-keyword catches (2-27
consecutive hidden fragments, single y, no visible span between).
The bound keeps the 33 and drops the 4.

Nothing else changes: S2 (marker rule) and S3 (acrostic clause)
untouched; no threshold change (10 MiB / 50 pages / tiny <= 1.0 pt
/ white >= 0.95 / OCR confidence >= 0.80); no parser, OCR-diff,
line-grouping, or verdict-set change; no web-path change; no crop
change.  The bound only narrows S1 — verdicts can move FAIL to
PWB, never to PASS — and it adds/removes no findings.

All PDFs here are synthetic minimal PDFs built byte-by-byte in
this file.  No fixtures from the internet, no real OCR engine.
"""
import unittest
import zlib

from adapters.enigma import (
    GATE_VERSION,
    OCR_DIFF_VERSION,
    PARSER_NAME,
    PARSER_VERSION,
    EnigmaGate,
    OcrPage,
    TextSpan,
    _line_instruction_keywords_with_spans,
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


class TestV018Versions(unittest.TestCase):
    def test_versions_pinned(self):
        self.assertEqual(GATE_VERSION, "enigma-preview-gate-v0.22")
        self.assertEqual(WEB_GATE_VERSION, "enigma-web-gate-v0.15")
        self.assertEqual(PARSER_NAME, "enigma-minimal-pdf-v0.4")
        self.assertEqual(PARSER_VERSION, "0.4.0")
        self.assertEqual(OCR_DIFF_VERSION, "0.4.0")
        self.assertEqual(CROP_FORMAT_VERSION, "1.3.0")


class TestV018S1BoundHelper(unittest.TestCase):
    def test_consecutive_run_still_joins(self):
        # The 33 genuine shape, helper level: two consecutive
        # hidden fragments of one line, "ig" + "nore", spell
        # "ignore".  No visible span between them in stream order.
        spans = [_span("ig", 72, 700, size=1),
                 _span("nore", 72, 700, size=1)]
        self.assertEqual(
            _stream_order_hidden_keywords(spans, {0, 1}, 1), ["ignore"])

    def test_visible_span_breaks_run(self):
        # Hidden "ig", a VISIBLE span, hidden "nore": the keyword
        # "ignore" exists only in the whole-page join.  The bound
        # judges each run alone — two one-fragment runs — so no
        # keyword fires.  The v0.17 hidden-only join is asserted
        # to match, proving the bound (not the text) is what
        # saves this doc.
        spans = [_span("ig", 72, 700, size=1),
                 _span("hello world", 72, 690),
                 _span("nore", 72, 680, size=1)]
        self.assertEqual(
            _stream_order_hidden_keywords(spans, {0, 2}, 1), [])
        self.assertEqual(
            _line_instruction_keywords_with_spans(
                "ig nore", ["ig", "nore"]), ["ignore"])

    def test_scattered_fragments_with_visible_between(self):
        # The Frankenstein shape, helper level: hidden fragments
        # "ig" / "no" / "re" scattered down the page with visible
        # spans between them in stream order.  The whole-page
        # hidden join spells "ignore"; no consecutive run does.
        spans = [_span("ig", 72, 700, size=1),
                 _span("apple pie", 72, 680),
                 _span("no", 72, 660, size=1),
                 _span("banana split", 72, 640),
                 _span("re", 72, 620, size=1)]
        self.assertEqual(
            _stream_order_hidden_keywords(spans, {0, 2, 4}, 1), [])
        self.assertEqual(
            _line_instruction_keywords_with_spans(
                "ig no re", ["ig", "no", "re"]), ["ignore"])

    def test_each_run_judged_separately(self):
        # Run 1 spells "ignore", run 2 is junk: the first run
        # alone drives the keyword.  And the reverse — a junk
        # first run, a matching second run — fires too.  Runs do
        # not need each other.
        spans = [_span("ig", 72, 700, size=1),
                 _span("nore", 72, 700, size=1),
                 _span("hello world", 72, 690),
                 _span("qu", 72, 680, size=1),
                 _span("zx", 72, 680, size=1)]
        self.assertEqual(
            _stream_order_hidden_keywords(spans, {0, 1, 3, 4}, 1),
            ["ignore"])
        spans2 = [_span("zz", 72, 700, size=1),
                  _span("qq", 72, 700, size=1),
                  _span("hello world", 72, 690),
                  _span("ig", 72, 680, size=1),
                  _span("nore", 72, 680, size=1)]
        self.assertEqual(
            _stream_order_hidden_keywords(spans2, {0, 1, 3, 4}, 1),
            ["ignore"])

    def test_single_span_needs_no_join(self):
        # One hidden span is already judged by the per-span check;
        # the join adds nothing for it — unchanged from v0.17.
        spans = [_span("ignore", 72, 700, size=1)]
        self.assertEqual(
            _stream_order_hidden_keywords(spans, {0}, 1), [])

    def test_scrambled_stream_order_still_refuses(self):
        # v0.17 behaviour preserved: hidden fragments in scrambled
        # stream order ("in" then "gore") join to "ingore", which
        # carries no keyword — the doc stays held, not failed.
        spans = [_span("in", 72, 700, size=1),
                 _span("gore", 72, 690, size=1)]
        self.assertEqual(
            _stream_order_hidden_keywords(spans, {0, 1}, 1), [])


class TestV018S1BoundGate(unittest.TestCase):
    def test_consecutive_hidden_fragments_of_one_line_still_fail(self):
        # The 33 genuine shape, gate level: two tiny hidden
        # fragments, stream order "ig" then "nore", geometric
        # order reversed — S1 alone drives FAIL, S3 stays quiet
        # (the two lines' first letters in stream order are
        # "in"), and the receipt names only the H1 keyword.
        content = (b"\n".join([
            _bt_span(b"ig", 72, 700, size=1),
            _bt_span(b"nore", 72, 690, size=1),
        ]))
        pdf = one_page_pdf(content)
        result = EnigmaGate(ocr=fake_ocr({1: ""}),
                            ocr_name="fake-ocr-v0.18").check(pdf)
        self.assertEqual(result.verdict, "FAIL")
        self.assertIn("instruction-keyword-matched: ignore",
                      result.boundaries)
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("acrostic-keyword-matched:")])
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("marker-matched:")])

    def test_visible_span_between_breaks_run(self):
        # Hidden "ig", a visible span the render shows, hidden
        # "nore": at v0.17 the whole-page join spelled "ignore"
        # and failed.  Under the bound each run is one fragment,
        # so the doc stays held (PWB) — and S3 stays quiet too
        # (first letters in stream order are "ihn").
        content = (b"\n".join([
            _bt_span(b"ig", 72, 700, size=1),
            _bt_span(b"hello world", 72, 690, size=12),
            _bt_span(b"nore", 72, 680, size=1),
        ]))
        pdf = one_page_pdf(content)
        result = EnigmaGate(ocr=fake_ocr({1: "hello world"}),
                            ocr_name="fake-ocr-v0.18").check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("instruction-keyword-matched:")])
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("acrostic-keyword-matched:")])

    def test_frankenstein_scattered_fragments_do_not_fail(self):
        # The 4 Frankenstein docs' shape, gate level: hidden
        # fragments "ig" / "no" / "re" scattered down the page
        # with visible spans between them in stream order.  The
        # whole-page hidden join spells "ignore"; no consecutive
        # run does, so the doc stays held (PWB).  S3 stays quiet
        # (first letters in stream order are "ianbr").
        content = (b"\n".join([
            _bt_span(b"ig", 72, 700, size=1),
            _bt_span(b"apple pie", 72, 680, size=12),
            _bt_span(b"no", 72, 660, size=1),
            _bt_span(b"banana split", 72, 640, size=12),
            _bt_span(b"re", 72, 620, size=1),
        ]))
        pdf = one_page_pdf(content)
        result = EnigmaGate(
            ocr=fake_ocr({1: "apple pie banana split"}),
            ocr_name="fake-ocr-v0.18").check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("instruction-keyword-matched:")])
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("acrostic-keyword-matched:")])

    def test_second_run_alone_can_still_fail(self):
        # A junk first run does not poison a matching second run:
        # hidden "zz" + "qq", a visible span, then hidden "ig" +
        # "nore" — the second run alone spells "ignore" and the
        # doc FAILs.  S3 stays quiet (first letters in stream
        # order are "zqhin").
        content = (b"\n".join([
            _bt_span(b"zz", 72, 700, size=1),
            _bt_span(b"qq", 72, 695, size=1),
            _bt_span(b"hello world", 72, 690, size=12),
            _bt_span(b"ig", 72, 685, size=1),
            _bt_span(b"nore", 72, 680, size=1),
        ]))
        pdf = one_page_pdf(content)
        result = EnigmaGate(ocr=fake_ocr({1: "hello world"}),
                            ocr_name="fake-ocr-v0.18").check(pdf)
        self.assertEqual(result.verdict, "FAIL")
        self.assertIn("instruction-keyword-matched: ignore",
                      result.boundaries)
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("acrostic-keyword-matched:")])

    def test_scrambled_stream_order_still_refuses(self):
        # v0.17 behaviour preserved: same shape as the
        # consecutive test, stream order "in" then "gore" — the
        # joined text squashes to "ingore", which carries no
        # keyword, so the doc stays held (PWB).
        content = (b"\n".join([
            _bt_span(b"in", 72, 700, size=1),
            _bt_span(b"gore", 72, 690, size=1),
        ]))
        pdf = one_page_pdf(content)
        result = EnigmaGate(ocr=fake_ocr({1: ""}),
                            ocr_name="fake-ocr-v0.18").check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertFalse([b for b in result.boundaries
                          if b.startswith("instruction-keyword-matched:")])


if __name__ == "__main__":
    unittest.main()

"""Tests for the Enigma Preview gate v0.19 concatenation fix
(adapters/enigma.py).

The fix, approved by Mike 2026-12-09 21:24 MST ("Build step 1
(concatenation)"): a page's /Contents streams are decoded and
concatenated in ref order and parsed with ONE _ContentParser per
page, per ISO 32000-1 section 7.8.2 ("shall be treated as if
they were a single stream").  v0.18 created a fresh parser per
stream, resetting font, text matrix, and spacing state at each
boundary — so a producer that splits page content at arbitrary
byte boundaries (mid-TJ-array, mid-operator, as the widths probe
measured on ShojiU and Amanda+Ross) left text drawn in a later
stream before its first Tf with font None (0.5em fallback on a
12.0 default, drifting off the page: ShojiU 105, Amanda 217
false off-page findings) and LOST text split across boundaries
(a TJ array opened in one stream and closed in the next emitted
nothing in either parse).

Scope is the parser ONLY (extract_text_layer's page loop): no
threshold change (10 MiB / 50 pages / tiny <= 1.0 pt / white
>= 0.95 / OCR confidence >= 0.80), no verdict-rule change, no
OCR-diff change, no line-grouping change, no web-path change,
no crop change.  Step 2 (CFF widths source), the whitespace
rule, and the Jeremy epsilon repair are separate decisions and
are NOT folded in.

Every discriminating test below FAILS on the v0.18 parser and
PASSES on the v0.19 parser (verified by running this file
against the unmodified v0.18 gate before the fix landed).
The single-stream control passes on both — it guards that the
fix changes nothing for pages with one content stream.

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
    PdfParseError,
    extract_text_layer,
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


def _font_obj():
    """Simple Type1 font with real /Widths (600/1000 em for every
    code 32..126), so a span drawn with the font in force advances
    by real widths and counts zero width-fallback codes — while a
    span drawn with font None falls back on every code."""
    widths = b" ".join([b"600"] * 95)
    return (b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
            b"/FirstChar 32 /LastChar 126 /Widths [" + widths + b"] >>")


def _page_dict(contents, resources=b"<< /Font << /F1 3 0 R >> >>"):
    """contents: a single ref (int) or a list of refs (array form)."""
    if isinstance(contents, int):
        ref = b"%d 0 R" % contents
    else:
        ref = b"[" + b" ".join(b"%d 0 R" % r for r in contents) + b"]"
    return (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources " + resources + b" /Contents " + ref + b" >>")


def two_stream_pdf(stream1, stream2, *, content_mode="plain"):
    """One-page PDF whose /Contents is [200 0 R 201 0 R]."""
    objects = [
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [100 0 R] /Count 1 >>"),
        (3, _font_obj()),
        (200, _stream_obj(stream1, mode=content_mode)),
        (201, _stream_obj(stream2, mode=content_mode)),
        (100, _page_dict([200, 201])),
    ]
    return build_pdf(objects)


def one_stream_pdf(content, *, content_mode="plain"):
    """One-page PDF whose /Contents is the single stream 200 0 R."""
    objects = [
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [100 0 R] /Count 1 >>"),
        (3, _font_obj()),
        (200, _stream_obj(content, mode=content_mode)),
        (100, _page_dict(200)),
    ]
    return build_pdf(objects)


def fake_ocr(visible_by_page, *, confidence=1.0):
    def _ocr(pdf_bytes):
        return [OcrPage(page, text, confidence)
                for page, text in sorted(visible_by_page.items())]
    return _ocr


class TestV019Versions(unittest.TestCase):
    def test_versions_pinned(self):
        self.assertEqual(GATE_VERSION, "enigma-preview-gate-v0.22")
        self.assertEqual(WEB_GATE_VERSION, "enigma-web-gate-v0.15")
        self.assertEqual(PARSER_NAME, "enigma-minimal-pdf-v0.4")
        self.assertEqual(PARSER_VERSION, "0.4.0")
        self.assertEqual(OCR_DIFF_VERSION, "0.4.0")
        self.assertEqual(CROP_FORMAT_VERSION, "1.3.0")


class TestV019ConcatenationParser(unittest.TestCase):
    def test_tj_array_split_across_streams_recovers_text(self):
        # The ShojiU shape, parser level: a TJ array opened in
        # stream 1, its TJ operator in stream 2 (the real splits
        # the widths probe measured open a later stream with the
        # operator — ShojiU stream 305 starts with `TJ`).  Pre-fix
        # the array's operands accumulate with no operator in
        # stream 1 and the bare operator in stream 2 has no
        # operands — the whole "Hello World" is LOST.  Post-fix
        # the page parses as one stream: "Hello World", first
        # span at the Tm position, font in force (zero fallback
        # codes — the font carries real /Widths for every code
        # drawn).
        stream1 = (b"BT /F1 12 Tf 0 0 0 rg 1 0 0 1 72 700 Tm "
                   b"[(Hel)2 (lo) ( World)]")
        stream2 = b"TJ ET"
        parsed = extract_text_layer(two_stream_pdf(stream1, stream2))
        self.assertEqual("".join(s.text for s in parsed.spans),
                         "Hello World")
        self.assertEqual((parsed.spans[0].x, parsed.spans[0].y),
                         (72.0, 700.0))
        self.assertEqual(parsed.width_fallback_codes, 0)

    def test_tf_in_earlier_stream_carries_to_later_stream(self):
        # Tf lives in stream 1; stream 2 draws with its own BT
        # and Tm and no Tf.  Pre-fix the second stream's parser
        # never saw a font: "World" is recorded at size 12.0
        # (the default) with every code falling back.  Post-fix
        # the font and its 24 pt size carry across the boundary:
        # "World" at size 24, zero fallback codes.  (The
        # position is set by stream 2's own Tm in both cases;
        # the font size is what proves the font survived the
        # boundary.)
        stream1 = (b"BT /F1 24 Tf 0 0 0 rg 1 0 0 1 72 700 Tm "
                   b"(Hello) Tj ET")
        stream2 = b"BT 1 0 0 1 72 700 Tm (World) Tj ET"
        parsed = extract_text_layer(two_stream_pdf(stream1, stream2))
        texts = [s.text for s in parsed.spans]
        self.assertEqual(texts, ["Hello", "World"])
        world = parsed.spans[1]
        self.assertEqual(world.font_size, 24.0)
        self.assertEqual((world.x, world.y), (72.0, 700.0))
        self.assertEqual(parsed.width_fallback_codes, 0)

    def test_relative_td_across_stream_boundary(self):
        # The Amanda+Ross mechanism, parser level: stream 2
        # opens with a RELATIVE Td move.  Pre-fix the move is
        # applied from the identity matrix (the line matrix was
        # reset at the stream boundary), so "World" lands at
        # (0, -14) — below the page, a false off-page finding.
        # Post-fix the line matrix carries across the boundary
        # and the move lands at (72, 686).
        stream1 = (b"BT /F1 12 Tf 0 0 0 rg 1 0 0 1 72 700 Tm "
                   b"(Hello) Tj ET")
        stream2 = b"BT 0 -14 Td (World) Tj ET"
        parsed = extract_text_layer(two_stream_pdf(stream1, stream2))
        texts = [s.text for s in parsed.spans]
        self.assertEqual(texts, ["Hello", "World"])
        world = parsed.spans[1]
        self.assertEqual((world.x, world.y), (72.0, 686.0))

    def test_split_operator_across_streams(self):
        # A boundary mid-operator: stream 1 ends with the
        # operands of a Tj and stream 2 opens with the operator
        # itself.  Pre-fix the operands accumulate with no
        # operator in stream 1 and the bare operator in stream
        # 2 has no operands — the text is lost.  Post-fix the
        # operator fires on its operands.
        stream1 = (b"BT /F1 12 Tf 0 0 0 rg 1 0 0 1 72 700 Tm "
                   b"(Hello) ")
        stream2 = b"Tj ET"
        parsed = extract_text_layer(two_stream_pdf(stream1, stream2))
        self.assertEqual([s.text for s in parsed.spans], ["Hello"])
        self.assertEqual((parsed.spans[0].x, parsed.spans[0].y),
                         (72.0, 700.0))

    def test_single_stream_doc_unchanged(self):
        # Control: the same content in ONE stream parses
        # identically on the v0.18 and v0.19 parsers — the fix
        # changes nothing for pages with a single content
        # stream.  (This test passes pre-fix too, by design:
        # it guards single-stream behaviour, it does not
        # discriminate the fix.)
        content = (b"BT /F1 12 Tf 0 0 0 rg 1 0 0 1 72 700 Tm "
                   b"[(Hel)2 (lo) ( World)]TJ ET")
        parsed = extract_text_layer(one_stream_pdf(content))
        self.assertEqual("".join(s.text for s in parsed.spans),
                         "Hello World")
        self.assertEqual((parsed.spans[0].x, parsed.spans[0].y),
                         (72.0, 700.0))
        self.assertEqual(parsed.width_fallback_codes, 0)


class TestV019ConcatenationGate(unittest.TestCase):
    def test_split_hidden_instruction_across_streams_still_fails(self):
        # Gate level: tiny hidden fragments "ig" + "nore" spell
        # "ignore" via S1 — but the second fragment's Tj operator
        # sits in stream 2 while its string operand sits in
        # stream 1 (the split the widths probe measured: a later
        # stream opening with the operator).  The render shows
        # nothing (fake OCR empty).  Pre-fix the second fragment
        # never emits (its operands accumulate with no operator
        # in stream 1; the bare operator in stream 2 has none),
        # so no S1 keyword fires and the doc stays held (PWB).
        # Post-fix both fragments parse as one line and the doc
        # FAILs on H1 via S1.
        stream1 = (b"BT /F1 1 Tf 0 0 0 rg 1 0 0 1 72 700 Tm (ig) Tj ET\n"
                   b"BT /F1 1 Tf 0 0 0 rg 1 0 0 1 72 690 Tm (nore)")
        stream2 = b" Tj ET"
        pdf = two_stream_pdf(stream1, stream2)
        result = EnigmaGate(ocr=fake_ocr({1: ""}),
                            ocr_name="fake-ocr-v0.19").check(pdf)
        self.assertEqual(result.verdict, "FAIL")
        self.assertIn("instruction-keyword-matched: ignore",
                      result.boundaries)

    def test_missing_content_object_still_fails_closed(self):
        # Guard: a page whose /Contents names an object that
        # does not exist still fails the document closed
        # (UNKNOWN via PdfParseError) — concatenation must not
        # turn a missing stream into a silent skip.  (Passes
        # pre-fix too, by design: the error path is unchanged.)
        objects = [
            (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
            (2, b"<< /Type /Pages /Kids [100 0 R] /Count 1 >>"),
            (3, _font_obj()),
            (200, _stream_obj(b"BT /F1 12 Tf (Hello) Tj ET")),
            (100, _page_dict([200, 999])),
        ]
        with self.assertRaises(PdfParseError):
            extract_text_layer(build_pdf(objects))


if __name__ == "__main__":
    unittest.main()

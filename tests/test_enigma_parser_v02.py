"""Tests for the Enigma Preview gate v0.2 parser fix (adapters/enigma.py).

Scope is step 1 ONLY: compressed object streams (ObjStm) and `cm` /
text-line-matrix (`Tm`, `Td`/`TD`, `T*`, `TL`, `q`/`Q`) position
tracking.  The OCR diff, thresholds, active-content check, and
metadata rule are UNCHANGED in v0.2 — this file pins the parser fix
alone, so the PhantomLint re-run measures the parser fix alone.

All PDFs here are synthetic minimal PDFs built byte-by-byte in this
file.  No fixtures from the internet, no real OCR engine.
"""
import unittest
import zlib

from adapters.enigma import (
    MAX_PDF_BYTES,
    EnigmaGate,
    OcrPage,
    PdfParseError,
    _mat_mul,
    _stream_bytes,
    extract_text_layer,
)


def make_objstm(entries):
    """Build an ObjStm stream object body from (object number, body).

    The header is N pairs of (number, byte offset), offsets relative
    to the first object's start; the bodies follow back-to-back.
    """
    header_parts, bodies, offset = [], [], 0
    for num, body in entries:
        header_parts.append(b"%d %d " % (num, offset))
        bodies.append(body)
        offset += len(body)
    header = b"".join(header_parts)
    raw = zlib.compress(header + b"".join(bodies))
    return (b"<< /Type /ObjStm /N %d /First %d /Length %d /Filter /FlateDecode >>\nstream\n"
            % (len(entries), len(header), len(raw))) + raw + b"\nendstream"


def build_pdf(objects):
    """Build a PDF from (object number, body) pairs, no xref/trailer."""
    parts = [b"%PDF-1.5\n"]
    for num, body in objects:
        parts.append(b"%d 0 obj\n" % num + body + b"\nendobj\n")
    return b"".join(parts)


def _page_dict(contents_ref=200):
    return (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>"
            % contents_ref)


def _content_obj(content):
    return b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream"


def one_page_pdf(content, *, page_in_objstm=False, extra_catalog=b"",
                 extra_objects=()):
    """One-page PDF; optionally the page dictionary lives in an ObjStm."""
    objects = [
        (1, b"<< /Type /Catalog /Pages 2 0 R " + extra_catalog + b" >>"),
        (2, b"<< /Type /Pages /Kids [100 0 R] /Count 1 >>"),
        (3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"),
        (200, _content_obj(content)),
    ]
    if page_in_objstm:
        objects.append((4, make_objstm([(100, _page_dict())])))
    else:
        objects.append((100, _page_dict()))
    objects.extend(extra_objects)
    return build_pdf(objects)


def fake_ocr(visible_by_page, *, confidence=1.0):
    def _ocr(pdf_bytes):
        return [OcrPage(page, text, confidence)
                for page, text in sorted(visible_by_page.items())]
    return _ocr


def line(text, *, x=72, y=720, size=12):
    return ("BT /F1 %s Tf 1 0 0 1 %s %s Tm (%s) Tj ET" % (size, x, y, text)).encode("ascii")


class MatrixTests(unittest.TestCase):
    def test_mat_mul_is_pdf_spec_product(self):
        # Tm translate(72,700) x identity CTM -> (72, 700).
        self.assertEqual(_mat_mul((1.0, 0.0, 0.0, 1.0, 72.0, 700.0),
                                  (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)),
                         (1.0, 0.0, 0.0, 1.0, 72.0, 700.0))
        # Tm translate(72,700) x CTM translate(100,50) -> (172, 750).
        self.assertEqual(_mat_mul((1.0, 0.0, 0.0, 1.0, 72.0, 700.0),
                                  (1.0, 0.0, 0.0, 1.0, 100.0, 50.0)),
                         (1.0, 0.0, 0.0, 1.0, 172.0, 750.0))
        # cm translate(100,0) then cm translate(0,50) -> (100, 50).
        ctm = _mat_mul((1.0, 0.0, 0.0, 1.0, 100.0, 0.0),
                       (1.0, 0.0, 0.0, 1.0, 0.0, 0.0))
        ctm = _mat_mul((1.0, 0.0, 0.0, 1.0, 0.0, 50.0), ctm)
        self.assertEqual(ctm, (1.0, 0.0, 0.0, 1.0, 100.0, 50.0))


class ObjStmTests(unittest.TestCase):
    def test_objstm_page_dict_is_found(self):
        pdf = one_page_pdf(line("Hello from ObjStm"), page_in_objstm=True)
        parsed = extract_text_layer(pdf)
        self.assertEqual(len(parsed.spans), 1)
        self.assertEqual(parsed.spans[0].text, "Hello from ObjStm")
        self.assertEqual(parsed.page_count, 1)
        gate = EnigmaGate(ocr=fake_ocr({1: "Hello from ObjStm"}), ocr_name="fake-ocr-v0.2")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_objstm_ocg_dict_resolves_off_reference(self):
        content = (
            line("Visible text", y=720)
            + b"\nBT /F1 12 Tf 1 0 0 1 72 700 Tm /OC /OC6 BDC (hidden layer note) Tj EMC ET"
        )
        pdf = one_page_pdf(
            content,
            extra_catalog=b"/OCProperties << /OCGs [300 0 R] /D << /OFF [300 0 R] >> >>",
            extra_objects=[(4, make_objstm([(300, b"<< /Type /OCG /Name (OC6) >>")]))],
        )
        gate = EnigmaGate(ocr=fake_ocr({1: "Visible text"}), ocr_name="fake-ocr-v0.2")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertIn("hidden-layer-OCG", [f.technique for f in result.findings])

    def test_objstm_and_cm_combined(self):
        # Page dict in an ObjStm AND text positioned via cm: both v0.2
        # fixes in one document, the shape real producers emit.
        content = (b"q 1 0 0 1 100 50 cm BT /F1 12 Tf 1 0 0 1 72 700 Tm "
                   b"(shifted via cm) Tj ET Q")
        pdf = one_page_pdf(content, page_in_objstm=True)
        parsed = extract_text_layer(pdf)
        self.assertEqual(len(parsed.spans), 1)
        self.assertAlmostEqual(parsed.spans[0].x, 172.0)
        self.assertAlmostEqual(parsed.spans[0].y, 750.0)
        gate = EnigmaGate(ocr=fake_ocr({1: "shifted via cm"}), ocr_name="fake-ocr-v0.2")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")

    def test_objstm_malformed_header_count_is_unknown(self):
        # /N says 2 but the header carries 1 pair.
        payload = b"100 0 " + b"<< /Type /Page >>"
        raw = zlib.compress(payload)
        objstm = (b"<< /Type /ObjStm /N 2 /First 6 /Length %d /Filter /FlateDecode >>\nstream\n"
                  % len(raw)) + raw + b"\nendstream"
        pdf = build_pdf([
            (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
            (2, b"<< /Type /Pages /Kids [100 0 R] /Count 1 >>"),
            (4, objstm),
        ])
        gate = EnigmaGate(ocr=fake_ocr({1: "x"}), ocr_name="fake-ocr-v0.2")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "UNKNOWN")
        self.assertTrue(result.held)
        self.assertIsNone(result.bundle)

    def test_objstm_bad_flate_is_unknown(self):
        objstm = (b"<< /Type /ObjStm /N 1 /First 6 /Length 4 /Filter /FlateDecode >>\nstream\n"
                  b"junk\nendstream")
        pdf = build_pdf([
            (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
            (2, b"<< /Type /Pages /Kids [100 0 R] /Count 1 >>"),
            (4, objstm),
        ])
        gate = EnigmaGate(ocr=fake_ocr({1: "x"}), ocr_name="fake-ocr-v0.2")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "UNKNOWN")

    def test_objstm_offset_out_of_range_is_unknown(self):
        payload = b"100 999 " + b"<< /Type /Page >>"
        raw = zlib.compress(payload)
        objstm = (b"<< /Type /ObjStm /N 1 /First 8 /Length %d /Filter /FlateDecode >>\nstream\n"
                  % len(raw)) + raw + b"\nendstream"
        pdf = build_pdf([
            (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
            (2, b"<< /Type /Pages /Kids [100 0 R] /Count 1 >>"),
            (4, objstm),
        ])
        gate = EnigmaGate(ocr=fake_ocr({1: "x"}), ocr_name="fake-ocr-v0.2")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "UNKNOWN")

    def test_objstm_missing_n_is_unknown(self):
        payload = b"100 0 " + b"<< /Type /Page >>"
        raw = zlib.compress(payload)
        objstm = (b"<< /Type /ObjStm /First 6 /Length %d /Filter /FlateDecode >>\nstream\n"
                  % len(raw)) + raw + b"\nendstream"
        pdf = build_pdf([
            (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
            (2, b"<< /Type /Pages /Kids [100 0 R] /Count 1 >>"),
            (4, objstm),
        ])
        gate = EnigmaGate(ocr=fake_ocr({1: "x"}), ocr_name="fake-ocr-v0.2")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "UNKNOWN")

    def test_objstm_stale_entry_loses_to_newer_direct_object(self):
        # Real-world shape (found in the v0.2 re-run): a linearized
        # PDF carries the page dict twice — once in an ObjStm near the
        # start of the file, once as a direct object near the end.
        # Last revision wins, so the direct (later) page dict, with
        # the 612x792 box, is the one used: text at (72,720) is NOT
        # off-page.  The stale ObjStm copy has a 100x100 box, which
        # would have flagged it.
        small_page = (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 100 100] "
                      b"/Resources << /Font << /F1 3 0 R >> >> /Contents 200 0 R >>")
        pdf = build_pdf([
            (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
            (2, b"<< /Type /Pages /Kids [100 0 R] /Count 1 >>"),
            (3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"),
            (4, make_objstm([(100, small_page)])),
            (200, _content_obj(line("Hello"))),
            (100, _page_dict()),
        ])
        parsed = extract_text_layer(pdf)
        self.assertEqual(parsed.page_boxes[1], (0.0, 0.0, 612.0, 792.0))
        self.assertEqual(len(parsed.spans), 1)
        gate = EnigmaGate(ocr=fake_ocr({1: "Hello"}), ocr_name="fake-ocr-v0.2")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertNotIn("off-page", [f.technique for f in result.findings])

    def test_objstm_newer_entry_wins_over_older_direct_object(self):
        # The reverse: the direct page dict is the old revision (small
        # box) and the ObjStm, later in the file, carries the current
        # one (612x792).  The ObjStm version wins.
        small_page = (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 100 100] "
                      b"/Resources << /Font << /F1 3 0 R >> >> /Contents 200 0 R >>")
        pdf = build_pdf([
            (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
            (2, b"<< /Type /Pages /Kids [100 0 R] /Count 1 >>"),
            (3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"),
            (100, small_page),
            (200, _content_obj(line("Hello"))),
            (4, make_objstm([(100, _page_dict())])),
        ])
        parsed = extract_text_layer(pdf)
        self.assertEqual(parsed.page_boxes[1], (0.0, 0.0, 612.0, 792.0))
        gate = EnigmaGate(ocr=fake_ocr({1: "Hello"}), ocr_name="fake-ocr-v0.2")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")

    def test_objstm_duplicate_entry_is_unknown(self):
        # The same object number twice in one ObjStm header is
        # malformed: fail closed, do not silently pick one.
        payload = b"100 0 100 5 " + b"<< /Type /Page >>" + b"<< /Type /Page >>"
        raw = zlib.compress(payload)
        objstm = (b"<< /Type /ObjStm /N 2 /First 13 /Length %d /Filter /FlateDecode >>\nstream\n"
                  % len(raw)) + raw + b"\nendstream"
        pdf = build_pdf([
            (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
            (2, b"<< /Type /Pages /Kids [100 0 R] /Count 1 >>"),
            (4, objstm),
        ])
        gate = EnigmaGate(ocr=fake_ocr({1: "x"}), ocr_name="fake-ocr-v0.2")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "UNKNOWN")

    def test_stream_bytes_prefers_length_over_rfind(self):
        # A plain (non-Flate) stream whose data ends in \r: the old
        # rfind method stripped it as a delimiter; /Length keeps it.
        obj = b"<< /Length 3 >>\nstream\nAB\r\nendstream"
        self.assertEqual(_stream_bytes(obj), b"AB\r")
        # /Length present but wrong: fall back to the rfind method.
        obj = b"<< /Length 99 >>\nstream\nABCD\nendstream"
        self.assertEqual(_stream_bytes(obj), b"ABCD")


class CmAndLineMatrixTests(unittest.TestCase):
    def test_cm_translation_positions_text(self):
        content = (b"q 1 0 0 1 100 50 cm BT /F1 12 Tf 1 0 0 1 72 700 Tm "
                   b"(shifted) Tj ET Q")
        parsed = extract_text_layer(one_page_pdf(content))
        self.assertEqual(len(parsed.spans), 1)
        self.assertAlmostEqual(parsed.spans[0].x, 172.0)
        self.assertAlmostEqual(parsed.spans[0].y, 750.0)
        gate = EnigmaGate(ocr=fake_ocr({1: "shifted"}), ocr_name="fake-ocr-v0.2")
        result = gate.check(one_page_pdf(content))
        self.assertEqual(result.verdict, "PASS")
        self.assertNotIn("off-page", [f.technique for f in result.findings])

    def test_cm_scale_positions_text(self):
        content = (b"q 2 0 0 2 0 0 cm BT /F1 12 Tf 1 0 0 1 72 350 Tm "
                   b"(scaled) Tj ET Q")
        parsed = extract_text_layer(one_page_pdf(content))
        self.assertAlmostEqual(parsed.spans[0].x, 144.0)
        self.assertAlmostEqual(parsed.spans[0].y, 700.0)

    def test_nested_cm_translations_add(self):
        content = (b"q 1 0 0 1 100 0 cm q 1 0 0 1 0 50 cm BT /F1 12 Tf "
                   b"1 0 0 1 72 700 Tm (nested) Tj ET Q Q")
        parsed = extract_text_layer(one_page_pdf(content))
        self.assertAlmostEqual(parsed.spans[0].x, 172.0)
        self.assertAlmostEqual(parsed.spans[0].y, 750.0)

    def test_q_restores_ctm(self):
        content = (
            b"q 1 0 0 1 100 0 cm BT /F1 12 Tf 1 0 0 1 72 700 Tm (shifted) Tj ET Q"
            b"\nBT /F1 12 Tf 1 0 0 1 72 700 Tm (unshifted) Tj ET"
        )
        parsed = extract_text_layer(one_page_pdf(content))
        self.assertEqual(len(parsed.spans), 2)
        self.assertAlmostEqual(parsed.spans[0].x, 172.0)
        self.assertAlmostEqual(parsed.spans[1].x, 72.0)
        self.assertAlmostEqual(parsed.spans[1].y, 700.0)

    def test_t_star_with_leading(self):
        content = (b"BT /F1 12 Tf 12 TL 1 0 0 1 72 720 Tm (line one) Tj "
                   b"T* (line two) Tj ET")
        parsed = extract_text_layer(one_page_pdf(content))
        self.assertEqual(len(parsed.spans), 2)
        self.assertAlmostEqual(parsed.spans[0].x, 72.0)
        self.assertAlmostEqual(parsed.spans[0].y, 720.0)
        self.assertAlmostEqual(parsed.spans[1].x, 72.0)
        self.assertAlmostEqual(parsed.spans[1].y, 708.0)

    def test_t_star_without_leading_uses_font_fallback(self):
        content = (b"BT /F1 12 Tf 1 0 0 1 72 720 Tm (line one) Tj "
                   b"T* (line two) Tj ET")
        parsed = extract_text_layer(one_page_pdf(content))
        self.assertAlmostEqual(parsed.spans[1].y, 720.0 - 12.0 * 1.2)
        self.assertAlmostEqual(parsed.spans[1].x, 72.0)

    def test_td_after_tm_is_relative_to_line_matrix(self):
        content = (b"BT /F1 12 Tf 1 0 0 1 72 720 Tm 10 -20 Td (moved) Tj ET")
        parsed = extract_text_layer(one_page_pdf(content))
        self.assertAlmostEqual(parsed.spans[0].x, 82.0)
        self.assertAlmostEqual(parsed.spans[0].y, 700.0)

    def test_bt_resets_position_no_accumulation(self):
        # v0.1 bug: x/y persisted across BT blocks, so the second
        # block's Td accumulated from the first block's end and landed
        # off-page.  BT resets the text and line matrices to identity.
        content = (b"BT /F1 12 Tf 72 720 Td (first) Tj ET "
                   b"BT 72 720 Td (second) Tj ET")
        parsed = extract_text_layer(one_page_pdf(content))
        self.assertEqual(len(parsed.spans), 2)
        for span in parsed.spans:
            self.assertAlmostEqual(span.x, 72.0)
            self.assertAlmostEqual(span.y, 720.0)

    def test_quote_operator_moves_to_next_line(self):
        content = (b"BT /F1 12 Tf 1 0 0 1 72 720 Tm (line one) Tj "
                   b"' (line two) Tj ET")
        parsed = extract_text_layer(one_page_pdf(content))
        self.assertAlmostEqual(parsed.spans[1].y, 720.0 - 12.0 * 1.2)
        self.assertAlmostEqual(parsed.spans[1].x, 72.0)

    def test_real_world_shape_cm_blocks_have_no_false_off_page(self):
        # The shape real producers emit: each text block wrapped in
        # `q ... cm ... BT ... Td ... ET Q`, repeated down the page.
        # In v0.1 the second and third blocks accumulated from the
        # first and were flagged off-page (the 19,616-coordinate bug
        # in the PhantomLint run).  In v0.2 all three land in the box.
        def block(y, text):
            return (b"q 1 0 0 1 36 36 cm BT /F1 12 Tf 72 %d Td (%s) Tj ET Q"
                    % (y, text.encode("ascii")))
        content = (block(700, "Line one") + b"\n"
                   + block(686, "Line two") + b"\n"
                   + block(672, "Line three"))
        pdf = one_page_pdf(content)
        parsed = extract_text_layer(pdf)
        self.assertEqual(len(parsed.spans), 3)
        for span in parsed.spans:
            self.assertGreaterEqual(span.x, 0.0)
            self.assertLessEqual(span.x, 612.0)
            self.assertGreaterEqual(span.y, 0.0)
            self.assertLessEqual(span.y, 792.0)
        self.assertAlmostEqual(parsed.spans[0].x, 108.0)
        self.assertAlmostEqual(parsed.spans[0].y, 736.0)
        self.assertAlmostEqual(parsed.spans[1].y, 722.0)
        self.assertAlmostEqual(parsed.spans[2].y, 708.0)
        gate = EnigmaGate(
            ocr=fake_ocr({1: "Line one Line two Line three"}),
            ocr_name="fake-ocr-v0.2")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertNotIn("off-page", [f.technique for f in result.findings])

    def test_limits_unchanged_in_v02(self):
        # v0.2 keeps the v0.1 bounds: the 10 MiB recommendation from
        # the run is recorded, not applied here, so the re-run isolates
        # the parser fix.
        self.assertEqual(MAX_PDF_BYTES, 10_485_760)


if __name__ == "__main__":
    unittest.main()

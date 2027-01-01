"""Tests for the Enigma Preview gate v0.16 real-width advance fix
(adapters/enigma.py).

Scope is the text-advance model ONLY: a span now advances by the
sum of its font's real glyph widths (/Widths for simple fonts, /W
for composite fonts), with each TJ number applied as
-number/1000 * font size and Tc/Tw/Tz applied per ISO 32000-1
§9.4.4.  A font with no usable widths falls back to the v0.1
0.5 * font-size approximation and counts toward
width_fallback_codes, surfaced as one boundary.  Thresholds
(10 MiB / 50 pages), verdict rules, OCR diff (except the
line-grouping column split, which now measures the real span end
instead of the v0.1 estimate), measured geometry, var()
resolution, the web path, and the evidence-crop code are UNCHANGED
in v0.16 — this file pins the advance alone, so the re-runs measure
the advance alone.  The real acceptance test is the PhantomLint
112 + CrackedPDFs 2,919 re-run on the Dev VM: the 667 advance-drift
off-page findings collapse to ~0 while the 366 genuine ones stay
byte-identical.

All PDFs here are synthetic minimal PDFs built byte-by-byte in
this file.  No fixtures from the internet, no real OCR engine.
"""
import unittest
import zlib

from adapters.enigma import (
    GATE_VERSION,
    MAX_PAGES,
    MAX_PDF_BYTES,
    OCR_DIFF_VERSION,
    PARSER_NAME,
    PARSER_VERSION,
    EnigmaGate,
    OcrPage,
    TextSpan,
    _FontInfo,
    _OcrWordIndex,
    _attach_widths,
    _group_lines,
    _parse_cid_widths,
    _resolve_number_array,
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


def _test_widths():
    """95 widths for codes 32..126: space 250, 'a'/'b' 400, rest 500.

    At 12 pt: 'a' advances 4.8 pt, a 5-letter "aaaaa" span 24.0 pt,
    a space 3.0 pt — all exact enough to pin the advance model
    against the v0.1 0.5 * 12 = 6.0 pt/char.
    """
    widths = [500] * 95
    widths[0] = 250   # space
    widths[65] = 400  # 'a'
    widths[66] = 400  # 'b'
    return widths


def widths_font(widths=None, *, first_char=32):
    """A Type1 font dict with an inline /Widths array."""
    if widths is None:
        widths = _test_widths()
    arr = b" ".join(str(int(w)).encode("ascii") for w in widths)
    last = first_char + len(widths) - 1
    return (b"<< /Type /Font /Subtype /Type1 /BaseFont /Test "
            b"/FirstChar %d /LastChar %d /Widths [%s] >>"
            % (first_char, last, arr))


def widths_pdf(content, *, widths=None, first_char=32):
    """One-page PDF whose /F1 is a Type1 font with /Widths."""
    resources = b"<< /Font << /F1 4 0 R >> >>"
    return one_page_pdf(content, resources=resources,
                        extra_objects=[(4, widths_font(widths,
                                                       first_char=first_char))])


def make_cmap(entries, *, code_len=1):
    """A /ToUnicode CMap stream object (Flate-compressed).

    entries: (code int, unicode int) bfchar pairs.
    codespace is <00>-<FF> for code_len 1, <0000>-<FFFF> for 2.
    """
    fmt = "%%0%dX" % (code_len * 2)
    cs = b"<00> <FF>" if code_len == 1 else b"<0000> <FFFF>"
    text = (b"/CIDInit /ProcSet findresource begin\n12 dict begin\nbegincmap\n"
            b"/CIDSystemInfo << /Registry (Test) /Ordering (Test) /Supplement 0 >> def\n"
            b"/CMapName /Test def\n/CMapType 2 def\n"
            b"1 begincodespacerange\n" + cs + b"\nendcodespacerange\n"
            b"%d beginbfchar\n" % len(entries))
    for code, dst in entries:
        text += (("<" + fmt + "> <%04X>\n") % (code, dst)).encode("ascii")
    text += (b"endbfchar\nendcmap\nCMapName currentdict /CMap "
             b"defineresource pop\nend\nend\n")
    raw = zlib.compress(text)
    return (b"<< /Length %d /Filter /FlateDecode >>\nstream\n" % len(raw)
            ) + raw + b"\nendstream"


class TestV016Versions(unittest.TestCase):
    def test_versions_pinned(self):
        self.assertEqual(GATE_VERSION, "enigma-preview-gate-v0.22")
        self.assertEqual(WEB_GATE_VERSION, "enigma-web-gate-v0.15")
        self.assertEqual(PARSER_NAME, "enigma-minimal-pdf-v0.4")
        self.assertEqual(PARSER_VERSION, "0.4.0")
        self.assertEqual(OCR_DIFF_VERSION, "0.4.0")
        self.assertEqual(CROP_FORMAT_VERSION, "1.3.0")


class TestRealWidthAdvance(unittest.TestCase):
    def test_long_tj_array_tail_stays_on_page(self):
        # The 2507.06185v1 shape: one long TJ array of 20 "aaaaa"
        # strings at 12 pt.  Real advance is 24.0 pt per string
        # (5 x 400/1000 x 12), so the tail ends at x = 552.0,
        # on the page.  Under the v0.1 model (30.0 pt per string)
        # the tail ends at 672.0 — off-page, the false finding
        # class the probe proved (68/68 on 2507).
        content = (b"BT /F1 12 Tf 1 0 0 1 72 720 Tm ["
                   + b" ".join(b"(aaaaa)" for _ in range(20))
                   + b"] TJ ET")
        pdf = widths_pdf(content)
        parsed = extract_text_layer(pdf)
        self.assertEqual(len(parsed.spans), 20)
        self.assertAlmostEqual(parsed.spans[1].x, 96.0, places=6)
        self.assertAlmostEqual(parsed.spans[19].x, 528.0, places=6)
        self.assertAlmostEqual(parsed.spans[19].end_x, 552.0, places=6)
        self.assertEqual(parsed.width_fallback_codes, 0)
        gate = EnigmaGate(ocr=fake_ocr({1: " ".join(["aaaaa"] * 20)}),
                          ocr_name="fake-ocr-v0.16")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertFalse(any(f.technique == "off-page"
                             for f in result.findings))

    def test_tj_numbers_applied(self):
        # [(aa) -500 (aa) 500 (aa)]: the -500 kern moves the next
        # string +6.0 pt (500/1000 x 12), the +500 moves it -6.0.
        # "aa" itself advances 9.6 pt (2 x 400/1000 x 12).
        content = (b"BT /F1 12 Tf 1 0 0 1 72 720 Tm "
                   b"[(aa) -500 (aa) 500 (aa)] TJ ET")
        parsed = extract_text_layer(widths_pdf(content))
        self.assertEqual(len(parsed.spans), 3)
        self.assertAlmostEqual(parsed.spans[0].x, 72.0, places=6)
        self.assertAlmostEqual(parsed.spans[1].x, 87.6, places=6)
        self.assertAlmostEqual(parsed.spans[2].x, 91.2, places=6)

    def test_no_widths_falls_back_with_boundary(self):
        # The default Helvetica font carries no /Widths: the old
        # model applies (30.0 pt per "aaaaa") and the tail crosses
        # the page edge exactly as v0.15 measured — but now the
        # fallback is recorded, not silent.
        content = (b"BT /F1 12 Tf 1 0 0 1 72 720 Tm ["
                   + b" ".join(b"(aaaaa)" for _ in range(20))
                   + b"] TJ ET")
        pdf = one_page_pdf(content)
        parsed = extract_text_layer(pdf)
        self.assertEqual(len(parsed.spans), 20)
        self.assertAlmostEqual(parsed.spans[1].x, 102.0, places=6)
        self.assertAlmostEqual(parsed.spans[19].x, 642.0, places=6)
        self.assertEqual(parsed.width_fallback_codes, 100)
        gate = EnigmaGate(ocr=fake_ocr({1: " ".join(["aaaaa"] * 20)}),
                          ocr_name="fake-ocr-v0.16")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertTrue(any(f.technique == "off-page"
                            for f in result.findings))
        self.assertTrue(any(b.startswith("advance-width-fallback: 100")
                            for b in result.boundaries))

    def test_missing_code_falls_back_per_code(self):
        # /Widths names only 'A' (code 65): 'B' and 'C' fall back
        # per code to 500 (6.0 pt at 12 pt) and count, while 'A'
        # advances on its real width (4.8 pt).
        content = (b"BT /F1 12 Tf 1 0 0 1 72 720 Tm (AB) Tj (C) Tj ET")
        pdf = widths_pdf(content, widths=[400], first_char=65)
        parsed = extract_text_layer(pdf)
        self.assertEqual(len(parsed.spans), 2)
        self.assertAlmostEqual(parsed.spans[1].x, 82.8, places=6)
        self.assertEqual(parsed.width_fallback_codes, 2)

    def test_widths_indirect_array_resolves(self):
        # /Widths as an indirect reference to an array object.
        content = (b"BT /F1 12 Tf 1 0 0 1 72 720 Tm (aa) Tj (aa) Tj ET")
        arr = b" ".join(str(int(w)).encode("ascii") for w in _test_widths())
        font = (b"<< /Type /Font /Subtype /Type1 /BaseFont /Test "
                b"/FirstChar 32 /LastChar 126 /Widths 5 0 R >>")
        pdf = one_page_pdf(
            content, resources=b"<< /Font << /F1 4 0 R >> >>",
            extra_objects=[(4, font), (5, b"[" + arr + b"]")])
        parsed = extract_text_layer(pdf)
        self.assertAlmostEqual(parsed.spans[1].x, 81.6, places=6)
        self.assertEqual(parsed.width_fallback_codes, 0)


class TestSpacingOperators(unittest.TestCase):
    def test_tc_adds_per_glyph(self):
        # Tc 2: every glyph advances an extra 2 pt (text-space
        # units, not scaled by font size): "aa" is
        # 2 x (4.8 + 2) = 13.6 pt.
        content = (b"BT /F1 12 Tf 2 Tc 1 0 0 1 72 720 Tm "
                   b"(aa) Tj (aa) Tj ET")
        parsed = extract_text_layer(widths_pdf(content))
        self.assertAlmostEqual(parsed.spans[1].x, 85.6, places=6)

    def test_tw_adds_per_space_only(self):
        # Tw 1: the space in "a " advances an extra 1 pt
        # (3.0 + 1 = 4.0); the 'a' does not (4.8).  Total 8.8.
        content = (b"BT /F1 12 Tf 1 Tw 1 0 0 1 72 720 Tm "
                   b"(a ) Tj (a) Tj ET")
        parsed = extract_text_layer(widths_pdf(content))
        self.assertAlmostEqual(parsed.spans[1].x, 80.8, places=6)

    def test_tz_scales_advance(self):
        # Tz 50: the horizontal advance halves — "aa" is 4.8 pt.
        content = (b"BT /F1 12 Tf 50 Tz 1 0 0 1 72 720 Tm "
                   b"(aa) Tj (aa) Tj ET")
        parsed = extract_text_layer(widths_pdf(content))
        self.assertAlmostEqual(parsed.spans[1].x, 76.8, places=6)

    def test_dquote_sets_spacing(self):
        # `"`: operands aw ac string — Tw 2, Tc 3, then T* + Tj.
        # The next line starts at (72, 705.6); "aa" advances
        # 2 x (4.8 + 3) = 15.6 pt.
        content = (b"BT /F1 12 Tf 1 0 0 1 72 720 Tm "
                   b"2 3 (aa) \" (aa) Tj ET")
        parsed = extract_text_layer(widths_pdf(content))
        self.assertEqual(len(parsed.spans), 2)
        self.assertAlmostEqual(parsed.spans[0].x, 72.0, places=6)
        self.assertAlmostEqual(parsed.spans[0].y, 705.6, places=6)
        self.assertAlmostEqual(parsed.spans[1].x, 87.6, places=6)
        self.assertAlmostEqual(parsed.spans[1].y, 705.6, places=6)

    def test_q_restores_spacing(self):
        # Tc 5 inside q, restored to Tc 2 by Q: the first "aa"
        # advances 2 x (4.8 + 5) = 19.6 pt.
        content = (b"BT /F1 12 Tf 2 Tc 1 0 0 1 72 720 Tm "
                   b"q 5 Tc (aa) Tj Q (aa) Tj ET")
        parsed = extract_text_layer(widths_pdf(content))
        self.assertAlmostEqual(parsed.spans[1].x, 91.6, places=6)


class TestCidWidths(unittest.TestCase):
    def test_parse_cid_widths(self):
        widths = _parse_cid_widths(b"0 [400 500] 2 5 600 10 [300]")
        self.assertEqual(widths, {0: 400.0, 1: 500.0, 2: 600.0, 3: 600.0,
                                  4: 600.0, 5: 600.0, 10: 300.0})
        # A range wider than 10,000 CIDs is skipped, not expanded.
        widths = _parse_cid_widths(b"0 20000 600")
        self.assertEqual(widths, {})

    def test_resolve_number_array_indirect(self):
        body = b"<< /Widths 9 0 R >>"
        objects = {9: b"[100 200 300]"}
        self.assertEqual(_resolve_number_array(body, b"Widths", objects),
                         [100.0, 200.0, 300.0])
        self.assertIsNone(_resolve_number_array(b"<< >>", b"Widths", {}))
        self.assertIsNone(_resolve_number_array(
            b"<< /Widths 9 0 R >>", b"Widths", {}))

    def test_type0_widths_end_to_end(self):
        # Type0 font, /ToUnicode CMap 0x41->'A' 0x42->'B', descendant
        # CIDFont /W [65 [400 400]] /DW 700.  <4142> advances
        # 2 x 400/1000 x 12 = 9.6 pt.
        cmap = make_cmap([(0x41, 0x41), (0x42, 0x42), (0x43, 0x43)])
        font = (b"<< /Type /Font /Subtype /Type0 /BaseFont /Test "
                b"/Encoding /Identity-H /DescendantFonts [4 0 R] "
                b"/ToUnicode 6 0 R >>")
        desc = (b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /Test "
                b"/CIDSystemInfo << /Registry (Test) /Ordering (Test) "
                b"/Supplement 0 >> /DW 700 /W [65 [400 400]] >>")
        pdf = one_page_pdf(
            b"BT /F1 12 Tf 1 0 0 1 72 720 Tm <4142> Tj <4142> Tj ET",
            resources=b"<< /Font << /F1 3 0 R >> >>",
            extra_objects=[(3, font), (4, desc), (6, cmap)])
        parsed = extract_text_layer(pdf)
        self.assertEqual(len(parsed.spans), 2)
        self.assertEqual(parsed.spans[0].text, "AB")
        self.assertAlmostEqual(parsed.spans[1].x, 81.6, places=6)
        self.assertEqual(parsed.width_fallback_codes, 0)

    def test_cid_default_width_not_a_fallback(self):
        # Code 0x43 ('C') is not in /W, so it advances on /DW 700
        # (8.4 pt) — a usable width, not a fallback.
        cmap = make_cmap([(0x41, 0x41), (0x42, 0x42), (0x43, 0x43)])
        font = (b"<< /Type /Font /Subtype /Type0 /BaseFont /Test "
                b"/Encoding /Identity-H /DescendantFonts [4 0 R] "
                b"/ToUnicode 6 0 R >>")
        desc = (b"<< /Type /Font /Subtype /CIDFontType2 /BaseFont /Test "
                b"/CIDSystemInfo << /Registry (Test) /Ordering (Test) "
                b"/Supplement 0 >> /DW 700 /W [65 [400 400]] >>")
        pdf = one_page_pdf(
            b"BT /F1 12 Tf 1 0 0 1 72 720 Tm <414243> Tj ET",
            resources=b"<< /Font << /F1 3 0 R >> >>",
            extra_objects=[(3, font), (4, desc), (6, cmap)])
        parsed = extract_text_layer(pdf)
        self.assertEqual(parsed.spans[0].text, "ABC")
        self.assertAlmostEqual(parsed.spans[0].end_x, 90.0, places=6)
        self.assertEqual(parsed.width_fallback_codes, 0)

    def test_attach_widths_type3_differences(self):
        # A Type3 Differences font with /Widths resolves the same
        # way (unit-level: _attach_widths does not run the
        # CharProc check — that gate lives in font resolution).
        font_body = (b"<< /Type /Font /Subtype /Type3 /BaseFont /T "
                     b"/FirstChar 65 /LastChar 66 /Widths [400 500] "
                     b"/Encoding << /Differences [65 /A 66 /B] "
                     b"/Type /Encoding >> >>")
        info = _FontInfo(kind="differences", mapping={65: "A", 66: "B"})
        info = _attach_widths(info, font_body, {})
        self.assertEqual(info.widths, {65: 400.0, 66: 500.0})


class TestLineGroupingEndX(unittest.TestCase):
    def test_column_split_uses_real_end_x(self):
        # Two spans on one line: the gap is 14 pt.  With the real
        # end_x (96.0) the gap exceeds one em (12 pt) and the line
        # splits; with the v0.1 estimate (72 + 30 = 102.0) the gap
        # is 8 pt and the spans stay one line.
        spans = [
            TextSpan(page=1, text="aaaaa", x=72.0, y=720.0, font_size=12.0,
                     fill_rgb=(0.0, 0.0, 0.0), render_mode=0, source="body",
                     end_x=96.0),
            TextSpan(page=1, text="bbbbb", x=110.0, y=720.0, font_size=12.0,
                     fill_rgb=(0.0, 0.0, 0.0), render_mode=0, source="body",
                     end_x=134.0),
        ]
        index = _OcrWordIndex("aaaaa bbbbb")
        lines = _group_lines(spans, set(), {1: index})
        self.assertEqual(len(lines), 2)
        no_end = [TextSpan(page=1, text=s.text, x=s.x, y=s.y,
                           font_size=s.font_size, fill_rgb=s.fill_rgb,
                           render_mode=s.render_mode, source=s.source)
                  for s in spans]
        lines_old = _group_lines(no_end, set(), {1: index})
        self.assertEqual(len(lines_old), 1)


class TestGenuineOffPageUnchanged(unittest.TestCase):
    def test_text_above_mediabox_still_flagged(self):
        # The fake_snail acceptance anchor: text drawn above the
        # page is still off-page under real widths (the fix moves
        # x, not y, and the y here is genuinely outside).
        content = b"BT /F1 12 Tf 1 0 0 1 72 800 Tm (hi) Tj ET"
        pdf = one_page_pdf(content)
        gate = EnigmaGate(ocr=fake_ocr({1: "hi"}), ocr_name="fake-ocr-v0.16")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        off_page = [f for f in result.findings if f.technique == "off-page"]
        self.assertEqual(len(off_page), 1)

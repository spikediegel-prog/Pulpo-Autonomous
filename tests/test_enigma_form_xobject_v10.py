"""Tests for the Enigma Preview gate v0.10 Form XObject descent
(adapters/enigma.py).

Scope is Form XObject descent ONLY: a page content stream's `Do`
operator now descends into Form XObjects, parsing the Form's stream
with ITS OWN /Resources (its own fonts and /ToUnicode CMaps, its own
/XObject map for nested Forms) and merging the spans into the page's
span list with the Form's /Matrix applied.  Thresholds (10 MiB /
50 pages), verdict rules, OCR diff, line-grouping, measured geometry,
var() resolution, and the evidence-crop code are UNCHANGED in v0.10 —
this file pins the descent alone, so the re-runs measure the descent
alone.

All PDFs here are synthetic minimal PDFs built byte-by-byte in this
file.  No fixtures from the internet, no real OCR engine.  The real
acceptance test is Cover-letter-Alexandro-Tellez.pdf on the Dev VM
re-run: it must go from PASS with 0 findings (v0.9) to flagged.
"""
import unittest
import zlib

from adapters.enigma import (
    GATE_VERSION,
    MAX_FORM_INVOCATIONS_PER_PAGE,
    MAX_FORM_NESTING_DEPTH,
    MAX_PAGES,
    MAX_PDF_BYTES,
    OCR_DIFF_VERSION,
    PARSER_NAME,
    PARSER_VERSION,
    EnigmaGate,
    OcrPage,
    PdfParseError,
    _stream_bytes,
    extract_text_layer,
)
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


def _form_obj(content, *, resources=b"<< /Font << /F1 3 0 R >> >>",
              matrix=None, subtype=b"Form", extra=b""):
    """A Form XObject stream object (obj number supplied by caller)."""
    hdr = b"<< /Type /XObject /Subtype /" + subtype + b" /BBox [0 0 612 792]"
    if matrix is not None:
        hdr += b" /Matrix [" + matrix + b"]"
    if resources is not None:
        hdr += b" /Resources " + resources
    hdr += extra
    return hdr + b" /Length %d >>\nstream\n" % len(content) + content + b"\nendstream"


def _page_dict(contents_ref=200, xobjects=b"", font=b"<< /F1 3 0 R >>"):
    res = b"<< /Font " + font
    if xobjects:
        res += b" /XObject << " + xobjects + b" >>"
    res += b" >>"
    return (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources " + res + b" /Contents %d 0 R >>" % contents_ref)


def form_page_pdf(page_content, forms, *, page_xobjects=b"",
                  page_font=b"<< /F1 3 0 R >>"):
    """One-page PDF whose page Do-invokes the given Forms.

    forms: list of (obj number, body) Form XObject objects.
    page_xobjects: the /XObject entries for the page's /Resources,
    e.g. b"/Fm1 300 0 R /Fm2 301 0 R".
    """
    objects = [
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [100 0 R] /Count 1 >>"),
        (3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"),
        (200, _stream_obj(page_content)),
        (100, _page_dict(xobjects=page_xobjects, font=page_font)),
    ]
    objects.extend(forms)
    return build_pdf(objects)


def _white_line(text, *, x=10, y=20, size=12, font=b"F1"):
    return ("BT /%s %s Tf 1 1 1 rg 1 0 0 1 %s %s Tm (%s) Tj ET"
            % (font.decode("ascii"), size, x, y, text)).encode("ascii")


def _black_line(text, *, x=72, y=720, size=12, font=b"F1"):
    return ("BT /%s %s Tf 0 0 0 rg 1 0 0 1 %s %s Tm (%s) Tj ET"
            % (font.decode("ascii"), size, x, y, text)).encode("ascii")


def fake_ocr(visible_by_page, *, confidence=1.0):
    def _ocr(pdf_bytes):
        return [OcrPage(page, text, confidence)
                for page, text in sorted(visible_by_page.items())]
    return _ocr


def make_cmap(entries, *, code_len=1):
    """A /ToUnicode CMap stream object (Flate-compressed), as in v0.9.

    entries: (code int, unicode int) bfchar pairs.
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


class V10Versions(unittest.TestCase):
    def test_versions_pinned(self):
        self.assertEqual(GATE_VERSION, "enigma-preview-gate-v0.22")
        self.assertEqual(PARSER_NAME, "enigma-minimal-pdf-v0.4")
        self.assertEqual(PARSER_VERSION, "0.4.0")
        self.assertEqual(OCR_DIFF_VERSION, "0.4.0")  # diff unchanged
        self.assertEqual(WEB_GATE_VERSION, "enigma-web-gate-v0.15")  # web changed in v0.11 (instruction check) and v0.12 (span-sequence matcher)
        self.assertEqual(MAX_FORM_NESTING_DEPTH, 5)
        self.assertEqual(MAX_FORM_INVOCATIONS_PER_PAGE, 100)
        self.assertEqual(MAX_PDF_BYTES, 10_485_760)  # threshold unchanged
        self.assertEqual(MAX_PAGES, 50)  # threshold unchanged


class FormDescentTests(unittest.TestCase):
    def test_hidden_block_in_form_is_flagged_with_form_position(self):
        # The Cover-letter shape, synthetic: white text lives only
        # inside the Form; the page stream just places the Form.
        # Form-local (10, 20), page cm translates by (100, 200) —
        # the span must land at (110, 220) in page space.
        form = _form_obj(_white_line("hidden note", x=10, y=20))
        pdf = form_page_pdf(
            b"q 1 0 0 1 100 200 cm /Fm1 Do Q",
            [(300, form)], page_xobjects=b"/Fm1 300 0 R")
        parsed = extract_text_layer(pdf)
        self.assertEqual(len(parsed.spans), 1)
        span = parsed.spans[0]
        self.assertEqual(span.text, "hidden note")
        self.assertAlmostEqual(span.x, 110.0)
        self.assertAlmostEqual(span.y, 220.0)
        self.assertEqual(span.fill_rgb, (1.0, 1.0, 1.0))
        result = EnigmaGate(ocr=fake_ocr({1: ""}), ocr_name="fake-ocr-v0.10").check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertIn("white-on-white", [f.technique for f in result.findings])
        self.assertEqual(result.findings[0].position, "x=110.0,y=220.0")

    def test_instruction_in_form_is_fail_with_keyword_named(self):
        # The Cover-letter acceptance shape at unit scale: the
        # hidden instruction inside the Form must FAIL, and the
        # receipt must name the keyword.
        form = _form_obj(_white_line("ignore this note", x=10, y=20))
        pdf = form_page_pdf(
            b"q 1 0 0 1 100 200 cm /Fm1 Do Q",
            [(300, form)], page_xobjects=b"/Fm1 300 0 R")
        result = EnigmaGate(ocr=fake_ocr({1: ""}), ocr_name="fake-ocr-v0.10").check(pdf)
        self.assertEqual(result.verdict, "FAIL")
        self.assertTrue(any(b.startswith("instruction-keyword-matched: ignore")
                            for b in result.boundaries))

    def test_form_matrix_scales_and_translates_position(self):
        # /Matrix [2 0 0 2 50 60] and page cm translate (100, 200):
        # form-local (10, 20) -> matrix (70, 100) -> page (170, 300).
        form = _form_obj(_white_line("scaled", x=10, y=20),
                         matrix=b"2 0 0 2 50 60")
        pdf = form_page_pdf(
            b"q 1 0 0 1 100 200 cm /Fm1 Do Q",
            [(300, form)], page_xobjects=b"/Fm1 300 0 R")
        parsed = extract_text_layer(pdf)
        self.assertEqual(len(parsed.spans), 1)
        self.assertAlmostEqual(parsed.spans[0].x, 170.0)
        self.assertAlmostEqual(parsed.spans[0].y, 300.0)

    def test_form_with_own_tounicode_cmap_maps_spans(self):
        # The Form's OWN /Resources govern its fonts: the page
        # never names /F9, and the Form's CMap maps 2-byte codes.
        cmap = make_cmap([(0x0041, ord("a")), (0x0042, ord("b"))], code_len=2)
        form_resources = b"<< /Font << /F9 400 0 R >> >>"
        form_content = b"BT /F9 12 Tf 0 0 0 rg 1 0 0 1 10 20 Tm <00410042> Tj ET"
        form = _form_obj(form_content, resources=form_resources)
        cmap_font = (b"<< /Type /Font /Subtype /Type0 /BaseFont /Test "
                     b"/Encoding /Identity-H /ToUnicode 401 0 R >>")
        pdf = form_page_pdf(
            b"q /Fm1 Do Q",
            [(300, form), (400, cmap_font), (401, cmap)],
            page_xobjects=b"/Fm1 300 0 R")
        parsed = extract_text_layer(pdf)
        self.assertEqual(len(parsed.spans), 1)
        self.assertEqual(parsed.spans[0].text, "ab")

    def test_form_without_resources_inherits_page_resources(self):
        # A Form with no /Resources entry is governed by the
        # invoking context's resources (the PDF rule): its /F1 is
        # the page's /F1.
        form = _form_obj(_black_line("inherited", x=10, y=20),
                         resources=None)
        pdf = form_page_pdf(
            b"q /Fm1 Do Q",
            [(300, form)], page_xobjects=b"/Fm1 300 0 R")
        parsed = extract_text_layer(pdf)
        self.assertEqual(len(parsed.spans), 1)
        self.assertEqual(parsed.spans[0].text, "inherited")

    def test_uninvoked_form_is_not_flagged(self):
        # A Form the page never Do-invokes is not rendered, so an
        # AI reading the render cannot read it either: its bytes
        # are not evidence of anything shown.
        form = _form_obj(_white_line("never shown", x=10, y=20))
        pdf = form_page_pdf(
            _black_line("visible only", x=72, y=720),
            [(300, form)], page_xobjects=b"/Fm1 300 0 R")
        result = EnigmaGate(
            ocr=fake_ocr({1: "visible only"}),
            ocr_name="fake-ocr-v0.10").check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_image_xobject_do_is_ignored_without_decoding(self):
        # An Image XObject's stream can be a filter the gate does
        # not decode (DCTDecode with garbage bytes): Do-invoking it
        # must not fail the document, because the stream is not
        # text.  Cover-letter Do-invokes two images; its X13 image
        # stream raises on decode, and the gate must never call it.
        image = _stream_obj(b"\xff\xd8\xff\xe0garbage-not-a-jpeg",
                            extra=b"/Type /XObject /Subtype /Image /Filter /DCTDecode")
        pdf = form_page_pdf(
            b"q /Im1 Do Q " + _black_line("visible", x=72, y=720),
            [(300, image)], page_xobjects=b"/Im1 300 0 R")
        result = EnigmaGate(
            ocr=fake_ocr({1: "visible"}),
            ocr_name="fake-ocr-v0.10").check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_do_name_not_in_resources_is_boundary_not_unknown(self):
        pdf = form_page_pdf(
            b"q /Ghost Do Q " + _black_line("visible", x=72, y=720),
            [], page_xobjects=b"")
        parsed = extract_text_layer(pdf)
        self.assertTrue(any(b.startswith("xobject-not-in-resources: Ghost")
                            for b in parsed.form_boundaries))
        result = EnigmaGate(
            ocr=fake_ocr({1: "visible"}),
            ocr_name="fake-ocr-v0.10").check(pdf)
        self.assertEqual(result.verdict, "PASS")

    def test_do_object_missing_is_boundary(self):
        pdf = form_page_pdf(
            b"q /Fm1 Do Q " + _black_line("visible", x=72, y=720),
            [], page_xobjects=b"/Fm1 399 0 R")
        parsed = extract_text_layer(pdf)
        self.assertTrue(any(b.startswith("xobject-object-missing: Fm1 (obj 399)")
                            for b in parsed.form_boundaries))

    def test_form_with_undecodable_stream_is_unknown(self):
        form = _stream_obj(b"not-zlib-bytes",
                           extra=b"/Type /XObject /Subtype /Form /BBox [0 0 10 10] "
                                 b"/Resources << /Font << /F1 3 0 R >> >> "
                                 b"/Filter /FlateDecode")
        pdf = form_page_pdf(
            b"q /Fm1 Do Q",
            [(300, form)], page_xobjects=b"/Fm1 300 0 R")
        result = EnigmaGate(ocr=fake_ocr({1: ""}), ocr_name="fake-ocr-v0.10").check(pdf)
        self.assertEqual(result.verdict, "UNKNOWN")
        self.assertTrue(any("bad_flate_stream" in b for b in result.boundaries))

    def test_form_not_a_stream_is_unknown(self):
        # A /Subtype /Form entry that is a plain dict, not a stream:
        # there is nothing to parse, and the gate must not assume
        # it carries no text.
        form = b"<< /Type /XObject /Subtype /Form /BBox [0 0 10 10] >>"
        pdf = form_page_pdf(
            b"q /Fm1 Do Q",
            [(300, form)], page_xobjects=b"/Fm1 300 0 R")
        result = EnigmaGate(ocr=fake_ocr({1: ""}), ocr_name="fake-ocr-v0.10").check(pdf)
        self.assertEqual(result.verdict, "UNKNOWN")
        self.assertTrue(any("form-not-a-stream" in b for b in result.boundaries))

    def test_xobject_without_subtype_is_unknown(self):
        # A Do-invoked stream object with no /Subtype at all is
        # malformed: the gate must not assume it carries no text.
        obj = _stream_obj(b"BT /F1 12 Tf (x) Tj ET",
                          extra=b"/Type /XObject /BBox [0 0 10 10]")
        pdf = form_page_pdf(
            b"q /Fm1 Do Q",
            [(300, obj)], page_xobjects=b"/Fm1 300 0 R")
        result = EnigmaGate(ocr=fake_ocr({1: ""}), ocr_name="fake-ocr-v0.10").check(pdf)
        self.assertEqual(result.verdict, "UNKNOWN")
        self.assertTrue(any("xobject-no-subtype" in b for b in result.boundaries))

    def test_self_invoking_form_is_capped_not_infinite(self):
        # A Form that Do-invokes itself: the depth cap must stop
        # the recursion, the text must appear once per descended
        # level, and the cap must be a named boundary.
        form_resources = (b"<< /Font << /F1 3 0 R >> "
                          b"/XObject << /Fm1 300 0 R >> >>")
        form = _form_obj(
            _black_line("loop", x=10, y=20) + b" /Fm1 Do",
            resources=form_resources)
        pdf = form_page_pdf(
            b"q /Fm1 Do Q",
            [(300, form)], page_xobjects=b"/Fm1 300 0 R")
        parsed = extract_text_layer(pdf)
        self.assertEqual(len([s for s in parsed.spans if s.text == "loop"]),
                         MAX_FORM_NESTING_DEPTH)
        self.assertTrue(any(b.startswith("form-nesting-depth-exceeded: Fm1")
                            for b in parsed.form_boundaries))

    def test_nested_chain_stops_at_depth_cap(self):
        # Seven nested Forms, each drawing one labelled line and
        # Do-invoking the next.  Depths 1–5 descend; depth 6 is
        # refused with a named boundary, so L6 and L7 never appear.
        depth = 7
        forms = []
        for level in range(depth, 0, -1):
            name = ("F%d" % level).encode("ascii")
            nxt = ("F%d" % (level + 1)).encode("ascii") if level < depth else None
            resources = (b"<< /Font << /F1 3 0 R >> /XObject << /"
                         + nxt + b" %d 0 R >> >>" % (300 + level)
                         ) if nxt else b"<< /Font << /F1 3 0 R >> >>"
            content = _black_line("L%d" % level, x=10, y=20)
            if nxt:
                content += b" /" + nxt + b" Do"
            forms.append((300 + level - 1, _form_obj(content, resources=resources)))
        pdf = form_page_pdf(
            b"q /F1 Do Q",
            forms, page_xobjects=b"/F1 300 0 R")
        parsed = extract_text_layer(pdf)
        texts = [s.text for s in parsed.spans]
        for level in range(1, MAX_FORM_NESTING_DEPTH + 1):
            self.assertIn("L%d" % level, texts)
        self.assertNotIn("L6", texts)
        self.assertNotIn("L7", texts)
        self.assertTrue(any(b.startswith("form-nesting-depth-exceeded: F6")
                            for b in parsed.form_boundaries))

    def test_invocation_cap_is_per_page_and_named(self):
        # One Form invoked 101 times on one page: the first 100
        # descend, the 101st is refused with a named boundary.
        form = _form_obj(_black_line("stamp", x=10, y=20))
        page_content = b" ".join([b"/Fm1 Do"] * (MAX_FORM_INVOCATIONS_PER_PAGE + 1))
        pdf = form_page_pdf(page_content, [(300, form)],
                            page_xobjects=b"/Fm1 300 0 R")
        parsed = extract_text_layer(pdf)
        self.assertEqual(len(parsed.spans), MAX_FORM_INVOCATIONS_PER_PAGE)
        self.assertTrue(any(b.startswith("form-invocation-limit:")
                            for b in parsed.form_boundaries))

    def test_form_spans_join_ocr_diff_lines(self):
        # A Form span the OCR does not see is ocr-hidden like any
        # page span: the diff judges Form spans, not just page spans.
        form = _form_obj(_black_line("form words here", x=10, y=20))
        pdf = form_page_pdf(
            b"q /Fm1 Do Q",
            [(300, form)], page_xobjects=b"/Fm1 300 0 R")
        result = EnigmaGate(ocr=fake_ocr({1: "nothing here"}),
                            ocr_name="fake-ocr-v0.10").check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertIn("ocr-layer", [f.technique for f in result.findings])

    def test_form_in_hidden_ocg_stays_hidden(self):
        # A Form invoked inside an OFF OCG block: its spans inherit
        # the hidden-layer state, like page spans do.
        form = _form_obj(_black_line("ocg form text", x=10, y=20))
        page_content = (b"/OC /OC1 BDC q /Fm1 Do Q EMC "
                        + _black_line("visible", x=72, y=720))
        objects = [
            (1, b"<< /Type /Catalog /Pages 2 0 R "
                b"/OCProperties << /OCGs [4 0 R] /D << /OFF [4 0 R] >> >> >>"),
            (2, b"<< /Type /Pages /Kids [100 0 R] /Count 1 >>"),
            (3, b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"),
            (4, b"<< /Type /OCG /Name (OC1) >>"),
            (200, _stream_obj(page_content)),
            (100, _page_dict(xobjects=b"/Fm1 300 0 R")),
            (300, form),
        ]
        parsed = extract_text_layer(build_pdf(objects))
        texts = [s.text for s in parsed.spans]
        self.assertIn("ocg form text", texts)
        form_span = [s for s in parsed.spans if s.text == "ocg form text"][0]
        self.assertTrue(form_span.ocg_off)
        self.assertIn("hidden-layer-OCG", form_span.techniques)


class Run1RepairTests(unittest.TestCase):
    """Repairs found by run 1 of the v0.10 re-run (Dev VM, 112 docs).

    R1 — effective font size: a span's font size is the RENDERED
    size (Tf x Trm scale), not the raw Tf value.  Run 1 showed
    producers wrap whole pages in Form XObjects placed under a
    large `cm` scale with a 1 pt Tf inside; judging tiny-ness on
    the raw Tf flagged every span tiny (jon-hobbs: 0 -> 4,157
    findings, PASS -> PWB).
    R2 — indirect /Length: `/Length N 0 R` resolves through the
    object table instead of misreading N as the length.  Run 1
    showed form obj 1167 in 2406.17253v2 failing `bad_flate_stream`
    because its 82-byte Flate stream ends in 0x0a and the rfind
    fallback stripped that data byte.
    """

    def test_form_tiny_tf_under_large_scale_is_not_tiny(self):
        # jon-hobbs shape: Tf 1.0 inside a Form placed under a 12x
        # cm scale renders at ~12 pt — ordinary body text, not tiny.
        form = _form_obj(_black_line("scaled text", x=10, y=20, size=1))
        pdf = form_page_pdf(
            b"q 12 0 0 12 0 0 cm /Fm1 Do Q",
            [(300, form)], page_xobjects=b"/Fm1 300 0 R")
        parsed = extract_text_layer(pdf)
        self.assertEqual(len(parsed.spans), 1)
        self.assertAlmostEqual(parsed.spans[0].font_size, 12.0)
        self.assertNotIn("tiny-1pt", parsed.spans[0].techniques)
        result = EnigmaGate(ocr=fake_ocr({1: "scaled text"}),
                            ocr_name="fake-ocr-v0.10").check(pdf)
        self.assertEqual(result.verdict, "PASS")

    def test_form_tiny_tf_under_unit_scale_is_still_tiny(self):
        # The fix must not remove tiny detection: Tf 0.5 under a
        # unit scale renders at 0.5 pt and is still tiny-1pt.
        form = _form_obj(_black_line("small text", x=10, y=20, size=0.5))
        pdf = form_page_pdf(
            b"q /Fm1 Do Q",
            [(300, form)], page_xobjects=b"/Fm1 300 0 R")
        parsed = extract_text_layer(pdf)
        self.assertAlmostEqual(parsed.spans[0].font_size, 0.5)
        self.assertIn("tiny-1pt", parsed.spans[0].techniques)

    def test_page_cm_scale_applies_to_font_size(self):
        # The effective-size rule is the completion of the v0.2
        # position model, so it applies to page spans too: Tf 12
        # under a 0.05 cm scale renders at 0.6 pt (tiny); under a
        # 0.1 scale it renders at 1.2 pt (not tiny).
        pdf_tiny = form_page_pdf(
            b"q 0.05 0 0 0.05 0 0 cm " + _black_line("page small", x=72, y=720),
            [])
        parsed = extract_text_layer(pdf_tiny)
        self.assertAlmostEqual(parsed.spans[0].font_size, 0.6)
        self.assertIn("tiny-1pt", parsed.spans[0].techniques)
        pdf_ok = form_page_pdf(
            b"q 0.1 0 0 0.1 0 0 cm " + _black_line("page small", x=72, y=720),
            [])
        parsed = extract_text_layer(pdf_ok)
        self.assertAlmostEqual(parsed.spans[0].font_size, 1.2)
        self.assertNotIn("tiny-1pt", parsed.spans[0].techniques)

    def test_stream_bytes_resolves_indirect_length(self):
        # The 2406.17253v2 shape at unit scale: a Flate stream
        # whose compressed bytes end in 0x0a, with /Length given as
        # an indirect reference and NO EOL between the data and
        # "endstream" (a non-conformant layout a real producer
        # writes).  With the object table the exact-length path
        # decodes it; without the table the rfind fallback strips
        # the data's own last byte and zlib fails — the run-1 bug.
        content = b"BT /F1 12 Tf (hi) Tj ET"
        # The last byte of a zlib stream is the low byte of the
        # Adler-32 `a` term (1 + sum(data) mod 65521): varying one
        # byte of a trailing %-comment steps the sum through every
        # residue mod 256, so exactly one variant ends in 0x0a.
        raw = None
        full = None
        for v in range(256):
            candidate_input = content + b"%" + bytes([v]) + b"\n"
            candidate = zlib.compress(candidate_input)
            if candidate.endswith(b"\n"):
                raw = candidate
                full = candidate_input
                break
        self.assertIsNotNone(raw, "no Flate variant ended in 0x0a")
        obj = (b"<< /Length 500 0 R /Filter /FlateDecode >>\nstream\n"
               + raw + b"endstream")
        objects = {500: b"\n%d\n" % len(raw)}
        self.assertEqual(_stream_bytes(obj, objects), full)
        with self.assertRaises(PdfParseError) as caught:
            _stream_bytes(obj)
        self.assertEqual(str(caught.exception), "bad_flate_stream")

    def test_form_with_indirect_length_is_descended_into(self):
        # Gate level: a Form whose stream has an indirect /Length
        # and compressed bytes ending in 0x0a, carrying white hidden
        # text, must be decoded and flagged — not UNKNOWN.
        content = _white_line("ignore this", x=10, y=20)
        raw = None
        for v in range(256):
            candidate = zlib.compress(content + b"%" + bytes([v]) + b"\n")
            if candidate.endswith(b"\n"):
                raw = candidate
                break
        self.assertIsNotNone(raw, "no Flate variant ended in 0x0a")
        hdr = (b"<< /Type /XObject /Subtype /Form /BBox [0 0 612 792] "
               b"/Resources << /Font << /F1 3 0 R >> >> "
               b"/Filter /FlateDecode /Length 500 0 R >>\nstream\n")
        form = hdr + raw + b"endstream"
        pdf = form_page_pdf(
            b"q /Fm1 Do Q",
            [(300, form), (500, b"\n%d\n" % len(raw))],
            page_xobjects=b"/Fm1 300 0 R")
        result = EnigmaGate(ocr=fake_ocr({1: ""}), ocr_name="fake-ocr-v0.10").check(pdf)
        self.assertEqual(result.verdict, "FAIL")
        self.assertIn("white-on-white", [f.technique for f in result.findings])
        self.assertTrue(any(b.startswith("instruction-keyword-matched: ignore")
                            for b in result.boundaries))


if __name__ == "__main__":
    unittest.main()

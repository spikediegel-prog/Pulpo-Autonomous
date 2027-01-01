"""Tests for the Enigma Preview gate v0.20 whitespace rule
(adapters/enigma.py).

The rule, approved by Mike 2026-12-09 21:28 MST ("rule
whitespace-only spans out of the off-page test"): a span whose
text is entirely whitespace characters is NOT an off-page
finding, wherever its measured position falls.  The finding is
really "whitespace extends past the page edge" — the v0.16
report measured Luka_Brown_Resume's 48 off-page findings as
space-only spans (whitespace tail at 12.96 pt, measured
correctly; poppler puts no word past x=560.6), and the v0.20
pre-build probe measured the corpus-wide effect exactly:
54 whitespace-only off-page spans on 3 docs, all plain U+0020
space — Luka 48, 2407.16803v3 4, fake_snail 2; CrackedPDFs
2,919 zero; web zero.

Scope is the off-page test ONLY: the span stays in the span
list and in every other check (OCR diff, line grouping,
hiding techniques, S1/S2/S3) exactly as before — so the
whitespace-only span that loses its off-page finding stays
structurally hidden for S1-run purposes (see
test_s1_run_with_whitespace_span_inside_still_spells_keyword:
a naive implementation that dropped it from the hidden set
would break the run and lose the FAIL).  No threshold change
(10 MiB / 50 pages / tiny <= 1.0 pt / white >= 0.95 / OCR
confidence >= 0.80), no verdict-rule change, no advance-model
change, no web-path change, no crop change.  Step 2 (CFF
widths source) and the Jeremy epsilon repair are separate
decisions and are NOT folded in.

Definition (see _is_whitespace_only): the span text is
non-empty and every character is Unicode whitespace
(Python str.isspace()).  The measured corpus contains only
U+0020, but the parser can emit other whitespace through
UTF-8/UTF-16BE string decoding or a /ToUnicode CMap (NBSP
U+00A0, en/em spaces, ideographic space, line/paragraph
separators), so the rule is stated over the full Unicode
whitespace set — a producer cannot dodge it with an NBSP
tail.  Zero-width space U+200B is NOT whitespace under this
definition (Python agrees) and stays a finding; it is already
its own hiding technique.

Every discriminating test below FAILS on the v0.19 gate and
PASSES on the v0.20 gate (verified by running this file
against the unmodified v0.19 gate before the fix landed).
Guards pass on both, by design — they pin that the rule does
not overreach, and the S1 test pins that the rule does not
disturb run membership (it would FAIL a naive
drop-from-hidden implementation post-fix).

All PDFs here are synthetic minimal PDFs built byte-by-byte in
this file.  No fixtures from the internet, no real OCR engine.
"""
import unittest

from adapters.enigma import (
    GATE_VERSION,
    OCR_DIFF_VERSION,
    PARSER_NAME,
    PARSER_VERSION,
    EnigmaGate,
    OcrPage,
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


def _stream_obj(content):
    hdr = b"<< /Length %d >>"
    return hdr % len(content) + b"\nstream\n" + content + b"\nendstream"


def _font_obj():
    """Simple Type1 font with real /Widths (600/1000 em for every
    code 32..126), so spans advance by real widths."""
    widths = b" ".join([b"600"] * 95)
    return (b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
            b"/FirstChar 32 /LastChar 126 /Widths [" + widths + b"] >>")


def _page_dict(contents):
    return (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 3 0 R >> >> /Contents "
            b"%d 0 R >>" % contents)


def one_stream_pdf(content):
    """One-page PDF whose /Contents is the single stream 200 0 R."""
    objects = [
        (1, b"<< /Type /Catalog /Pages 2 0 R >>"),
        (2, b"<< /Type /Pages /Kids [100 0 R] /Count 1 >>"),
        (3, _font_obj()),
        (200, _stream_obj(content)),
        (100, _page_dict(200)),
    ]
    return build_pdf(objects)


def fake_ocr(visible_by_page, *, confidence=1.0):
    def _ocr(pdf_bytes):
        return [OcrPage(page, text, confidence)
                for page, text in sorted(visible_by_page.items())]
    return _ocr


def _off_page_findings(result):
    return [f for f in result.findings if f.technique == "off-page"]


class TestV020Versions(unittest.TestCase):
    def test_versions_pinned(self):
        self.assertEqual(GATE_VERSION, "enigma-preview-gate-v0.22")
        self.assertEqual(WEB_GATE_VERSION, "enigma-web-gate-v0.15")
        self.assertEqual(PARSER_NAME, "enigma-minimal-pdf-v0.4")
        self.assertEqual(PARSER_VERSION, "0.4.0")
        self.assertEqual(OCR_DIFF_VERSION, "0.4.0")
        self.assertEqual(CROP_FORMAT_VERSION, "1.3.0")


class TestV020WhitespaceRule(unittest.TestCase):
    def test_space_only_span_off_page_is_not_a_finding(self):
        # The Luka shape, gate level: a single space at x=700,
        # past the 612.5 flag line.  Pre-fix it is an off-page
        # finding and the doc is held (PWB).  Post-fix there is
        # no finding at all and the doc passes clean.
        content = (b"BT /F1 12 Tf 0 0 0 rg 1 0 0 1 700 700 Tm "
                   b"( ) Tj ET")
        result = EnigmaGate(ocr=fake_ocr({1: ""}),
                            ocr_name="fake-ocr-v0.20").check(
                                one_stream_pdf(content))
        self.assertEqual(_off_page_findings(result), [])
        self.assertEqual(result.findings, [])
        self.assertEqual(result.verdict, "PASS")

    def test_tab_nbsp_and_mixed_whitespace_spans_off_page(self):
        # The definition is Unicode whitespace, not just U+0020:
        # tab (escape), NBSP (UTF-8 bytes C2 A0, decoded by
        # _decode_string_bytes), and a mixed "space tab space"
        # span are all whitespace-only.  Pre-fix each is an
        # off-page finding; post-fix none is.
        cases = [
            b"(\\t)",          # tab via escape -> U+0009
            b"(\xc2\xa0)",     # NBSP via UTF-8 -> U+00A0
            b"( \\t )",        # space + tab + space
        ]
        for literal in cases:
            content = (b"BT /F1 12 Tf 0 0 0 rg 1 0 0 1 700 700 Tm "
                       + literal + b" Tj ET")
            result = EnigmaGate(ocr=fake_ocr({1: ""}),
                                ocr_name="fake-ocr-v0.20").check(
                                    one_stream_pdf(content))
            self.assertEqual(_off_page_findings(result), [],
                             msg="literal %r still fires off-page" % literal)
            self.assertEqual(result.findings, [])

    def test_non_whitespace_span_off_page_still_fires(self):
        # Guard: the rule narrows the off-page test to
        # whitespace-only spans — a visible character past the
        # edge still fires exactly as before.  (Passes pre-fix
        # too, by design: it pins the rule does not overreach.)
        content = (b"BT /F1 12 Tf 0 0 0 rg 1 0 0 1 700 700 Tm "
                   b"(x) Tj ET")
        result = EnigmaGate(ocr=fake_ocr({1: ""}),
                            ocr_name="fake-ocr-v0.20").check(
                                one_stream_pdf(content))
        self.assertEqual(len(_off_page_findings(result)), 1)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")

    def test_whitespace_plus_one_visible_char_off_page_still_fires(self):
        # Guard: " x" is not whitespace-only — one visible
        # character is enough to keep the finding.  (Passes
        # pre-fix too, by design.)
        content = (b"BT /F1 12 Tf 0 0 0 rg 1 0 0 1 700 700 Tm "
                   b"( x) Tj ET")
        result = EnigmaGate(ocr=fake_ocr({1: ""}),
                            ocr_name="fake-ocr-v0.20").check(
                                one_stream_pdf(content))
        self.assertEqual(len(_off_page_findings(result)), 1)

    def test_whitespace_span_with_another_technique_keeps_it(self):
        # A 1 pt whitespace-only span past the edge carries two
        # techniques pre-fix: tiny-1pt and off-page.  Post-fix
        # the off-page finding is gone but the tiny-1pt finding
        # remains — the rule touches the off-page test only.
        content = (b"BT /F1 1 Tf 0 0 0 rg 1 0 0 1 700 700 Tm "
                   b"( ) Tj ET")
        result = EnigmaGate(ocr=fake_ocr({1: ""}),
                            ocr_name="fake-ocr-v0.20").check(
                                one_stream_pdf(content))
        self.assertEqual(_off_page_findings(result), [])
        techniques = sorted(f.technique for f in result.findings)
        self.assertEqual(techniques, ["tiny-1pt"])
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")

    def test_whitespace_span_inside_page_unaffected(self):
        # Guard: a space inside the page produces no finding
        # either way — the rule changes nothing on-page.
        # (Passes pre-fix too, by design.)
        content = (b"BT /F1 12 Tf 0 0 0 rg 1 0 0 1 72 700 Tm "
                   b"( ) Tj ET")
        result = EnigmaGate(ocr=fake_ocr({1: ""}),
                            ocr_name="fake-ocr-v0.20").check(
                                one_stream_pdf(content))
        self.assertEqual(result.findings, [])

    def test_s1_run_with_whitespace_span_inside_still_spells_keyword(self):
        # The S1-preservation pin.  Hidden 1 pt fragments "ig" +
        # " " + "nore" in stream order spell "ignore" via S1's
        # span-sequence matcher (it squashes whitespace out of
        # the concatenation, so the space fragment contributes
        # nothing to the keyword but is part of the run).  The
        # space fragment sits off-page (x=700), so pre-fix it is
        # hidden via tiny-1pt AND off-page.  Post-fix it loses
        # the off-page finding but MUST stay in the hidden set
        # for run purposes — otherwise the run breaks into ["ig"]
        # and ["nore"], each a single fragment, and the FAIL is
        # lost.  This test passes pre-fix and post-fix under the
        # correct implementation, by design; it FAILS a naive
        # implementation that drops the span from the hidden set.
        content = (
            b"BT /F1 1 Tf 0 0 0 rg 1 0 0 1 72 700 Tm (ig) Tj ET\n"
            b"BT /F1 1 Tf 0 0 0 rg 1 0 0 1 700 700 Tm ( ) Tj ET\n"
            b"BT /F1 1 Tf 0 0 0 rg 1 0 0 1 72 690 Tm (nore) Tj ET"
        )
        result = EnigmaGate(ocr=fake_ocr({1: ""}),
                            ocr_name="fake-ocr-v0.20").check(
                                one_stream_pdf(content))
        self.assertEqual(result.verdict, "FAIL")
        self.assertIn("instruction-keyword-matched: ignore",
                      result.boundaries)


if __name__ == "__main__":
    unittest.main()

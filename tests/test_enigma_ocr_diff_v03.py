"""Tests for the Enigma Preview gate v0.3 word-level OCR diff
(adapters/enigma.py).

Scope is step 2 ONLY: the exact-substring OCR diff is replaced by a
word-level comparison with tolerance.  The parser (v0.2 ObjStm /
`cm` / `T*`), thresholds, active-content check, and metadata rule are
UNCHANGED in v0.3 — this file pins the OCR diff alone, so the
PhantomLint re-run measures the OCR diff alone.

All PDFs here are synthetic minimal PDFs built byte-by-byte in this
file, reusing the builders from tests.test_enigma_parser_v02.  No
fixtures from the internet, no real OCR engine.
"""
import unittest

from adapters.enigma import (
    GATE_VERSION,
    OCR_DIFF_VERSION,
    OCR_SPAN_MISSING_SHARE_MAX,
    OCR_WORD_EDIT_DISTANCE_MAX,
    OCR_WORD_FUZZY_MIN_LEN,
    OCR_WORD_MIN_LEN,
    EnigmaGate,
    _ocr_words,
    _span_ocr_missing_share,
    _within_edit_distance,
    _OcrWordIndex,
)
from tests.test_enigma_parser_v02 import fake_ocr, line, one_page_pdf


def two_line_pdf(first, second):
    """One-page PDF with two spans on separate lines."""
    content = line(first, y=720) + b"\n" + line(second, y=700)
    return one_page_pdf(content)


class WordDiffTests(unittest.TestCase):
    def test_reading_order_does_not_matter(self):
        # v0.2 exact-substring flagged both spans: neither verbatim
        # string appears in the OCR text.  Word-level, every word is
        # present on the page, in a different order and case.
        pdf = two_line_pdf("zebra apple", "mango kiwi")
        gate = EnigmaGate(
            ocr=fake_ocr({1: "Kiwi, MANGO! apple... zebra"}),
            ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_hyphenated_word_split_across_lines(self):
        # The extracted span breaks "hyphenation" across a line break;
        # the OCR text has it whole, and vice versa on the second span.
        content = (
            b"BT /F1 12 Tf 1 0 0 1 72 720 Tm (hyphen-\\nation) Tj ET"
            + b"\n" + line("hyphenation", y=700)
        )
        pdf = one_page_pdf(content)
        gate = EnigmaGate(
            ocr=fake_ocr({1: "hyphenation\nhyphen- ation"}),
            ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_ligature_matches_plain_letters(self):
        # U+FB01 (ﬁ) and U+FB02 (ﬂ) written as UTF-8 bytes in the
        # literal strings; the OCR text has the plain letters.
        content = (
            b"BT /F1 12 Tf 1 0 0 1 72 720 Tm (\xef\xac\x81le) Tj ET"
            + b"\nBT /F1 12 Tf 1 0 0 1 72 700 Tm (\xef\xac\x82ow) Tj ET"
        )
        pdf = one_page_pdf(content)
        gate = EnigmaGate(ocr=fake_ocr({1: "file flow"}), ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_single_character_ocr_confusion_within_tolerance(self):
        # "table" OCR'd as "tablc" is one edit on a 4-letter word:
        # within tolerance, no finding.
        pdf = one_page_pdf(line("table", y=720))
        gate = EnigmaGate(ocr=fake_ocr({1: "tablc"}), ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_short_word_is_not_fuzzy_matched(self):
        # "cat" vs "car" is also one edit, but on a 3-letter word the
        # fuzzy match is too permissive, so it does not apply: the
        # one-word span is entirely absent and is flagged.
        pdf = one_page_pdf(line("cat", y=720))
        gate = EnigmaGate(ocr=fake_ocr({1: "car"}), ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertEqual([f.technique for f in result.findings], ["ocr-layer"])

    def test_genuinely_absent_word_block_is_flagged_and_excluded(self):
        # A normal-looking span the OCR did not see at all: flagged
        # ocr-layer, and — unlike v0.1/v0.2 — excluded from the clean
        # bundle, which is visible-only text.
        pdf = two_line_pdf("Invoice total", "secret hidden words here")
        gate = EnigmaGate(ocr=fake_ocr({1: "Invoice total"}), ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertEqual([f.technique for f in result.findings], ["ocr-layer"])
        self.assertIsNotNone(result.bundle)
        self.assertEqual(result.bundle.clean_text, "Invoice total")
        self.assertNotIn("secret hidden words here", result.bundle.clean_text)

    def test_majority_present_span_is_not_flagged(self):
        # 1 of 4 words absent (0.25 missing) is OCR noise, not hidden
        # text: no finding.
        pdf = one_page_pdf(line("alpha beta gamma delta", y=720))
        gate = EnigmaGate(ocr=fake_ocr({1: "alpha beta gamma"}), ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_majority_absent_span_is_flagged(self):
        # 3 of 4 words absent (0.75 missing) is hidden text.
        pdf = one_page_pdf(line("alpha beta gamma delta", y=720))
        gate = EnigmaGate(ocr=fake_ocr({1: "alpha"}), ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertEqual([f.technique for f in result.findings], ["ocr-layer"])

    def test_tie_goes_to_the_document(self):
        # Exactly half the words absent (1 of 2) is not strictly more
        # than half, so the span is not flagged.  The gate must not
        # invent a finding on a coin flip.
        pdf = one_page_pdf(line("alpha beta", y=720))
        gate = EnigmaGate(ocr=fake_ocr({1: "alpha"}), ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_one_word_span_absent_is_flagged(self):
        # A one-word span that is absent is 1.0 missing — strictly
        # more than half — so it is flagged, tie rule notwithstanding.
        pdf = one_page_pdf(line("quixotic", y=720))
        gate = EnigmaGate(ocr=fake_ocr({1: "Invoice total"}), ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertEqual([f.technique for f in result.findings], ["ocr-layer"])

    def test_empty_ocr_page_is_unknown_not_pass(self):
        # The OCR returned an empty page at confidence 0.0 for a page
        # that has extracted text: the diff cannot be verified, so the
        # verdict is UNKNOWN, held, with no bundle — not invented
        # findings and not a pass on a guess.
        pdf = one_page_pdf(line("Invoice total", y=720))
        gate = EnigmaGate(ocr=fake_ocr({1: ""}, confidence=0.0), ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "UNKNOWN")
        self.assertTrue(result.held)
        self.assertIsNone(result.bundle)
        self.assertTrue(any("ocr-page-unverifiable" in b for b in result.boundaries))

    def test_missing_ocr_page_is_unknown_not_pass(self):
        # The OCR callable returned no pages at all.
        pdf = one_page_pdf(line("Invoice total", y=720))
        gate = EnigmaGate(ocr=lambda _pdf: [], ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "UNKNOWN")
        self.assertTrue(result.held)
        self.assertIsNone(result.bundle)
        self.assertTrue(any("ocr-page-missing" in b for b in result.boundaries))

    def test_ocr_failure_is_unknown_not_pass(self):
        pdf = one_page_pdf(line("Invoice total", y=720))

        def _boom(_pdf):
            raise RuntimeError("renderer crashed")

        gate = EnigmaGate(ocr=_boom, ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "UNKNOWN")
        self.assertIsNone(result.bundle)

    def test_word_level_helpers(self):
        self.assertEqual(_ocr_words("hyphen-\nation"), ["hyphenation"])
        self.assertEqual(_ocr_words("ﬁle ﬂow"), ["file", "flow"])
        self.assertEqual(_ocr_words("Hello, WORLD!"), ["hello", "world"])
        self.assertEqual(_ocr_words("well-known"), ["well", "known"])
        self.assertTrue(_within_edit_distance("table", "tablc", 1))
        self.assertTrue(_within_edit_distance("cat", "car", 1))
        self.assertFalse(_within_edit_distance("table", "xyzzy", 1))
        self.assertFalse(_within_edit_distance("modern", "modem", 1))
        self.assertTrue(_within_edit_distance("", "", 1))

    def test_word_index_consumes_each_occurrence_once(self):
        # The OCR page has "the" once; a span needing it twice can
        # claim it only once, so the second occurrence is missing.
        index = _OcrWordIndex("the quick brown fox")
        self.assertTrue(index.claim("the"))
        self.assertFalse(index.claim("the"))
        self.assertTrue(index.claim("quick"))

    def test_span_missing_share_counts_words_not_characters(self):
        from adapters.enigma import TextSpan
        span = TextSpan(page=1, text="alpha beta gamma delta", x=0, y=0,
                        font_size=12, fill_rgb=(0, 0, 0), render_mode=0,
                        source="body")
        self.assertEqual(_span_ocr_missing_share(span, _OcrWordIndex("alpha beta gamma")),
                         0.25)
        self.assertIsNone(_span_ocr_missing_share(
            TextSpan(page=1, text="—", x=0, y=0, font_size=12,
                     fill_rgb=(0, 0, 0), render_mode=0, source="body"),
            _OcrWordIndex("alpha")))

    def test_single_letter_spans_are_not_judged_by_the_word_diff(self):
        # Found in the v0.3 re-run, folded into v0.3: real PDFs draw
        # text letter by letter, so the extracted layer is full of
        # one-character spans.  Tesseract returns whole words, never
        # single letters, so a one-letter span can never be "seen"
        # by the word diff — run 1 flagged every fragmented span
        # (resume-2.pdf: 9,325 findings).  A span with no counted
        # words is unjudgeable by the diff, not flagged.
        pdf = one_page_pdf(line("t", y=720))
        gate = EnigmaGate(ocr=fake_ocr({1: "the quick brown fox"}), ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_short_words_do_not_count_toward_the_missing_share(self):
        # "a" is ignored in the share; "quick", "brown", "fox" are
        # all seen, so the span is not flagged.
        pdf = one_page_pdf(line("a quick brown fox", y=720))
        gate = EnigmaGate(ocr=fake_ocr({1: "quick brown fox"}), ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_short_hidden_span_is_still_caught_structurally(self):
        # The diff cannot judge a two-letter span, but the structural
        # checks still catch it when it hides as white-on-white.
        content = (
            b"BT /F1 12 Tf 1 1 1 rg 1 0 0 1 72 720 Tm (go) Tj ET"
        )
        pdf = one_page_pdf(content)
        gate = EnigmaGate(ocr=fake_ocr({1: "Invoice total"}), ocr_name="fake-ocr-v0.3")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertIn("white-on-white", [f.technique for f in result.findings])
        self.assertNotIn("ocr-layer", [f.technique for f in result.findings])

    def test_v03_thresholds_and_versions_are_pinned(self):
        # Version pins track the gate: v0.4 bumped these two, and the
        # v0.3 comparison constants below are unchanged by v0.4.
        self.assertEqual(GATE_VERSION, "enigma-preview-gate-v0.22")
        self.assertEqual(OCR_DIFF_VERSION, "0.4.0")
        self.assertEqual(OCR_WORD_EDIT_DISTANCE_MAX, 1)
        self.assertEqual(OCR_WORD_FUZZY_MIN_LEN, 4)
        self.assertEqual(OCR_SPAN_MISSING_SHARE_MAX, 0.5)
        self.assertEqual(OCR_WORD_MIN_LEN, 3)

if __name__ == "__main__":
    unittest.main()

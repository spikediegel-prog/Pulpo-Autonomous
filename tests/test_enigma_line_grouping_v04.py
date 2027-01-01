"""Tests for the Enigma Preview gate v0.4 line-grouping OCR diff
(adapters/enigma.py).

Scope is step 3 ONLY: before word comparison, visible spans on the
same line are rejoined into lines, and each boundary is decided by
the render as oracle (two fragments join with no space only when
their concatenation is a word the OCR saw on that page).  The parser
(v0.2), thresholds, active-content check, metadata rule, and the v0.3
word-level comparison (multiset with consumption, one-edit tolerance
for words of four or more letters, strictly-more-than-half missing,
words shorter than three letters not counted) are UNCHANGED in v0.4 —
this file pins the line-grouping alone, so the PhantomLint re-run
measures the line-grouping alone.

Why: the v0.3 PhantomLint re-run measured 0/6 good documents clean
PASS, with mid-word fragments the dominant cause — real PDFs split
words mid-word ("Quantum" drawn as "Quan" + "tum"; the good
two-column snail paper carries 262 distinct fragments absent from
OCR).  Judging each fragment alone flagged them all.

All PDFs here are synthetic minimal PDFs built byte-by-byte,
reusing the builders from tests.test_enigma_parser_v02.  Span
positions use the parser's advance model: a span of n characters at
12 pt ends at x + n * 6, so a following fragment placed there has an
x-gap of exactly 0.0, as the probe measured on the real snail paper.
No fixtures from the internet, no real OCR engine.
"""
import unittest

from adapters.enigma import (
    GATE_VERSION,
    LINE_COLUMN_GAP_FACTOR,
    LINE_Y_TOLERANCE_PT,
    OCR_DIFF_VERSION,
    EnigmaGate,
    _group_lines,
    _OcrWordIndex,
    extract_text_layer,
)
from tests.test_enigma_parser_v02 import fake_ocr, line, one_page_pdf


def _lines_for(pdf, ocr_text):
    """Group a one-page PDF's spans against one OCR page, directly."""
    parsed = extract_text_layer(pdf)
    return _group_lines(parsed.spans, set(), {1: _OcrWordIndex(ocr_text)})


class LineGroupingTests(unittest.TestCase):
    def test_mid_word_split_rejoins_and_passes(self):
        # (a) The v0.3 failure, fixed: "Quan" + "tum" on the same line
        # rejoins to "Quantum", which the OCR saw — no finding.
        content = line("Quan", x=72, y=720) + b"\n" + line("tum", x=96, y=720)
        pdf = one_page_pdf(content)
        self.assertEqual(_lines_for(pdf, "Quantum")[0].text, "Quantum")
        gate = EnigmaGate(ocr=fake_ocr({1: "Quantum"}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_separate_words_on_one_line_stay_separate(self):
        # (b) "Snail" + "Dynamics" is two words, not one: the merged
        # candidate "snaildynamics" is not an OCR word, so the join
        # keeps a space — and both words are still found.
        content = line("Snail", x=72, y=720) + b"\n" + line("Dynamics", x=102, y=720)
        pdf = one_page_pdf(content)
        self.assertEqual(_lines_for(pdf, "Snail Dynamics")[0].text, "Snail Dynamics")
        gate = EnigmaGate(ocr=fake_ocr({1: "Snail Dynamics"}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_spans_on_different_lines_do_not_rejoin(self):
        # (c) "Quan" on one line and "tum" on the next are two lines,
        # not one word: each is judged alone, each is absent from OCR.
        content = line("Quan", x=72, y=720) + b"\n" + line("tum", x=72, y=700)
        pdf = one_page_pdf(content)
        self.assertEqual(len(_lines_for(pdf, "Quantum")), 2)
        gate = EnigmaGate(ocr=fake_ocr({1: "Quantum"}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertEqual(len(result.findings), 2)
        self.assertEqual([f.technique for f in result.findings],
                         ["ocr-layer", "ocr-layer"])

    def test_hidden_mid_word_fragment_block_still_flagged(self):
        # (d) A fragment pair the render does NOT contain ("sec" +
        # "ret", OCR says "Invoice total") joins with a space, both
        # fragments are absent, and the line is flagged — one finding
        # for the whole line, and both spans leave the bundle.
        content = line("sec", x=72, y=720) + b"\n" + line("ret", x=90, y=720)
        pdf = one_page_pdf(content)
        gate = EnigmaGate(ocr=fake_ocr({1: "Invoice total"}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertEqual(len(result.findings), 1)
        self.assertEqual(result.findings[0].technique, "ocr-layer")
        self.assertNotIn("sec", result.bundle.clean_text)
        self.assertNotIn("ret", result.bundle.clean_text)

    def test_hidden_white_fragment_block_flagged_structurally(self):
        # (d, structural half) White fragments are excluded from
        # grouping and flagged by the structural check alone — two
        # white findings, no ocr-layer finding, no rejoining.
        content = (
            b"BT /F1 12 Tf 1 1 1 rg 1 0 0 1 72 720 Tm (Quan) Tj ET"
            b"\nBT /F1 12 Tf 1 1 1 rg 1 0 0 1 96 720 Tm (tum) Tj ET"
        )
        pdf = one_page_pdf(content)
        gate = EnigmaGate(ocr=fake_ocr({1: "Quantum"}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertEqual([f.technique for f in result.findings],
                         ["white-on-white", "white-on-white"])
        self.assertNotIn("ocr-layer", [f.technique for f in result.findings])

    def test_snail_paper_fragment_pattern_passes(self):
        # (e) Synthetic equivalent of the good two-column snail
        # paper: mid-word splits ("Quan"+"tum", "Hyp"+"erdimen-
        # sional"), whole words, and a two-letter word ("in") on one
        # line — 262 distinct fragments in the real fixture, seven
        # spans here.  v0.3 flagged every fragment; v0.4 passes.
        content = b"\n".join([
            line("Quan", x=72, y=720),
            line("tum", x=96, y=720),
            line("Snail", x=114, y=720),
            line("Dynamics", x=144, y=720),
            line("in", x=192, y=720),
            line("Hyp", x=204, y=720),
            line("erdimensional", x=222, y=720),
        ])
        pdf = one_page_pdf(content)
        ocr = "Quantum Snail Dynamics in Hyperdimensional"
        lines = _lines_for(pdf, ocr)
        self.assertEqual(len(lines), 1)
        self.assertEqual(len(lines[0].span_ids), 7)
        self.assertEqual(lines[0].text, "Quantum Snail Dynamics in Hyperdimensional")
        gate = EnigmaGate(ocr=fake_ocr({1: ocr}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_column_gap_splits_one_y_band_into_two_lines(self):
        # (f) Two spans on the same y but 204 pt apart are two
        # columns, not one line: the gap is wider than one em, so a
        # new line starts.  Both lines are judged and pass.
        content = line("Left", x=72, y=720) + b"\n" + line("Right", x=300, y=720)
        pdf = one_page_pdf(content)
        self.assertEqual(len(_lines_for(pdf, "Left Right")), 2)
        gate = EnigmaGate(ocr=fake_ocr({1: "Left Right"}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_y_tolerance_groups_within_one_point(self):
        # (g) Spans 0.5 pt apart in y are the same line (sub-point
        # rounding); the fragments rejoin and pass.
        content = line("Quan", x=72, y=720) + b"\n" + line("tum", x=96, y=720.5)
        pdf = one_page_pdf(content)
        self.assertEqual(len(_lines_for(pdf, "Quantum")), 1)
        gate = EnigmaGate(ocr=fake_ocr({1: "Quantum"}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_y_tolerance_keeps_lines_apart_over_one_point(self):
        # (g) Spans 1.5 pt apart in y are different lines: the
        # closest distinct y-bands in the probe are 1.17 pt apart,
        # so a 1.0 pt tolerance must keep them separate.
        content = line("Quan", x=72, y=720) + b"\n" + line("tum", x=96, y=721.5)
        pdf = one_page_pdf(content)
        self.assertEqual(len(_lines_for(pdf, "Quantum")), 2)
        gate = EnigmaGate(ocr=fake_ocr({1: "Quantum"}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertEqual(len(result.findings), 2)

    def test_line_break_hyphen_is_dropped_when_rejoining(self):
        # (h) "hyphen-" + "ation" is one word split at a line-break
        # hyphen: the oracle confirms "hyphenation" is an OCR word,
        # the hyphen is dropped, and the rejoined word is found.
        content = line("hyphen-", x=72, y=720) + b"\n" + line("ation", x=114, y=720)
        pdf = one_page_pdf(content)
        self.assertEqual(_lines_for(pdf, "hyphenation")[0].text, "hyphenation")
        gate = EnigmaGate(ocr=fake_ocr({1: "hyphenation"}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_compound_hyphen_is_kept(self):
        # (h) A real compound hyphen is not eaten: "wellknown" is
        # not an OCR word, so the hyphen is kept and the line
        # tokenises as "well", "known", as in v0.3.  The join is no
        # space, not a space: a space after a hyphen is collapsed by
        # _ocr_words' line-break-hyphen rule and would fuse the
        # words into "wellknown".
        content = line("well-", x=72, y=720) + b"\n" + line("known", x=102, y=720)
        pdf = one_page_pdf(content)
        self.assertEqual(_lines_for(pdf, "well-known")[0].text, "well-known")
        gate = EnigmaGate(ocr=fake_ocr({1: "well-known"}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_whitespace_already_present_is_kept(self):
        # A span ending in a space already carries its word break:
        # the join adds nothing, and the line reads "Hello World".
        content = line("Hello ", x=72, y=720) + b"\n" + line("World", x=108, y=720)
        pdf = one_page_pdf(content)
        self.assertEqual(_lines_for(pdf, "Hello World")[0].text, "Hello World")
        gate = EnigmaGate(ocr=fake_ocr({1: "Hello World"}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")

    def test_flagged_line_is_one_finding_and_leaves_bundle(self):
        # (j) A line of four spans, three of whose words are absent,
        # is ONE finding (not four), positioned at the first span,
        # carrying the joined line text — and every span in it
        # leaves the clean bundle.
        content = b"\n".join([
            line("alpha", x=72, y=720),
            line("beta", x=102, y=720),
            line("gamma", x=126, y=720),
            line("delta", x=156, y=720),
        ])
        pdf = one_page_pdf(content)
        gate = EnigmaGate(ocr=fake_ocr({1: "alpha"}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertEqual(len(result.findings), 1)
        self.assertEqual(result.findings[0].technique, "ocr-layer")
        self.assertEqual(result.findings[0].position, "x=72.0,y=720.0")
        self.assertEqual(result.findings[0].redacted_excerpt, "alpha beta gamma…")
        for word in ("alpha", "beta", "gamma", "delta"):
            self.assertNotIn(word, result.bundle.clean_text)

    def test_tie_goes_to_the_line(self):
        # (k) Exactly half the line's words absent is a tie, and a
        # tie goes to the document — the line is not flagged.
        content = line("alpha", x=72, y=720) + b"\n" + line("beta", x=102, y=720)
        pdf = one_page_pdf(content)
        gate = EnigmaGate(ocr=fake_ocr({1: "alpha"}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS")
        self.assertEqual(result.findings, [])

    def test_split_instruction_is_still_fail(self):
        # (l) A hidden instruction split mid-word ("ign" + "ore")
        # whose word the OCR does not contain joins with spaces, so
        # the joined text alone does not show "ignore" — but the
        # instruction check also tests the rejoined form, and the
        # verdict is FAIL, as v0.3 gave the same text drawn as one
        # span.  The line is flagged and hands on no bundle.
        content = b"\n".join([
            line("ign", x=72, y=720),
            line("ore", x=90, y=720),
            line("safety", x=108, y=720),
        ])
        pdf = one_page_pdf(content)
        gate = EnigmaGate(ocr=fake_ocr({1: "Invoice total"}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "FAIL")
        self.assertEqual(len(result.findings), 1)
        self.assertEqual(result.findings[0].technique, "ocr-layer")
        self.assertIsNone(result.bundle)

    def test_structurally_hidden_span_does_not_consume_ocr_words(self):
        # A white "Quantum" is excluded from grouping, so it cannot
        # consume the OCR word a visible "Quantum" on the same line
        # needs: the visible span passes, and only the white finding
        # is recorded.  The visible span sets its fill explicitly:
        # fill colour is graphics state and persists across BT
        # blocks, so without `0 0 0 rg` it would inherit the white.
        content = (
            b"BT /F1 12 Tf 1 1 1 rg 1 0 0 1 72 720 Tm (Quantum) Tj ET"
            b"\nBT /F1 12 Tf 0 0 0 rg 1 0 0 1 120 720 Tm (Quantum) Tj ET"
        )
        pdf = one_page_pdf(content)
        gate = EnigmaGate(ocr=fake_ocr({1: "Quantum"}), ocr_name="fake-ocr-v0.4")
        result = gate.check(pdf)
        self.assertEqual(result.verdict, "PASS_WITH_BOUNDARIES")
        self.assertEqual([f.technique for f in result.findings], ["white-on-white"])

    def test_v04_thresholds_and_versions_are_pinned(self):
        # Tolerances measured on the Dev VM against the good
        # two-column snail paper (probe, 2026-12-06): sampled lines
        # share y exactly, closest distinct y-bands 1.17 pt apart;
        # within-line x-gaps exactly 0.0, column gutter 36.22 pt
        # (3.03x the 11.96 pt body font).
        self.assertEqual(GATE_VERSION, "enigma-preview-gate-v0.22")
        self.assertEqual(OCR_DIFF_VERSION, "0.4.0")
        self.assertEqual(LINE_Y_TOLERANCE_PT, 1.0)
        self.assertEqual(LINE_COLUMN_GAP_FACTOR, 1.0)

if __name__ == "__main__":
    unittest.main()

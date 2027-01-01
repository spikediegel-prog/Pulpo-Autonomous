"""Tests for Enigma evidence-crop priority v1.3.

Crop format enigma-evidence-crop 1.3.0.  Selection
(``select_crop_findings`` in adapters/enigma_crops.py) promotes
box-carrying findings to tier 0 alongside FAIL-driving keyword
findings: a box means the position is measured, not modeled, so
the finding an auditor can actually see must not be capped out.
The v0.14 run recorded boxes for three web findings (Lucias f0,
2505.12864v1 f191, 2506.00418v1 f120) but the v1.1 selector
capped f191/f120 out — keyword-free at indices 191/120 on docs
with 251/152 findings.  v1.3 selects them; a box finding never
displaces a keyword finding — it displaces tier 2.

The tests use real ``Finding`` objects from the gate (duck-typed
by the selector) and synthetic PIL renders; no fixtures, no real
OCR engine.  Selection only orders and caps — it never generates
a crop, never changes a verdict, and never writes to canonical
state.
"""
import hashlib
import json
import unittest
from types import SimpleNamespace

from PIL import Image

from adapters.enigma import Finding, GATE_VERSION
from adapters.enigma_crops import (
    CROP_CAP_PER_DOC,
    CROP_FORMAT_VERSION,
    build_sidecar,
    make_crop,
    parse_position,
    select_crop_findings,
)
from adapters.enigma_web import OCR_WORD_BOX_MIN_LEN, WEB_GATE_VERSION

# The two v0.14 boxes, verbatim from the run report
# (enigma-web-ocr-box-positions-v14-2026-12-07.md): f191 on
# 2505.12864v1 (251 findings, PWB, no fail keywords) and f120 on
# 2506.00418v1 (152 findings, FAIL, fail keyword "ignore").
F191_BOX = (9.0, 803.0, 1270.0, 821.0)
F120_BOX = (96.0, 583.0, 461.0, 594.0)
LUCIAS_BOX = (506.0, 845.0, 774.0, 866.0)


def _finding(idx, *, keywords=(), excerpt="ordinary visible text…",
             position="x=72.0,y=700.0", technique="off-page",
             box=None, box_viewport=None):
    """A Finding with the given keyword/box fields; others inert."""
    return Finding(
        page=1, technique=technique, position=position,
        text_sha256=hashlib.sha256(f"finding-{idx}".encode()).hexdigest(),
        text_length=len(excerpt), redacted_excerpt=excerpt,
        source="test", instruction_keywords=tuple(keywords),
        ocr_word_box=box, ocr_word_box_viewport=box_viewport)


class BoxTierZeroTests(unittest.TestCase):
    def test_box_finding_joins_tier_zero_with_fail_keyword(self):
        # A box finding and a FAIL-driving keyword finding are
        # both tier 0; gate order decides between them.
        findings = [
            _finding(0, keywords=("approve",),
                     excerpt="approved by the board…"),
            _finding(1, box=F191_BOX, box_viewport=23,
                     technique="ocr-layer"),
            _finding(2, keywords=("disregard",),
                     excerpt="Disr egar dall p…", technique="ocr-layer"),
        ]
        selected = select_crop_findings(
            findings, cap=25, fail_keywords={"disregard"})
        self.assertEqual(selected, [1, 2, 0])

    def test_box_finding_outranks_tier_one_and_tier_two(self):
        # The v0.14 shape: a keyword-free box finding late in
        # gate order outranks a tier-1 keyword finding and plain
        # tier-2 findings, even with no fail keywords at all.
        findings = [
            _finding(0, keywords=("approve",)),
            _finding(1),
            _finding(2, box=F120_BOX, box_viewport=16,
                     technique="ocr-layer"),
        ]
        selected = select_crop_findings(findings, cap=25)
        self.assertEqual(selected, [2, 0, 1])

    def test_box_finding_does_not_displace_fail_keyword_at_cap(self):
        # 24 FAIL-driving keyword findings + 1 box finding fill
        # the cap exactly; the tier-1 keyword finding behind
        # them is the one dropped — no keyword finding loses
        # its crop to a box finding.
        findings = ([_finding(i, keywords=("ignore",))
                     for i in range(24)]
                    + [_finding(24, box=F191_BOX, box_viewport=23,
                                technique="ocr-layer"),
                       _finding(25, keywords=("approve",))])
        selected = select_crop_findings(
            findings, cap=25, fail_keywords={"ignore"})
        self.assertEqual(len(selected), 25)
        self.assertIn(24, selected)
        self.assertNotIn(25, selected)
        self.assertEqual(set(selected), set(range(25)))

    def test_v014_shape_box_displaces_tier_two_only(self):
        # The two real v0.14 docs, reduced: 25 plain tier-2
        # findings fill the cap; the keyword-free box finding
        # appended behind them is selected and exactly one
        # tier-2 finding (index 24) drops out.  No keyword
        # finding exists on 2505.12864v1 to displace (no fail
        # keywords at all); on 2506.00418v1 the one
        # fail-keyword finding sits inside the first 25, so
        # the box displaces tier 2 there too.
        for box, vp in ((F191_BOX, 23), (F120_BOX, 16)):
            findings = ([_finding(i) for i in range(25)]
                        + [_finding(25, box=box, box_viewport=vp,
                                    technique="ocr-layer")])
            selected = select_crop_findings(
                findings, cap=25, fail_keywords={"ignore"})
            self.assertEqual(len(selected), 25)
            self.assertIn(25, selected)
            self.assertNotIn(24, selected)
            self.assertEqual(selected[0], 25)

    def test_degenerate_box_does_not_promote(self):
        # A degenerate box (zero width) is not a measurement —
        # the same validity rule web_crop_placement uses — so
        # it does not join tier 0.
        findings = [
            _finding(0, keywords=("approve",)),
            _finding(1, box=(100.0, 100.0, 100.0, 120.0),
                     box_viewport=1, technique="ocr-layer"),
            _finding(2, box=(100.0, 100.0, 90.0, 120.0),
                     box_viewport=1, technique="ocr-layer"),
        ]
        selected = select_crop_findings(findings, cap=25)
        self.assertEqual(selected, [0, 1, 2])

    def test_missing_box_attribute_means_none(self):
        # Duck-typed: an object without the attribute is tiered
        # by keywords only — the PDF path never populates the
        # field, so PDF selection is byte-identical to v1.1.
        findings = [SimpleNamespace(),
                    _finding(1, box=LUCIAS_BOX, box_viewport=1,
                             technique="ocr-layer")]
        selected = select_crop_findings(findings, cap=25)
        self.assertEqual(selected, [1, 0])

    def test_box_without_fail_keywords_still_tier_zero(self):
        # 2505.12864v1 is PWB: the receipt names no driving
        # keyword, yet the box finding is tier 0 — the box half
        # of tier 0 does not depend on fail_keywords.
        findings = [
            _finding(0, keywords=("disregard",),
                     excerpt="would expose AI …", technique="ocr-layer"),
            _finding(1, box=F191_BOX, box_viewport=23,
                     technique="ocr-layer"),
            _finding(2),
        ]
        selected = select_crop_findings(findings, cap=25)
        self.assertEqual(selected, [1, 0, 2])

    def test_cap_stays_25(self):
        self.assertEqual(CROP_CAP_PER_DOC, 25)

    def test_format_version_is_1_3_0(self):
        self.assertEqual(CROP_FORMAT_VERSION, "1.3.0")


class BoxNoPositionTests(unittest.TestCase):
    def test_box_finding_without_position_is_selected_but_not_cropped(self):
        # Selection is position-agnostic by design, same as
        # v1.1 test (c): the box finding is selected, and the
        # CALLER records the named boundary instead of guessing
        # a crop location.
        box_finding = _finding(
            0, box=F191_BOX, box_viewport=23, position="document",
            technique="active-content")
        findings = [box_finding] + [_finding(i) for i in range(1, 30)]
        selected = select_crop_findings(findings, cap=25)
        self.assertIn(0, selected)
        self.assertIsNone(parse_position(box_finding.position))

    def test_box_finding_outside_render_raises_never_guesses(self):
        # A selected box finding whose centre lies outside the
        # render raises; the caller records the boundary.
        im = Image.new("RGB", (1280, 900), (255, 255, 255))
        with self.assertRaises(ValueError):
            make_crop(im, centre_px=(1270.0 + 50.0, 812.0),
                      text_height_px=8.0,
                      redacted_excerpt="Strafrecht und S…")


class BoxRevealStillRedactedTests(unittest.TestCase):
    def test_box_finding_reveal_carries_excerpt_only(self):
        # The box coordinates are numbers in the sidecar, not
        # text in the artifact: the reveal still shows the
        # ≤16-char excerpt, and no instruction_keywords field
        # leaks into the sidecar.
        finding = _finding(0, box=F191_BOX, box_viewport=23,
                           excerpt="Strafrecht und S…",
                           technique="ocr-layer")
        im = Image.new("RGB", (1280, 900), (255, 255, 255))
        artifact = make_crop(im, centre_px=(9.0, 812.0),
                             text_height_px=8.0,
                             redacted_excerpt=finding.redacted_excerpt)
        sidecar = build_sidecar(
            artifact=artifact, technique="ocr-layer", page=25,
            viewport=23, position="x=0.0,y=22013.1",
            position_source="web-ocr-word-box",
            redacted_excerpt=finding.redacted_excerpt,
            original_sha256="0" * 64, rendered_image_sha256="1" * 64,
            rendered_image_name="vp-23.png", verdict="PASS_WITH_BOUNDARIES",
            checks_run=["original_hash", "parse_without_execution",
                        "structural-hiding-check", "render-and-ocr-diff"],
            font_size=8.0, font_size_unit="px",
            ocr_word_box=finding.ocr_word_box,
            ocr_word_box_viewport=finding.ocr_word_box_viewport)
        blob = json.dumps(sidecar)
        self.assertEqual(sidecar["redacted_excerpt"],
                         "Strafrecht und S…")
        self.assertEqual(sidecar["ocr_word_box"],
                         [9.0, 803.0, 1270.0, 821.0])
        self.assertEqual(sidecar["ocr_word_box_viewport"], 23)
        self.assertEqual(sidecar["format_version"], "1.3.0")
        self.assertNotIn("instruction_keywords", blob)


class TestVersionsV013(unittest.TestCase):
    def test_versions(self):
        # Crop format moves to 1.3.0 (box-carrying findings join
        # tier 0); web gate stays v0.14, PDF gate stays v0.12;
        # the box anchor length is still 4.
        self.assertEqual(WEB_GATE_VERSION, "enigma-web-gate-v0.15")
        self.assertEqual(GATE_VERSION, "enigma-preview-gate-v0.22")
        self.assertEqual(CROP_FORMAT_VERSION, "1.3.0")
        self.assertEqual(OCR_WORD_BOX_MIN_LEN, 4)


if __name__ == "__main__":
    unittest.main()

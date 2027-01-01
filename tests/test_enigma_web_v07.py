"""Enigma web path v0.7 tests — word-set cache, count-aware join oracle,
two-tier render policy + MAX_VIEWPORTS decision.

Synthetic HTML only, fake OCR WITH word boxes.  No PhantomLint
fixture, no live website, no JavaScript, no renderer in any test
here.

What is pinned here (see docs/ENIGMA_PREVIEW_GATE_V07.md):
(a) cached per-viewport word sets give IDENTICAL _measure_dom_line
    outcomes to uncached sets (performance only — the cache is exact
    because the viewport indexes are never claimed from);
(b) the OCR-side investigation outcome: no PSM / upscale variant
    recovered the missing ordinary words, so no OCR-side change was
    adopted — the gate still flags a one-word visible line the OCR
    misses (the fixture-derived "Abstract" heading case), and the
    missing word is NOT in the clean bundle (not waved through, not
    invented);
(c) oracle-count: a repeated short line is not vouched by a single
    OCR occurrence — with the count-aware oracle the first copy
    joins and consumes the occurrence, the second copy does not
    join, and at gate level the repeated line produces no finding;
(d) two-tier policy, gate side: a 60,000 px render needs 67
    viewports (probe part C) and the gate checks it, not UNKNOWN —
    the runner re-render half is verified by the re-run itself
    (render_height recorded per doc);
(e) MAX_VIEWPORTS = 70: a doc needing 71 viewports is UNKNOWN with
    the cap named, not truncated silently.
"""
import unittest

from adapters.enigma import (
    TextLine,
    TextSpan,
    _OcrWordIndex,
    _group_lines,
)
from adapters.enigma_web import (
    MAX_VIEWPORTS,
    EnigmaWebGate,
    WebOcrViewport,
    WebOcrWord,
    _measure_dom_line,
    _rendered_lines,
)


def _words(text, y0=100.0, line_key=(0, 0, 0), conf=0.95):
    """One rendered line's worth of OCR word boxes, left to right."""
    out = []
    x = 10.0
    for word in text.split():
        out.append(WebOcrWord(word, x, y0, x + len(word) * 8.0,
                              y0 + 20.0, conf, line_key))
        x += len(word) * 8.0 + 12.0
    return tuple(out)


def _ocr_boxes(mapping, conf=0.95):
    """Fake OCR callable: viewport number -> (text, word boxes)."""
    def fake(html_bytes):
        return [WebOcrViewport(vp, text, conf, words=words)
                for vp, (text, words) in sorted(mapping.items())]
    return fake


def _gate_boxes(mapping, conf=0.95):
    return EnigmaWebGate(ocr=_ocr_boxes(mapping, conf),
                         ocr_name="fake-ocr-boxes")


def _techniques(result):
    return [f.technique for f in result.findings]


class TestWordSetCacheV07(unittest.TestCase):
    def _world(self):
        # Two viewports, one rendered line each; the DOM repeats
        # the first line, so claiming matters for the second copy.
        ocr = {
            1: WebOcrViewport(1, "Alpha bravo charlie", 0.95,
                              words=_words("Alpha bravo charlie")),
            2: WebOcrViewport(2, "Echo foxtrot golf hotel", 0.95,
                              words=_words("Echo foxtrot golf hotel")),
        }
        rendered = _rendered_lines(ocr)
        by_viewport = {}
        for rline in rendered:
            by_viewport.setdefault(rline.viewport, []).append(rline)
        indexes = {vp: _OcrWordIndex(v.text) for vp, v in ocr.items()}
        lines = [
            TextLine(1, 0.0, 100.0, (0,), "Alpha bravo charlie"),
            TextLine(1, 0.0, 120.0, (1,), "Echo foxtrot golf hotel"),
            TextLine(1, 0.0, 140.0, (2,), "Alpha bravo charlie"),
        ]
        modeled = {0: 1, 1: 2, 2: 1}
        return rendered, by_viewport, indexes, lines, modeled

    def test_cached_word_sets_give_identical_outcomes(self):
        # (a) Uncached: _measure_dom_line builds set(index.counts)
        # per DOM line per viewport.  Cached: the sets are built
        # once per check and passed in.  Same trace, same final
        # rendered-line counts — the cache is a pure performance
        # change.  The repeat line is (None, "none") in both:
        # the first copy already claimed the words.
        rendered_a, by_vp_a, idx_a, lines_a, modeled = self._world()
        trace_a = [_measure_dom_line(lines_a[i], modeled[i],
                                     rendered_a, by_vp_a, idx_a)
                   for i in range(3)]
        counts_a = {vp: dict(rl.index.counts)
                    for vp, rls in by_vp_a.items() for rl in rls}

        rendered_b, by_vp_b, idx_b, lines_b, _ = self._world()
        word_sets = {vp: set(idx.counts) for vp, idx in idx_b.items()}
        trace_b = [_measure_dom_line(lines_b[i], modeled[i],
                                     rendered_b, by_vp_b, idx_b, word_sets)
                   for i in range(3)]
        counts_b = {vp: dict(rl.index.counts)
                    for vp, rls in by_vp_b.items() for rl in rls}

        self.assertEqual(trace_a, [(1, "line"), (2, "line"), (None, "none")])
        self.assertEqual(trace_b, trace_a)
        self.assertEqual(counts_b, counts_a)


class TestOcrInvestigationOutcomeV07(unittest.TestCase):
    def test_missing_ordinary_word_is_flagged_not_waved_through(self):
        # (b) Fixture-derived case: on 2507.01234v1.html the
        # one-word heading "Abstract" appears 0 times in 10,114
        # OCR words.  PSM 3/4/6/11 and 2x upscale were all measured
        # on the Dev VM and recovered nothing ('abstract' 0 or 1
        # of 1, 'fan'/'sachan' 0 of 3/2 in every variant), so no
        # OCR-side change was adopted.  The gate's behaviour stays:
        # the line is an ocr-layer finding, the missing word is
        # excluded from the clean bundle — never waved through,
        # never invented into it.
        html = (b"<html><body><h1>Abstract</h1>"
                b"<p>quantum entanglement</p></body></html>")
        res = _gate_boxes(
            {1: ("quantum entanglement",
                 _words("quantum entanglement"))}).check(html)
        self.assertEqual(res.verdict, "PASS_WITH_BOUNDARIES")
        self.assertIn("ocr-layer", _techniques(res))
        self.assertNotIn("abstract", res.bundle.clean_text)
        self.assertIn("quantum entanglement", res.bundle.clean_text)


class TestOracleCountV07(unittest.TestCase):
    def _spans(self):
        # Two identical fragment pairs on two lines: "a" + "bc".
        black = (0.0, 0.0, 0.0)
        return [
            TextSpan(1, "a", 0.0, 100.0, 16.0, black, 0, "body"),
            TextSpan(1, "bc", 8.0, 100.0, 16.0, black, 0, "body"),
            TextSpan(1, "a", 0.0, 120.0, 16.0, black, 0, "body"),
            TextSpan(1, "bc", 8.0, 120.0, 16.0, black, 0, "body"),
        ]

    def test_single_occurrence_vouches_for_one_join_only(self):
        # (c) Direct: the OCR has "abc" exactly once.  The
        # set-membership oracle (PDF gate, unchanged) joins both
        # copies.  The count-aware oracle (web gate) joins the
        # first copy — consuming the occurrence — and leaves the
        # second copy unjoined ("a bc").
        spans = self._spans()
        index = _OcrWordIndex("abc")
        off = _group_lines(spans, set(), {1: index})
        self.assertEqual([line.text for line in off], ["abc", "abc"])
        on = _group_lines(spans, set(), {1: index},
                          oracle_count_aware=True)
        self.assertEqual([line.text for line in on], ["abc", "a bc"])

    def test_repeated_short_line_produces_no_finding(self):
        # (c) Gate level: the repeated line's fragments are
        # sub-countable once unjoined, so it is unjudgeable — not
        # flagged.  The first copy claims "abc" and passes; the
        # verdict is PASS with no findings (the v0.4 resume-2
        # direction: 29 false findings on one repeated letter-
        # by-letter line).
        html = (b"<html><body>"
                b"<p><span>a</span><span>bc</span></p>"
                b"<p><span>a</span><span>bc</span></p>"
                b"</body></html>")
        res = _gate_boxes({1: ("abc", _words("abc"))}).check(html)
        self.assertEqual(res.verdict, "PASS")
        self.assertEqual(res.findings, [])


class TestTwoTierAndMaxViewportsV07(unittest.TestCase):
    def test_max_viewports_is_70(self):
        self.assertEqual(MAX_VIEWPORTS, 70)

    def test_sixty_seven_viewports_checked_not_unknown(self):
        # (d) Gate side of the two-tier policy: a 60,000 px render
        # needs 67 viewports (60,000 / 900 = 66.7, probe part C:
        # every 60k render needed 67).  The gate checks it.  Each
        # viewport carries distinct words, so each DOM line matches
        # its own viewport.  (The runner re-render half — a
        # truncation-flagged doc re-rendered at 60,000 px, a
        # non-flagged doc not re-rendered — is verified by the
        # re-run itself, render_height recorded per doc.)
        mapping = {}
        paras = []
        for vp in range(1, 68):
            text = f"w{vp}a w{vp}b w{vp}c"
            mapping[vp] = (text, _words(text))
            paras.append(f"<p>{text}</p>")
        html = ("<html><body>" + "".join(paras)
                + "</body></html>").encode()
        res = _gate_boxes(mapping).check(html)
        self.assertEqual(res.verdict, "PASS")
        self.assertEqual(res.findings, [])

    def test_seventy_one_viewports_unknown_with_cap_named(self):
        # (e) A doc needing more viewports than the cap is UNKNOWN
        # with the cap named — not truncated silently.
        mapping = {vp: ("", ()) for vp in range(1, 72)}
        res = _gate_boxes(mapping).check(b"<html><body></body></html>")
        self.assertEqual(res.verdict, "UNKNOWN")
        self.assertIn("too_many_viewports: 71 > 70", res.boundaries)


if __name__ == "__main__":
    unittest.main()

"""v0.22 hot-path fixes: zero-copy tokenizer cursor + deletion index.

Performance only.  Token stream and fuzzy-match semantics must be
identical to v0.21: same spans, same claim outcomes, same counted
candidate choice (length-bucket order, sorted within bucket).
"""
import random
import time
import unittest
from collections import Counter

from adapters.enigma import (
    GATE_VERSION,
    PdfParseError,
    _ContentParser,
    _DeletionIndex,
    _OcrWordIndex,
    _ocr_word_present,
    _ocr_word_present_counted,
    _within_edit_distance,
)


def parse(stream: bytes):
    parser = _ContentParser(1, (0.0, 0.0, 612.0, 792.0), set())
    return parser.parse(stream)


def span_tuples(stream: bytes):
    return [(s.text, s.x, s.y, s.font_size, s.render_mode)
            for s in parse(stream)]


class TokenizerEquivalenceTests(unittest.TestCase):
    def test_version_bumped(self):
        self.assertEqual(GATE_VERSION, "enigma-preview-gate-v0.22")

    def test_strings_escapes_and_nesting(self):
        stream = (b"BT /F1 12 Tf 100 700 Td "
                  rb"(a\(b\)c\\d\050e\051) Tj ET")
        self.assertEqual(span_tuples(stream)[0][0], "a(b)c\\d(e)")

    def test_hex_string_odd_digits_and_space(self):
        stream = b"BT /F1 12 Tf 100 700 Td <48 65 6C6C6F2> Tj ET"
        # odd nibble count pads with 0: last byte 0x20
        self.assertEqual(span_tuples(stream)[0][0], "Hello ")

    def test_name_with_hash_escape_keeps_v021_reading(self):
        # v0.21 name regex stops at '#': /F then '#' skipped, 31 a
        # number operand.  The cursor must not change that reading.
        stream = b"BT /F#31 12 Tf 100 700 Td (x) Tj ET"
        spans = parse(stream)
        self.assertEqual([s.text for s in spans], ["x"])
        self.assertEqual(spans[0].font_size, 12.0)

    def test_numbers_all_shapes(self):
        stream = (b"BT /F1 12 Tf 1 0 0 1 +100.5 -700.25 Tm "
                  b"(a) Tj 0.5 0 Td (b) Tj .5 0 Td (c) Tj ET")
        texts = [s.text for s in parse(stream)]
        self.assertEqual(texts, ["a", "b", "c"])

    def test_operators_quote_and_tstar(self):
        stream = (b"BT /F1 12 Tf 14 TL 100 700 Td (a) Tj T* (b) ' "
                  b"1 2 (c) \" ET")
        self.assertEqual([s.text for s in parse(stream)],
                         ["a", "b", "c"])

    def test_comment_dict_array_tokens(self):
        stream = (b"% comment with (fake) Tj\n"
                  b"BT /F1 12 Tf 100 700 Td "
                  b"[(a) -120 (b) 40 (c)] TJ "
                  b"<< /K (v) >> BDC (d) Tj EMC ET")
        self.assertEqual([s.text for s in parse(stream)],
                         ["a", "b", "c", "d"])

    def test_inline_image_bytes_tokenised_as_before(self):
        # BI/ID/EI have no special handling in v0.21; image bytes
        # tokenise as numbers/operators.  Pin that no text span is
        # invented and following text still parses.
        stream = (b"q BI /W 1 /H 1 /CS /G /BPC 8 ID \x00\xff EI Q "
                  b"BT /F1 12 Tf 100 700 Td (after) Tj ET")
        self.assertEqual([s.text for s in parse(stream)], ["after"])

    def test_truncated_string_fails_closed(self):
        with self.assertRaises(PdfParseError):
            parse(b"BT (unterminated Tj ET")
        with self.assertRaises(PdfParseError):
            parse(b"BT <48656C Tj ET")

    def test_truncated_stream_no_raise(self):
        self.assertEqual(parse(b"BT /F1 12 Tf 100"), [])
        self.assertEqual(parse(b""), [])
        self.assertEqual(parse(b"\x00\x01\x02"), [])

    def test_large_stream_not_quadratic(self):
        # ~1 MB of cm operators.  The v0.21 slice-copy tokenizer
        # copies the remaining stream per token (minutes here);
        # the cursor is linear (well under a second).  Generous
        # bound: discriminates quadratic, tolerates slow hosts.
        stream = b"1 0 0 1 0 0 cm " * 60000
        start = time.perf_counter()
        parse(stream)
        self.assertLess(time.perf_counter() - start, 10.0)


WORDS = ["ignore", "ignores", "ignored", "instruct", "instruction",
         "transfer", "transfers", "hello", "hallo", "world", "word",
         "words", "resume", "resumes", "review", "reviews", "paper",
         "papers", "system", "systems", "prompt", "prompts", "agent",
         "agents", "visible", "hidden", "document", "documents"]


def brute_candidates(word, vocab):
    return {c for c in vocab
            if abs(len(c) - len(word)) <= 1
            and _within_edit_distance(word, c, 1)}


class DeletionIndexTests(unittest.TestCase):
    def test_candidates_cover_brute_force(self):
        index = _DeletionIndex(WORDS)
        probes = WORDS + ["ignre", "ignor", "transfr", "helo",
                          "wrld", "resum", "promt", "zzzz", "abc"]
        for word in probes:
            got = {c for c in index.candidates(word)
                   if _within_edit_distance(word, c, 1)}
            self.assertEqual(got, brute_candidates(word, WORDS), word)

    def test_candidates_are_small(self):
        rng = random.Random(20261231)
        vocab = {"".join(rng.choices("abcdefghijklmnopqrstuvwxyz",
                                     k=rng.randint(4, 10)))
                 for _ in range(5000)}
        index = _DeletionIndex(vocab)
        for word in list(vocab)[:200]:
            self.assertLess(len(index.candidates(word)), 100)

    def test_claim_outcomes_match_reference_order(self):
        # Reference: length buckets ascending, sorted within bucket
        # (the counted path's deterministic order; claim now uses
        # the same order instead of set iteration).
        text = " ".join(WORDS * 2)
        index = _OcrWordIndex(text)
        remaining = Counter(WORDS * 2)
        probes = ["ignore", "ignre", "ignore", "transfr", "hello",
                  "helo", "helo", "zzzz", "word", "words", "worb"]
        for word in probes:
            expected = False
            if remaining.get(word, 0) > 0:
                remaining[word] -= 1
                expected = True
            elif len(word) >= 4:
                for cand in sorted(brute_candidates(word, WORDS),
                                   key=lambda c: (len(c), c)):
                    if remaining.get(cand, 0) > 0:
                        remaining[cand] -= 1
                        expected = True
                        break
            self.assertEqual(index.claim(word), expected, word)

    def test_counted_choice_unchanged(self):
        index = _OcrWordIndex(" ".join(WORDS))
        remaining = Counter(WORDS)
        # 'worb' is one edit from word/words? word yes, words no
        # (substitute + insert = 2).  Length bucket len-1 first.
        self.assertEqual(
            _ocr_word_present_counted("worb", remaining, index.by_length,
                                      index.deletion_index),
            "word")
        self.assertEqual(
            _ocr_word_present_counted("ignre", remaining, index.by_length,
                                      index.deletion_index),
            "ignore")
        self.assertIsNone(
            _ocr_word_present_counted("zzzz", remaining, index.by_length,
                                      index.deletion_index))

    def test_present_boolean_unchanged(self):
        index = _OcrWordIndex(" ".join(WORDS))
        word_set = set(WORDS)
        for word in ["ignore", "ignre", "zzzz", "abc", "helo"]:
            expected = word in word_set or (
                len(word) >= 4
                and bool(brute_candidates(word, WORDS)))
            self.assertEqual(
                _ocr_word_present(word, word_set, index.by_length,
                                  index.deletion_index),
                expected, word)

    def test_short_words_never_fuzzy(self):
        index = _OcrWordIndex("cat dog")
        self.assertFalse(index.claim("bat"))   # len 3 < fuzzy min 4
        self.assertTrue(index.claim("cat"))


if __name__ == "__main__":
    unittest.main()

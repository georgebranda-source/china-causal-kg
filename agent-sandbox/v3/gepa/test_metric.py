"""Unit tests for metric.py (v3/GEPA_PLAN.md §3). Run: python -m unittest test_metric -v  (from v3/gepa/)."""
import unittest

from gold import load_gold
from leak_check import leaks
from metric import MIN_PAIR, invalid_reason, score_article
from ollama_client import SEED_PROMPT

TEXT = ("The glut in coal is causing a crisis in German industry. Owing to the\nstrlke at the docks, "
        "shipping firms have suspended all sailings to the north.")
CRISIS = {"quote": "The glut in coal is causing a crisis in German industry", "cause": "The glut in coal",
          "effect": "a crisis in German industry"}
STRIKE = {"quote": "Owing to the strlke at the docks, shipping firms have suspended all sailings to the north",
          "cause": "the strlke at the docks", "effect": "shipping firms have suspended all sailings to the north"}


class GoldSelfConsistency(unittest.TestCase):
    def test_gold_vs_itself_is_one_on_all_30(self):
        arts = load_gold()
        self.assertEqual(len(arts), 30)
        for a in arts:
            self.assertAlmostEqual(score_article(a["text"], a["claims"], a["claims"])["score"], 1.0, msg=a["sheet"])

    def test_all_gold_spans_verbatim(self):
        for a in load_gold():
            for c in a["claims"]:
                self.assertIsNone(invalid_reason(c, a["text"]), msg=(a["sheet"], c["quote"][:60]))

    def test_leak_check(self):
        a = load_gold("train")[0]
        self.assertEqual(leaks(SEED_PROMPT), [])  # the seed prompt itself is allowed
        hits = leaks(SEED_PROMPT + "\nExample: " + " ".join(a["text"].split()[:12]))
        self.assertIn(a["sheet"], [h["sheet"] for h in hits])


class VerbatimGate(unittest.TestCase):
    def test_ocr_correction_makes_claim_invalid(self):
        fixed = dict(STRIKE, cause="the strike at the docks")  # "strlke" -> "strike"
        s = score_article(TEXT, [STRIKE], [fixed])
        self.assertEqual(s["n_invalid"], 1)
        self.assertEqual(s["score"], 0.0)
        self.assertIn("not verbatim: cause", s["feedback"])

    def test_invalid_claim_still_counts_as_prediction(self):
        bad = dict(STRIKE, cause="the strike at the docks")
        s = score_article(TEXT, [CRISIS, STRIKE], [CRISIS, bad])
        self.assertEqual((s["n_pred"], s["n_invalid"]), (2, 1))
        self.assertAlmostEqual(s["p"], 0.5)
        self.assertAlmostEqual(s["r"], 0.5)

    def test_case_is_not_folded(self):
        self.assertIsNotNone(invalid_reason(dict(CRISIS, cause="the glut in coal"), TEXT))

    def test_whitespace_is_collapsed(self):
        self.assertIsNone(invalid_reason(STRIKE, TEXT))  # the article has a line break inside the quote

    def test_empty_span_is_invalid(self):
        self.assertIsNotNone(invalid_reason(dict(CRISIS, cause=""), TEXT))


class PairScoring(unittest.TestCase):
    def test_exact_match_scores_one(self):
        self.assertAlmostEqual(score_article(TEXT, [CRISIS, STRIKE], [STRIKE, CRISIS])["score"], 1.0)

    def test_swapped_cause_effect_scores_low(self):
        swapped = dict(STRIKE, cause=STRIKE["effect"], effect=STRIKE["cause"])
        s = score_article(TEXT, [STRIKE], [swapped])
        self.assertLess(s["score"], 0.3)

    def test_extra_causal_verb_in_effect_is_partial(self):
        verb = dict(CRISIS, effect="is causing a crisis in German industry")
        s = score_article(TEXT, [CRISIS], [verb])
        self.assertGreater(s["score"], 0.8)
        self.assertLess(s["score"], 1.0)
        self.assertIn("effect added: 'is causing'", s["feedback"])

    def test_boundary_error_reports_dropped_words(self):
        short = dict(STRIKE, effect="shipping firms have suspended all sailings")
        s = score_article(TEXT, [STRIKE], [short])
        self.assertIn("dropped: 'to the north'", s["feedback"])

    def test_low_overlap_pair_is_unmatched(self):
        other = {"quote": CRISIS["quote"], "cause": "coal", "effect": "German industry"}
        s = score_article(TEXT, [STRIKE], [other])
        self.assertEqual(s["matches"], [])
        self.assertEqual(s["score"], 0.0)
        self.assertGreater(MIN_PAIR, 0)

    def test_one_to_one_matching(self):
        s = score_article(TEXT, [CRISIS], [CRISIS, CRISIS])  # a duplicate is a false positive
        self.assertAlmostEqual(s["p"], 0.5)
        self.assertAlmostEqual(s["r"], 1.0)


class EmptyCases(unittest.TestCase):
    EMPTY = {"reasoning": "no causal language", "quote": "", "cause": "", "effect": ""}

    def test_empty_empty_is_one(self):
        self.assertEqual(score_article(TEXT, [], [])["score"], 1.0)

    def test_no_claims_entry_is_dropped(self):
        self.assertEqual(score_article(TEXT, [], [self.EMPTY])["score"], 1.0)

    def test_gold_empty_pred_nonempty_is_zero(self):
        self.assertEqual(score_article(TEXT, [], [CRISIS])["score"], 0.0)

    def test_gold_nonempty_pred_empty_is_zero(self):
        s = score_article(TEXT, [CRISIS], [self.EMPTY])
        self.assertEqual(s["score"], 0.0)
        self.assertIn("MISSED", s["feedback"])


if __name__ == "__main__":
    unittest.main()

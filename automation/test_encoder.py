from unittest import TestCase
from encoder import reviewed, train, family_batches


class ReviewTests(TestCase):
    def test_no_reviews_never_loads_weights(self):
        self.assertEqual(train([])["status"], "skipped")

    def test_reject_cross_split_family_and_date(self):
        sample = dict(family="x", question="first", passage="source", passage_id="a",
                      approved=True, reviewer="r", published="2020-01-01", split="train")
        other = dict(sample, question="second", split="validation")
        with self.assertRaisesRegex(ValueError, "family"):
            reviewed([sample, other])
        with self.assertRaisesRegex(ValueError, "dates"):
            reviewed([sample, dict(other, family="y")])
        self.assertEqual(reviewed([sample, dict(other, family="y", published="2021-01-01")])[1], 1)

    def test_unequal_families_consume_every_review(self):
        pairs = [(i, dict(family="large" if i else "small", id=i)) for i in range(100)]
        batches = list(family_batches(pairs, 41))
        self.assertEqual(batches, list(family_batches(pairs, 41)))
        self.assertEqual({r["id"] for batch in batches for r in batch}, set(range(100)))
        for batch in batches:
            self.assertGreaterEqual(len(batch), 2)
            self.assertEqual(len(batch), len({r["family"] for r in batch}))

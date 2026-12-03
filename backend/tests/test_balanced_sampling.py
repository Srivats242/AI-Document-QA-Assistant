import unittest

from evaluation.run_answer_benchmark import (
    parse_args,
    select_questions,
)


class TestBalancedSampling(unittest.TestCase):

    def setUp(self):
        self.questions = [
            {
                "question_id": f"Q{i:03d}",
                "category": category,
                "split": "development",
            }
            for i, category in enumerate(
                [
                    "academic",
                    "academic",
                    "technical",
                    "technical",
                    "financial",
                    "scanned",
                ],
                start=1,
            )
        ]

    def test_balanced_argument(self):
        self.assertTrue(parse_args(["--balanced"]).balanced)

    def test_default_sampling(self):
        self.assertFalse(parse_args([]).balanced)

    def test_category_diversity(self):
        selected = select_questions(
            self.questions, "development", 4, balanced=True
        )

        categories = {q["category"] for q in selected}
        self.assertEqual(len(categories), 4)

    def test_respects_limit(self):
        selected = select_questions(
            self.questions, "development", 3, balanced=True
        )

        self.assertEqual(len(selected), 3)

    def test_limit_exceeds_dataset(self):
        selected = select_questions(
            self.questions, "development", 100, balanced=True
        )

        self.assertEqual(len(selected), 6)
        self.assertEqual(
            len({q["question_id"] for q in selected}), 6
        )

    def test_preserves_split(self):
        selected = select_questions(
            self.questions, "test", 5, balanced=True
        )

        self.assertEqual(selected, [])


if __name__ == "__main__":
    unittest.main()

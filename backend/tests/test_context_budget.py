import unittest

from evaluation.run_answer_benchmark import parse_args


class TestContextBudget(unittest.TestCase):

    def test_default_context_budget(self):
        args = parse_args([])
        self.assertEqual(args.max_context_chars, 3000)

    def test_custom_context_budget(self):
        args = parse_args([
            "--expand-context",
            "--max-context-chars", "2000"
        ])

        self.assertTrue(args.expand_context)
        self.assertEqual(args.max_context_chars, 2000)

    def test_zero_context_budget(self):
        with self.assertRaises(SystemExit):
            parse_args(["--max-context-chars", "0"])

    def test_negative_context_budget(self):
        with self.assertRaises(SystemExit):
            parse_args(["--max-context-chars", "-100"])


if __name__ == "__main__":
    unittest.main()

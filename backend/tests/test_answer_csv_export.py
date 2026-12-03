import csv
import tempfile
import unittest

from pathlib import Path
from evaluation.run_answer_benchmark import save_answer_report


class TestAnswerCSVExport(unittest.TestCase):

    def test_csv_export(self):
        report = {
            "results": [{
                "question_id": "Q001",
                "category": "technical",
                "question": "What is HTTP?",
                "expected_answer": "An application protocol.",
                "generated_answer": "An application protocol. [1]",
                "citation_relevance": {
                    "citation_precision": 1.0,
                    "citation_recall": 1.0,
                },
                "citation_metrics": {
                    "citation_validity_rate": 1.0,
                },
            }]
        }

        with tempfile.TemporaryDirectory() as directory:
            save_answer_report(report, directory)

            path = Path(directory) / "answer_evaluation.csv"

            self.assertTrue(path.exists())

            with path.open(encoding="utf-8-sig") as file:
                rows = list(csv.DictReader(file))

            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["question_id"], "Q001")
            self.assertEqual(rows[0]["citation_precision"], "1.0")
            self.assertEqual(rows[0]["correctness"], "")
            self.assertEqual(rows[0]["grounding"], "")


if __name__ == "__main__":
    unittest.main()

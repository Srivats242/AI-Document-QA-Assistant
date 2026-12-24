import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from answer_generator import EmptyAnswerError, generate_answer
from production_budget import (
    CHAT_OVERHEAD_TOKENS, DEFAULT_MODEL, MAX_COMPLETION_TOKENS,
    PROMPT_TOKEN_LIMIT, PROVIDER_TIMEOUT_SECONDS, ContextBudgetError,
    count_prompt_tokens, fit_answer_context,
)
from rag_prompt import build_rag_prompt


class TestProductionBudget(unittest.TestCase):
    def setUp(self):
        self.question = "What happened?"
        self.matches = [
            {"filename": "sample.pdf", "page_number": index,
             "document_id": "sample", "text": "document evidence " * 110}
            for index in range(1, 11)
        ]

    @patch("production_budget.get_gpt_oss_encoding")
    def test_model_aware_count(self, encoding):
        encoding.return_value.encode_ordinary.return_value = [1, 2, 3]
        self.assertEqual(
            count_prompt_tokens("<|start|>text", DEFAULT_MODEL),
            3 + CHAT_OVERHEAD_TOKENS,
        )
        encoding.return_value.encode_ordinary.assert_called_once_with("<|start|>text")

    @patch("production_budget.get_gpt_oss_encoding", return_value=None)
    def test_utf8_fallback(self, encoding):
        self.assertEqual(
            count_prompt_tokens("漢字", DEFAULT_MODEL),
            6 + CHAT_OVERHEAD_TOKENS,
        )

    @patch("production_budget.get_gpt_oss_encoding")
    def test_unknown_model_uses_byte_estimate(self, encoding):
        self.assertEqual(count_prompt_tokens("abc", "other-model"), 3 + CHAT_OVERHEAD_TOKENS)
        encoding.assert_not_called()

    @patch("production_budget.get_gpt_oss_encoding", return_value=None)
    def test_budget_includes_prompt_and_metadata(self, encoding):
        selected = fit_answer_context(self.question, self.matches, DEFAULT_MODEL)
        self.assertTrue(selected)
        self.assertLess(len(selected), len(self.matches))
        self.assertLessEqual(
            count_prompt_tokens(build_rag_prompt(self.question, selected), DEFAULT_MODEL),
            PROMPT_TOKEN_LIMIT,
        )
        self.assertEqual([m["page_number"] for m in selected], list(range(1, len(selected) + 1)))
        for index, match in enumerate(selected):
            self.assertTrue(self.matches[index]["text"].startswith(match["text"]))
            self.assertEqual(match["filename"], self.matches[index]["filename"])
        self.assertEqual(self.matches[0]["text"], "document evidence " * 110)

    @patch("production_budget.get_gpt_oss_encoding", return_value=None)
    def test_unfittable_prompt(self, encoding):
        with self.assertRaises(ContextBudgetError):
            fit_answer_context(self.question, self.matches, DEFAULT_MODEL, budget=10)

    @patch("production_budget.get_gpt_oss_encoding", return_value=None)
    def test_small_sources_are_unchanged(self, encoding):
        matches = [{**self.matches[0], "text": "Evidence."}]
        self.assertEqual(fit_answer_context(self.question, matches, DEFAULT_MODEL), matches)

    def test_combined_budget_has_headroom(self):
        self.assertLess(PROMPT_TOKEN_LIMIT + MAX_COMPLETION_TOKENS, 8000)


class TestProductionGeneration(unittest.TestCase):
    def setUp(self):
        self.matches = [{"filename": "sample.pdf", "page_number": 1, "text": "Evidence."}]
        self.client = Mock()
        self.create = self.client.chat.completions.create

    def response(self, content, finish_reason="stop"):
        return SimpleNamespace(choices=[SimpleNamespace(
            message=SimpleNamespace(content=content), finish_reason=finish_reason
        )])

    @patch("answer_generator.Groq")
    def test_timeout_and_completion_limit(self, groq):
        groq.return_value = self.client
        self.create.return_value = self.response("Evidence [1].")
        self.assertEqual(generate_answer(
            "Question?", self.matches, model=DEFAULT_MODEL, production=True
        ), "Evidence [1].")
        groq.assert_called_once_with(timeout=PROVIDER_TIMEOUT_SECONDS, max_retries=0)
        options = self.create.call_args.kwargs
        self.assertEqual(options["max_completion_tokens"], MAX_COMPLETION_TOKENS)
        self.assertEqual(options["reasoning_effort"], "low")

    def test_no_retry_for_empty_production_response(self):
        self.create.return_value = self.response("")
        with self.assertRaises(EmptyAnswerError):
            generate_answer("Question?", self.matches, client=self.client,
                            model=DEFAULT_MODEL, production=True)
        self.create.assert_called_once()

    def test_no_partial_answer_on_length_limit(self):
        self.create.return_value = self.response("Incomplete answer", "length")
        with self.assertRaises(EmptyAnswerError):
            generate_answer("Question?", self.matches, client=self.client,
                            model=DEFAULT_MODEL, production=True)
        self.create.assert_called_once()

    def test_benchmark_options_unchanged(self):
        self.create.return_value = self.response("Evidence [1].")
        generate_answer("Question?", self.matches, client=self.client, model=DEFAULT_MODEL)
        self.assertNotIn("max_completion_tokens", self.create.call_args.kwargs)
        self.assertNotIn("reasoning_effort", self.create.call_args.kwargs)

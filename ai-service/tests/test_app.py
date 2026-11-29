import json
import unittest
from unittest.mock import Mock, patch

import app as ai_app


class GeminiCallTests(unittest.TestCase):
    def setUp(self):
        self.payload = {
            "project": {"title": "Projet de test"},
            "professors": [{"id": 7, "skills": "Python"}],
        }
        self.result = {
            "required_skills": ["Python"],
            "recommendations": [
                {"professor_id": 7, "score": 100, "reason": "Compétences adaptées"}
            ],
            "jury": {"president": 7, "examiner": None, "supervisor": None},
        }

    @patch.object(ai_app.requests, "post")
    def test_call_llm_uses_gemini_and_parses_json(self, post):
        response = Mock()
        response.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [{"text": json.dumps(self.result, ensure_ascii=False)}]
                    }
                }
            ]
        }
        post.return_value = response

        with patch.object(ai_app, "API_KEY", "test-api-key"), patch.object(
            ai_app, "MODEL", "gemini-3.8-flash"
        ):
            result = ai_app.call_llm(self.payload)

        self.assertEqual(result, self.result)
        args, kwargs = post.call_args
        self.assertEqual(
            args[0],
            "https://generativelanguage.googleapis.com/v1beta/models/"
            "gemini-3.8-flash:generateContent",
        )
        self.assertEqual(kwargs["headers"], {"x-goog-api-key": "test-api-key"})
        self.assertEqual(
            kwargs["json"]["generationConfig"]["responseMimeType"],
            "application/json",
        )
        response.raise_for_status.assert_called_once_with()

    @patch.object(ai_app.requests, "post")
    def test_call_llm_rejects_empty_candidate_list(self, post):
        response = Mock()
        response.json.return_value = {"candidates": []}
        post.return_value = response

        with patch.object(ai_app, "API_KEY", "test-api-key"):
            with self.assertRaisesRegex(ValueError, "aucun candidat"):
                ai_app.call_llm(self.payload)


if __name__ == "__main__":
    unittest.main()

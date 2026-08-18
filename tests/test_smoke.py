from __future__ import annotations

import json
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from api.chat import build_chat_response, handler
from lib.faq_engine import engine
from lib.gemini_client import GeminiClient


class _FakeResponse:
    def __init__(self, text: str):
        self.payload = json.dumps({"candidates": [{"content": {"parts": [{"text": text}]}}]}).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self, _limit=-1):
        return self.payload


class ChatLogicTests(unittest.TestCase):
    def test_local_greeting_works_without_gemini(self):
        result = build_chat_response("hello", gemini=GeminiClient(api_key=""))
        self.assertEqual(result["source"], "local")
        self.assertIn("help", result["answer"].lower())

    def test_general_gemini_question_uses_gemini(self):
        client = GeminiClient(api_key="test-only-key")
        with patch("urllib.request.urlopen", return_value=_FakeResponse("Paris is the capital of France.")):
            result = build_chat_response("What is the capital of France?", gemini=client)
        self.assertEqual(result["source"], "gemini")
        self.assertIn("Paris", result["answer"])

    def test_conversation_history_is_sent_to_gemini(self):
        client = GeminiClient(api_key="test-only-key")
        with patch("urllib.request.urlopen", return_value=_FakeResponse("It is in Europe.")) as mocked:
            build_chat_response(
                "Which continent is it in?",
                history=[
                    {"role": "user", "text": "What is the capital of France?"},
                    {"role": "assistant", "text": "Paris is the capital of France."},
                ],
                gemini=client,
            )
        request = mocked.call_args.args[0]
        body = json.loads(request.data.decode("utf-8"))
        self.assertGreaterEqual(len(body["contents"]), 3)

    def test_database_contact_question_is_grounded(self):
        client = GeminiClient(api_key="test-only-key")
        with patch("urllib.request.urlopen", return_value=_FakeResponse("Call +1 (207) 555-0148.")) as mocked:
            result = build_chat_response("How can I contact your office?", gemini=client)
        self.assertEqual(result["source"], "gemini_with_faq_context")
        request = mocked.call_args.args[0]
        body = json.loads(request.data.decode("utf-8"))
        prompt = body["contents"][-1]["parts"][0]["text"]
        self.assertIn("+1 (207) 555-0148", prompt)

    def test_database_hours_fall_back_without_gemini_key(self):
        result = build_chat_response("Are you open on Saturday?", gemini=GeminiClient(api_key=""))
        self.assertEqual(result["source"], "faq_fallback")
        self.assertIn("Saturday", result["answer"])

    def test_database_payment_fall_back_without_gemini_key(self):
        result = build_chat_response("Which payment methods do you accept?", gemini=GeminiClient(api_key=""))
        self.assertEqual(result["source"], "faq_fallback")
        self.assertTrue(any(word in result["answer"] for word in ("Visa", "Mastercard", "bank transfer")))

    def test_plural_baggage_wording_matches(self):
        match = engine.best("What are the rules for my bags and suitcases?")
        self.assertIsNotNone(match)
        combined = (match.faq.get("question", "") + match.faq.get("answer", "")).lower()
        self.assertIn("baggage", combined)


class RouteTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def get(self, path: str):
        return urllib.request.urlopen(f"http://127.0.0.1:{self.port}{path}", timeout=3)

    def test_root_is_html_not_health_json(self):
        with self.get("/") as response:
            body = response.read().decode("utf-8")
            self.assertIn("text/html", response.headers.get("Content-Type", ""))
            self.assertIn("Wayfarer Travel Desk", body)
            self.assertNotIn('"service":', body)

    def test_rewrite_asset_marker_serves_html(self):
        with self.get("/api/chat?asset=index") as response:
            self.assertIn("text/html", response.headers.get("Content-Type", ""))

    def test_css_and_javascript_load(self):
        with self.get("/styles.css") as response:
            self.assertIn("text/css", response.headers.get("Content-Type", ""))
        with self.get("/script.js") as response:
            self.assertIn("javascript", response.headers.get("Content-Type", ""))

    def test_health_endpoint(self):
        with self.get("/api/chat") as response:
            data = json.loads(response.read().decode("utf-8"))
            self.assertTrue(data["ok"])
            self.assertIn(data["status"], {"ready", "faq_only"})
            self.assertIn("gemini_configured", data)


if __name__ == "__main__":
    unittest.main()

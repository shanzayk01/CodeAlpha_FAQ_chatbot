"""Vercel entrypoint serving the travel support UI and chat API."""
from __future__ import annotations

import json
import mimetypes
import re
import sys
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from lib.faq_engine import DATABASE_ANSWER_THRESHOLD, engine
from lib.gemini_client import FALLBACK_MODEL, PRIMARY_MODEL, GeminiClient, GeminiError

STATIC_BY_PATH = {
    "/": ROOT / "index.html",
    "/index.html": ROOT / "index.html",
    "/styles.css": ROOT / "styles.css",
    "/script.js": ROOT / "script.js",
}
STATIC_BY_ASSET = {
    "index": ROOT / "index.html",
    "styles": ROOT / "styles.css",
    "script": ROOT / "script.js",
}
CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
}
MAX_BODY_BYTES = 24_000

GREETING_RE = re.compile(r"^(hi|hello|hey|hiya|good morning|good afternoon|good evening)[!. ]*$", re.IGNORECASE)
THANKS_RE = re.compile(r"^(thanks|thank you|thank you so much|thx)[!. ]*$", re.IGNORECASE)
GOODBYE_RE = re.compile(r"^(bye|goodbye|see you|see ya)[!. ]*$", re.IGNORECASE)


def local_smalltalk(message: str) -> str | None:
    """Handle tiny conversational turns even when Gemini is unavailable."""
    if GREETING_RE.match(message):
        return "Hi! How can I help you today?"
    if THANKS_RE.match(message):
        return "You’re welcome. What else can I help with?"
    if GOODBYE_RE.match(message):
        return "Goodbye. Have a great day!"
    return None


def _clean_history(value: Any) -> list[dict[str, str]]:
    """Keep only short user/assistant text turns from the browser."""
    if not isinstance(value, list):
        return []
    cleaned: list[dict[str, str]] = []
    for item in value[-10:]:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role", "")).strip().lower()
        if role not in {"user", "assistant"}:
            continue
        text = str(item.get("text", item.get("content", ""))).strip()
        if not text:
            continue
        cleaned.append({"role": role, "text": text[:1200]})
    return cleaned


def build_chat_response(question: str, history: Any = None, gemini: GeminiClient | None = None) -> dict:
    """Answer general questions with Gemini and ground business questions."""
    message = engine.validate_message(question)

    smalltalk = local_smalltalk(message)
    if smalltalk is not None:
        return {
            "ok": True,
            "answer": smalltalk,
            "source": "local",
            "model": None,
            "matched_question": None,
            "confidence": None,
        }

    matches = engine.search(message, top_k=4)
    best = matches[0] if matches else None
    business_specific = engine.is_business_specific(message, matches)
    trusted_context = engine.context_text(matches) if business_specific else ""
    client = gemini or GeminiClient()

    try:
        result = client.generate(message, trusted_context=trusted_context, history=_clean_history(history))
        return {
            "ok": True,
            "answer": result.text,
            "source": "gemini_with_faq_context" if business_specific else "gemini",
            "model": result.model,
            "matched_question": best.faq.get("question") if business_specific and best else None,
            "confidence": round(best.score, 3) if business_specific and best else None,
        }
    except GeminiError:
        if best and (business_specific or best.score >= DATABASE_ANSWER_THRESHOLD):
            return {
                "ok": True,
                "answer": best.faq["answer"],
                "source": "faq_fallback",
                "model": None,
                "matched_question": best.faq.get("question"),
                "confidence": round(best.score, 3),
            }
        return {
            "ok": True,
            "answer": "I’m having trouble reaching the general-answer service right now. Please try again in a moment.",
            "source": "fallback",
            "model": None,
            "matched_question": None,
            "confidence": round(best.score, 3) if best else 0.0,
        }


class handler(BaseHTTPRequestHandler):
    server_version = "WayfarerTravelDesk/1.1"

    def _parsed(self):
        return urlparse(self.path)

    def _common_headers(self) -> None:
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")

    def _send_bytes(self, body: bytes, content_type: str, status: int = 200, cache: str = "no-store") -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self._common_headers()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_json(self, payload: dict, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(body, "application/json; charset=utf-8", status=status)

    def _serve_static(self, file_path: Path) -> None:
        try:
            body = file_path.read_bytes()
        except FileNotFoundError:
            self._send_json({"ok": False, "error": "File not found."}, 404)
            return
        content_type = CONTENT_TYPES.get(file_path.suffix.lower(), mimetypes.guess_type(file_path.name)[0] or "application/octet-stream")
        self._send_bytes(body, content_type, cache="public, max-age=300")

    def _requested_static_file(self) -> Path | None:
        parsed = self._parsed()
        if parsed.path in STATIC_BY_PATH:
            return STATIC_BY_PATH[parsed.path]
        asset = parse_qs(parsed.query).get("asset", [""])[0]
        return STATIC_BY_ASSET.get(asset)

    def do_HEAD(self) -> None:
        self.do_GET()

    def do_GET(self) -> None:
        static_file = self._requested_static_file()
        if static_file is not None:
            self._serve_static(static_file)
            return

        if self._parsed().path == "/api/chat":
            gemini = GeminiClient()
            configured = gemini.configured
            self._send_json({
                "ok": True,
                "service": "Wayfarer Travel Desk",
                "status": "ready" if configured else "faq_only",
                "faq_count": len(engine.faqs),
                "gemini_configured": configured,
                "gemini_key_source": gemini.key_source,
                "primary_model": PRIMARY_MODEL,
                "fallback_model": FALLBACK_MODEL,
                "configuration_help": None if configured else "GEMINI_API_KEY is not available to this deployment. Enable it for the Vercel Production environment and redeploy.",
            })
            return

        self._send_json({"ok": False, "error": "Not found."}, 404)

    def do_POST(self) -> None:
        if self._parsed().path != "/api/chat":
            self._send_json({"ok": False, "error": "Not found."}, 404)
            return

        try:
            length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            length = 0
        if length <= 0 or length > MAX_BODY_BYTES:
            self._send_json({"ok": False, "error": "Invalid request body."}, 400)
            return

        try:
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send_json({"ok": False, "error": "Invalid JSON request."}, 400)
            return
        if not isinstance(payload, dict):
            self._send_json({"ok": False, "error": "Request body must be a JSON object."}, 400)
            return

        question = str(payload.get("question", payload.get("message", "")))
        history = payload.get("history", [])
        try:
            self._send_json(build_chat_response(question, history=history))
        except ValueError as exc:
            self._send_json({"ok": False, "error": str(exc)}, 400)
        except Exception:
            self._send_json({"ok": False, "error": "Travel support is temporarily unavailable. Please try again."}, 500)

    def log_message(self, format: str, *args) -> None:  # noqa: A003
        return

"""Minimal server-side Gemini REST client.

The API key is read only on the server and sent in the x-goog-api-key header.
It is never placed in a URL, browser response, or log message.
"""
from __future__ import annotations

import json
import os
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

PRIMARY_MODEL = "gemini-3.5-flash-lite"
FALLBACK_MODEL = "gemini-3.1-flash-lite"
API_ROOT = "https://generativelanguage.googleapis.com/v1beta/models"
REQUEST_TIMEOUT_SECONDS = 18
MAX_HISTORY_MESSAGES = 10
MAX_HISTORY_TEXT = 1200


class GeminiError(RuntimeError):
    """Safe Gemini failure that never includes request secrets."""


@dataclass(frozen=True)
class GeminiResult:
    text: str
    model: str


SYSTEM_INSTRUCTION = """You are the customer support assistant for Wayfarer Travel Desk.

Answer naturally and directly in plain English. You can answer general knowledge and normal conversational questions, not only travel questions.

Rules:
- Never invent Wayfarer Travel Desk policies, prices, fees, addresses, phone numbers, email addresses, opening hours, payment methods, booking status, refund status, baggage limits, visa outcomes, or other business-specific facts.
- When TRUSTED FAQ CONTEXT is provided, use it as the authoritative source for every Wayfarer-specific claim. If the requested Wayfarer fact is not confirmed in the context, say that it is not confirmed and advise the customer to contact the travel desk.
- General non-business questions may be answered from your general knowledge.
- For current visa, immigration, airline, weather, health-entry, legal, medical, financial, or government rules that can change, clearly recommend checking an appropriate current official source.
- Never ask for passwords, PINs, one-time passwords, verification codes, or complete payment-card numbers.
- Do not claim that you checked a live booking, live fare, payment, visa application, refund, or availability unless such information is explicitly present in trusted context.
- Keep answers concise unless the customer asks for detail.
- Avoid markdown tables and sales language.
"""


def _environment_key() -> tuple[str, str | None]:
    """Return the configured API key and the environment variable name used."""
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        value = os.getenv(name, "").strip()
        if value:
            return value, name
    return "", None


def _clean_history(history: Any) -> list[dict[str, Any]]:
    if not isinstance(history, list):
        return []

    cleaned: list[dict[str, Any]] = []
    for item in history[-MAX_HISTORY_MESSAGES:]:
        if not isinstance(item, dict):
            continue
        role = str(item.get("role", "")).strip().lower()
        if role == "assistant":
            role = "model"
        if role not in {"user", "model"}:
            continue
        text = str(item.get("text", item.get("content", ""))).strip()
        if not text:
            continue
        cleaned.append({"role": role, "parts": [{"text": text[:MAX_HISTORY_TEXT]}]})
    return cleaned


class GeminiClient:
    def __init__(self, api_key: str | None = None, timeout: int = REQUEST_TIMEOUT_SECONDS) -> None:
        if api_key is None:
            self.api_key, self.key_source = _environment_key()
        else:
            self.api_key = api_key.strip()
            self.key_source = "argument" if self.api_key else None
        self.timeout = timeout

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def generate(self, question: str, trusted_context: str = "", history: Any = None) -> GeminiResult:
        if not self.configured:
            raise GeminiError("Gemini is not configured.")

        user_text = question.strip()
        if trusted_context:
            user_text = (
                "TRUSTED FAQ CONTEXT:\n"
                + trusted_context
                + "\n\nCUSTOMER QUESTION:\n"
                + question.strip()
                + "\n\nUse the trusted context for every Wayfarer-specific claim."
            )

        contents = _clean_history(history)
        contents.append({"role": "user", "parts": [{"text": user_text}]})

        last_error: GeminiError | None = None
        for model in (PRIMARY_MODEL, FALLBACK_MODEL):
            try:
                return GeminiResult(text=self._call_model(model, contents), model=model)
            except GeminiError as exc:
                last_error = exc

        raise last_error or GeminiError("Gemini request failed.")

    def _call_model(self, model: str, contents: list[dict[str, Any]]) -> str:
        url = f"{API_ROOT}/{model}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": SYSTEM_INSTRUCTION}]},
            "contents": contents,
            "generationConfig": {"maxOutputTokens": 1200},
        }
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            url,
            data=body,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": self.api_key,
                "User-Agent": "WayfarerTravelDesk/1.1",
            },
        )

        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read(1_000_000)
        except urllib.error.HTTPError as exc:
            raise GeminiError(f"Gemini returned HTTP {exc.code}.") from None
        except (urllib.error.URLError, TimeoutError, socket.timeout, OSError):
            raise GeminiError("Gemini network request failed.") from None

        try:
            data = json.loads(raw.decode("utf-8"))
            candidates = data.get("candidates") or []
            parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
            text = "".join(str(part.get("text", "")) for part in parts if isinstance(part, dict)).strip()
        except (json.JSONDecodeError, UnicodeDecodeError, AttributeError, IndexError, TypeError):
            raise GeminiError("Gemini returned an unreadable response.") from None

        if not text:
            raise GeminiError("Gemini returned an empty response.")
        return text

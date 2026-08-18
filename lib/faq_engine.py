"""Travel FAQ retrieval using NLTK tokenization, TF-IDF and cosine similarity."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from nltk.stem.snowball import SnowballStemmer
from nltk.tokenize import RegexpTokenizer
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

ROOT = Path(__file__).resolve().parents[1]
FAQ_PATH = ROOT / "data" / "faqs.json"
AGENCY_FAQ_PATH = ROOT / "data" / "agency_faqs.json"
MAX_MESSAGE_LENGTH = 900
BUSINESS_CONTEXT_THRESHOLD = 0.11
DATABASE_ANSWER_THRESHOLD = 0.18

STOP_WORDS = {"a", "an", "and", "are", "as", "at", "be", "been", "being", "but", "by", "can", "could", "did", "do", "does", "for", "from", "had", "has", "have", "how", "i", "if", "in", "into", "is", "it", "its", "me", "my", "of", "on", "or", "our", "should", "so", "that", "the", "their", "them", "then", "there", "this", "to", "was", "we", "were", "what", "when", "where", "which", "who", "why", "will", "with", "would", "you", "your", "please", "tell", "about"}

ALIASES = {
    "luggage": "baggage", "bags": "baggage", "bag": "baggage", "carry on": "cabin baggage",
    "carry-on": "cabin baggage", "suitcases": "baggage", "suitcase": "baggage", "airfare": "flight fare",
    "plane ticket": "flight ticket", "air ticket": "flight ticket", "planes": "flights", "plane": "flight",
    "reschedule": "change", "rescheduled": "change", "rebook": "change", "rebooking": "change",
    "cancelled": "canceled", "cancellation": "cancel", "cancelling": "cancel", "money back": "refund",
    "refunds": "refund", "hotels": "hotel", "rooms": "room", "visas": "visa", "passports": "passport",
    "payments": "payment", "fees": "fee", "hours": "hour", "opening times": "business hours",
    "opening time": "business hours", "weekends": "weekend", "cats": "pet", "dogs": "pet", "animals": "pet",
    "cat": "pet", "dog": "pet", "animal": "pet", "wheel chair": "wheelchair", "check in": "checkin",
    "checked in": "checkin", "stolen": "lost", "overseas": "abroad",
}

BUSINESS_HINTS = {"agency", "office", "address", "phone", "email", "contact", "hour", "weekend", "holiday", "service", "book", "booking", "flight", "ticket", "fare", "baggage", "hotel", "room", "visa", "passport", "refund", "cancel", "payment", "deposit", "fee", "transfer", "insurance", "package", "tour", "advisor", "emergency", "complaint", "quote", "discount", "promotion", "installment", "card", "cash"}

@dataclass(frozen=True)
class FAQMatch:
    faq: dict[str, Any]
    score: float
    def public(self) -> dict[str, Any]:
        return {"id": self.faq.get("id"), "category": self.faq.get("category", "Travel Support"), "question": self.faq.get("question", ""), "answer": self.faq.get("answer", ""), "score": round(self.score, 3)}

class FAQEngine:
    def __init__(self, faq_path: Path = FAQ_PATH) -> None:
        self.tokenizer = RegexpTokenizer(r"[A-Za-z0-9']+")
        self.stemmer = SnowballStemmer("english")
        base_faqs: list[dict[str, Any]] = json.loads(faq_path.read_text(encoding="utf-8"))
        agency_data = json.loads(AGENCY_FAQ_PATH.read_text(encoding="utf-8"))
        replacements = agency_data.get("placeholder_replacements", {})
        answer_overrides = agency_data.get("answer_overrides", {})
        question_variants = agency_data.get("question_variants", {})
        self.faqs = []
        for original in base_faqs:
            item = json.loads(json.dumps(original))
            for key in ("question", "answer", "category", "source_section"):
                if isinstance(item.get(key), str):
                    item[key] = self._replace_placeholders(item[key], replacements)
            item["questions"] = [self._replace_placeholders(str(value), replacements) for value in (item.get("questions") or [item.get("question", "")])]
            if item.get("id") in answer_overrides:
                item["answer"] = answer_overrides[item["id"]]
            for variant in question_variants.get(item.get("id"), []):
                if variant not in item["questions"]:
                    item["questions"].append(variant)
            self.faqs.append(item)
        self.faqs.extend(agency_data.get("additional_faqs", []))
        self._validate_data()
        self.documents = [self._faq_document(item) for item in self.faqs]
        self.vectorizer = TfidfVectorizer(tokenizer=self._tokenize, preprocessor=None, lowercase=False, token_pattern=None, ngram_range=(1, 2), sublinear_tf=True, norm="l2")
        self.matrix = self.vectorizer.fit_transform(self.documents)
        self.vocabulary = set(self.vectorizer.vocabulary_)

    @staticmethod
    def _replace_placeholders(text: str, replacements: dict[str, str]) -> str:
        for source, target in sorted(replacements.items(), key=lambda item: len(item[0]), reverse=True):
            text = text.replace(source, target)
        return text

    def _validate_data(self) -> None:
        if not isinstance(self.faqs, list) or not self.faqs:
            raise ValueError("FAQ database must be a non-empty JSON array.")
        ids: set[str] = set(); questions: set[str] = set()
        for item in self.faqs:
            faq_id = str(item.get("id", "")).strip(); question = str(item.get("question", "")).strip(); answer = str(item.get("answer", "")).strip()
            if not faq_id or not question or not answer: raise ValueError("Every FAQ needs id, question and answer fields.")
            if faq_id in ids: raise ValueError(f"Duplicate FAQ id: {faq_id}")
            key = re.sub(r"\s+", " ", question.lower())
            if key in questions: raise ValueError(f"Duplicate FAQ question: {question}")
            ids.add(faq_id); questions.add(key)

    def _apply_aliases(self, text: str) -> str:
        normalized = text.lower()
        for source, target in ALIASES.items(): normalized = re.sub(rf"\b{re.escape(source)}\b", target, normalized)
        return normalized

    def _tokenize(self, text: str) -> list[str]:
        output=[]
        for token in self.tokenizer.tokenize(self._apply_aliases(text)):
            token=token.lower().strip("'")
            if token and token not in STOP_WORDS and len(token)>=2: output.append(self.stemmer.stem(token))
        return output

    @staticmethod
    def _faq_document(item: dict[str, Any]) -> str:
        variants=item.get("questions") or [item.get("question", "")]
        return " ".join([item.get("question", ""), " ".join(str(value) for value in variants), item.get("category", ""), item.get("source_section", "")])

    @staticmethod
    def clean_message(message: str) -> str: return re.sub(r"\s+", " ", (message or "").strip())

    def validate_message(self, message: str) -> str:
        message=self.clean_message(message)
        if not message: raise ValueError("Please enter a question.")
        if len(message)>MAX_MESSAGE_LENGTH: raise ValueError(f"Please keep your question under {MAX_MESSAGE_LENGTH} characters.")
        return message

    def search(self, message: str, top_k: int = 4) -> list[FAQMatch]:
        message=self.validate_message(message); query=self.vectorizer.transform([message]); scores=cosine_similarity(query,self.matrix).ravel()
        if scores.size==0: return []
        order=np.argsort(scores)[::-1][:max(1,min(top_k,len(self.faqs)))]
        return [FAQMatch(self.faqs[int(index)],float(scores[int(index)])) for index in order]

    def best(self, message: str) -> FAQMatch | None:
        matches=self.search(message, top_k=1); return matches[0] if matches else None

    def is_business_specific(self, message: str, matches: list[FAQMatch] | None = None) -> bool:
        tokens=set(self._tokenize(message)); hint_tokens={self.stemmer.stem(word) for word in BUSINESS_HINTS}
        if tokens & hint_tokens: return True
        ranked=matches if matches is not None else self.search(message, top_k=1)
        return bool(ranked and ranked[0].score>=BUSINESS_CONTEXT_THRESHOLD)

    def context_text(self, matches: list[FAQMatch], limit: int = 4) -> str:
        sections=[]
        for match in matches[:limit]:
            item=match.faq
            sections.append("FAQ ID: {id}\nCategory: {category}\nQuestion: {question}\nAnswer: {answer}".format(id=item.get("id", ""),category=item.get("category", "Travel Support"),question=item.get("question", ""),answer=item.get("answer", "")))
        return "\n\n---\n\n".join(sections)

engine = FAQEngine()

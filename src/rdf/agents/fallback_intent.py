from __future__ import annotations
import re

# Intent keyword tables. Order matters: first match wins, so put the
# First matching intent wins, so keep more specific intents above broader ones.
_INTENT_KEYWORDS = {
    "equipment_capacity": ["volume", "capacity", "volumen", "kapazität", "fassungsvermögen"],
    "level_monitoring":   ["level", "füllstand", "überwachung", "monitoring", "überwachungssystem", "fill level", "observation"],
}

# Entity pattern: matches things like Tank-B001, Custom-K001.
# Word, hyphen, then a letter+digits code.
_ENTITY_RE = re.compile(r"\b([A-Za-z]+-[A-Za-z]?\d+[A-Za-z]?)\b")

def detect_intent(question: str) -> str:
    """Detect the question type from single keyword matching"""
    q = question.lower()
    for intent, keywords in _INTENT_KEYWORDS.items():
        if any(kw in q for kw in keywords):
            return intent
    return "unsupported"


def detect_entity(question: str) -> str | None:
    """Extract the first equipement-like ID from the question"""
    match = _ENTITY_RE.search(question)
    return match.group(1) if match else None
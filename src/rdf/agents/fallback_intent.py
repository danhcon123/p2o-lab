from __future__ import annotations
import re

# Intent keyword tables. Order matters: first match wins, so put the
# First matching intent wins, so keep more specific intents above broader ones.
_INTENT_KEYWORDS = {
    "explain_path": [
        "why","explain","proof","prove","path",
        "rdf path","connected through","connection path","why is",
        "how is","warum","erklär","erklaer","pfad","nachweis",
    ],
    "equipment_capacity": [
        "volume", "capacity", "volumen", "kapazität",
        "kapazitaet","fassungsvermögen","fassungsvermoegen",
    ],
    "level_monitoring":   [
        "level", "füllstand", "fuellstand", 
        "überwachung","ueberwachung", "monitoring", "überwachungssystem",
        "ueberwachungssystem","fill level", "observation"
    ],
    "instrumentation_overview": [
        "instrument","instruments","instrumentation","sensor","sensors","function","functions",
        "connected to","installed","used for what","messstelle","sensoren","instrumentierung",
        "pif", "pifs", "process instrumentation function","process instrumentation functions",
    ],
}

# Entity pattern: matches things like Tank-B001, Custom-K001.
# Word, hyphen, then a letter+digits code.
_ENTITY_RE = re.compile(r"\b([A-Za-z]+-[A-Za-z]?\d+[A-Za-z]?)\b")

# Short entity pattern: B001, K001, P107
_SHORT_ENTITY_RE = re.compile(r"\b([A-Za-z]?\d{3}[A-Za-z]?)\b")

# PIF/instrument tag pattern: LSHH102A, PSH102, TE102, TT102A.
_PIF_TAG_RE = re.compile(r"\b([A-Z]{1,5}\d{3}[A-Z]?)\b", re.IGNORECASE)

def detect_intent(question: str) -> str:
    """Detect the question type from single keyword matching"""
    q = question.lower()
    for intent, keywords in _INTENT_KEYWORDS.items():
        if any(kw in q for kw in keywords):
            return intent
    return "unsupported"


def detect_intent(question: str) -> str:
    """Detect the question type from simple keyword matching."""
    q = question.lower()
    for intent, keywords in _INTENT_KEYWORDS.items():
        if any(kw in q for kw in keywords):
            return intent
    return "unsupported"


def detect_entity(question: str) -> str | None:
    """
    Extract the first equipment-like ID from the question.

    Examples:
    - Tank-B001 -> Tank-B001
    - B001      -> B001

    The orchestrator will later resolve B001 to Tank-B001 via search_equipment().
    """
    full_match = _ENTITY_RE.search(question)
    if full_match:
        return full_match.group(1)

    short_match = _SHORT_ENTITY_RE.search(question)
    if short_match:
        return short_match.group(1)

    return None


def detect_pif_tag(question: str) -> str | None:
    """
    Extract an instrument/PIF tag from the question.

    Examples:
    - LSHH102A
    - LSL102D
    - PSH102
    - TE102
    - TT102A
    """
    match = _PIF_TAG_RE.search(question)
    return match.group(1).upper() if match else None
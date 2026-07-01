import pytest
from rdf.agents.fallback.fallback_intent import detect_intent, detect_entity


@pytest.mark.parametrize("question,expected", [
    ("How much volume does Tank-B001 have?", "equipment_capacity"),
    ("Does Tank-B001 have filling-level monitoring?", "level_monitoring"),
    ("Welche Füllstandüberwachung hat Tank-B001?", "level_monitoring"),
    ("Does Tank-B001 have Überwachungssystem für Füllstand?", "level_monitoring"),
    ("What is the corrosion risk of Tank-B001 after 10 years?", "unsupported"),
])
def test_detect_intent(question, expected):
    assert detect_intent(question) == expected


@pytest.mark.parametrize("question,expected", [
    ("How much volume does Tank-B001 have?", "Tank-B001"),
    ("Welche Füllstandüberwachung hat Custom-K001?", "Custom-K001"),
    ("A question with no equipment in it", None),
])
def test_detect_entity(question, expected):
    assert detect_entity(question) == expected
from rdf.agents.orchestrator import answer_question
from rdf.agents.fallback.fallback_orchestrator import answer_question_fallback


def test_capacity_question_with_full_label():
    result = answer_question_fallback("What is the capacity of Tank-B001?")
    assert result["status"] == "answered"
    assert result["intent"] == "equipment_capacity"
    assert result["entity"] == "Tank-B001"
    assert "capacity" in result["facts"]


def test_capacity_question_with_short_tag():
    result = answer_question_fallback("What is the capacity of B001?")
    assert result["status"] == "answered"
    assert result["entity"] == "Tank-B001"


def test_capacity_question_with_natural_word():
    result = answer_question_fallback("What is the capacity of the tank?")
    assert result["status"] == "answered"
    assert result["entity"] == "Tank-B001"


def test_instrumentation_overview():
    result = answer_question_fallback("Which instruments are connected to Tank-B001?")
    assert result["status"] == "answered"
    assert result["intent"] == "instrumentation_overview"

    tags = [fn["tag"] for fn in result["facts"]["functions"]]
    assert "LSHH102A" in tags
    assert "PSH102" in tags
    assert "TE102" in tags


def test_explain_specific_pif_path():
    result = answer_question_fallback("Explain why LSHH102A belongs to Tank-B001")
    assert result["status"] == "answered"
    assert result["intent"] == "explain_path"
    assert "explain_equipment_pif_path" in result["tool_calls"]


def test_unsupported_question():
    result = answer_question_fallback("What is the maintenance history of Tank-B001?")
    assert result["status"] == "not_answerable"
    assert result["intent"] == "unsupported"


def test_pifs_question_maps_to_instrumentation_overview():
    result = answer_question_fallback("Which PIFs are on Tank-B001?")
    assert result["status"] == "answered"
    assert result["intent"] == "instrumentation_overview"

    tags = [fn["tag"] for fn in result["facts"]["functions"]]
    assert "TE102" in tags
    assert "PSH102" in tags
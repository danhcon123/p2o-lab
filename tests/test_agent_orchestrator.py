from rdf.agents.orchestrator import answer_question


def test_capacity_question_routes_and_answers():
    t = answer_question("How much volume does Tank-B001 have?")
    assert t["intent"] == "equipment_capacity"
    assert t["entity"] == "Tank-B001"
    assert t["tool_calls"] == ["get_equipment_capacity"]
    assert t["status"] == "answered"
    assert "0.05" in t["answer"]


def test_level_question_routes_and_answers():
    t = answer_question("Does Tank-B001 have Überwachungssystem für Füllstand?")
    assert t["intent"] == "level_monitoring"
    assert t["status"] == "answered"
    assert "LSHH102A" in t["answer"]


def test_unsupported_question_refuses():
    t = answer_question("What is the corrosion risk of Tank-B001 after 10 years?")
    assert t["intent"] == "unsupported"
    assert t["status"] == "not_answerable"
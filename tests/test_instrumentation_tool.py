from rdf.tools.instrumentation import get_instrumentation_functions


def test_instrumentation_answered():
    result = get_instrumentation_functions("Tank-B001")
    assert result["status"] == "answered"
    assert len(result["functions"]) == 6


def test_instrumentation_has_all_categories():
    result = get_instrumentation_functions("Tank-B001")
    tags = {f["tag"] for f in result["functions"]}
    # level, pressure, and temperature all present in the overview
    assert {"LSHH102A", "PSH102", "TE102"} <= tags


def test_instrumentation_carries_function_codes():
    result = get_instrumentation_functions("Tank-B001")
    by_tag = {f["tag"]: f for f in result["functions"]}
    assert by_tag["LSHH102A"]["category"] == "L"
    assert by_tag["LSHH102A"]["function_code"] == "SHHA"


def test_instrumentation_unknown_equipment():
    result = get_instrumentation_functions("Tank-NOPE")
    assert result["status"] != "answered"
    assert result["functions"] == []

def test_instrumentation_works_on_other_equipment():
    result = get_instrumentation_functions("Custom-K001")
    assert result["status"] == "answered"
    tags = {f["tag"] for f in result["functions"]}
    assert tags == {"TE109", "TT109"}
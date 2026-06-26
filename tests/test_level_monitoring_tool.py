from rdf.tools.level_monitoring import get_level_monitoring


def test_level_monitoring_answered():
    result = get_level_monitoring("Tank-B001")
    assert result["status"] == "answered"
    assert result["has_level_monitoring"] is True
    for tag in ("LSHH102A", "LSL102D", "LSM102C"):
        assert tag in result["functions"]


def test_level_monitoring_excludes_non_level():
    result = get_level_monitoring("Tank-B001")
    for tag in ("PSH102", "TE102", "TT102A"):
        assert tag not in result["functions"]


def test_level_monitoring_uses_category_filter():
    result = get_level_monitoring("Tank-B001")
    assert result["filter_method"] == "pif_category"
    assert result["filter_property"] == "dexpi:processInstrumentationFunctionCategory"
    assert result["filter_value"] == "L"


def test_level_monitoring_unknown_equipment():
    result = get_level_monitoring("Tank-NOPE")
    assert result["status"] != "answered"
    assert result["has_level_monitoring"] is False
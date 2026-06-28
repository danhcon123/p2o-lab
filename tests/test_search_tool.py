from rdf.tools.search import search_equipment, search_pifs, search_predicates


def test_search_equipment_finds_tank():
    result = search_equipment("B001")
    assert result["status"] == "answered"

    labels = {candidate["label"] for candidate in result["candidates"]}
    assert "Tank-B001" in labels


def test_search_equipment_empty_query():
    result = search_equipment("")
    assert result["status"] == "invalid_input"
    assert result["candidates"] == []


def test_search_equipment_excludes_nozzles():
    result = search_equipment("B001")

    all_types = {
        t
        for candidate in result["candidates"]
        for t in candidate["types"]
    }

    assert "Nozzle" not in all_types
    assert "Chamber" not in all_types


def test_search_finds_tank_by_partial():
    result = search_equipment("b001")   # lowercase, partial
    labels = {c["label"] for c in result["candidates"]}
    assert "Tank-B001" in labels


def test_search_excludes_non_equipment():
    # "b001" also appears in nozzles, segments, chambers — none should show up
    result = search_equipment("b001")
    labels = {c["label"] for c in result["candidates"]}
    assert not any(l.startswith("Nozzle-") for l in labels)
    assert not any(l.startswith("SEG-") for l in labels)
    assert "Chamber_B001_Main" not in labels


def test_search_no_match():
    result = search_equipment("zzz-nonexistent")
    assert result["status"] == "no_data"
    assert result["candidates"] == []


"""Tests for tools/search_pifs.py — find instruments by tag or by kind."""

def test_search_by_kind_level():
    result = search_pifs("level")
    assert result["status"] == "answered"
    tags = {c["tag"] for c in result["candidates"]}
    assert tags == {"LSHH102A", "LSL102D", "LSM102C"}


def test_search_by_kind_pressure():
    result = search_pifs("pressure")
    tags = {c["tag"] for c in result["candidates"]}
    assert tags == {"PSH102", "PT101A", "PT101C", "PT105A"}


def test_search_by_tag():
    result = search_pifs("LSHH102A")
    assert result["status"] == "answered"
    assert len(result["candidates"]) == 1
    assert result["candidates"][0]["tag"] == "LSHH102A"
    assert result["candidates"][0]["category_name"] == "level"


def test_search_by_german_kind():
    # German users type "Füllstand" / "Druck" instead of level / pressure.
    assert {c["tag"] for c in search_pifs("Füllstand")["candidates"]} == {"LSHH102A", "LSL102D", "LSM102C"}
    assert {c["tag"] for c in search_pifs("Druck")["candidates"]} == {"PSH102", "PT101A", "PT101C", "PT105A"}

def test_empty_query_is_invalid():
    assert search_pifs("")["status"] == "invalid_input"
    assert search_pifs("   ")["status"] == "invalid_input"


def test_no_match_is_no_data():
    assert search_pifs("nonsense")["status"] == "no_data"


"""Tests for tools/search_predicates.py — find property names by rough word."""

def test_find_volume_property():
    names = {c["name"] for c in search_predicates("volume")["candidates"]}
    assert "nominalCapacityVolume" in names


def test_find_nozzle_property():
    names = {c["name"] for c in search_predicates("nozzle")["candidates"]}
    assert "hasNozzle" in names


def test_empty_query_is_invalid():
    assert search_predicates("")["status"] == "invalid_input"
    assert search_predicates("   ")["status"] == "invalid_input"


def test_no_match_is_no_data():
    assert search_predicates("zzz")["status"] == "no_data"


def test_noise_properties_are_skipped():
    # rdfs:label and the labels string should never show up as candidates.
    names = {c["name"] for c in search_predicates("label")["candidates"]}
    assert "label" not in names
    assert "labels" not in names
from rdf.tools.search import search_equipment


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
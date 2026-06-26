from rdf.tools.capacity import get_equipment_capacity


def test_capacity_answered():
    result = get_equipment_capacity("Tank-B001")
    assert result["status"] == "answered"
    assert result["capacity"] == "0.05"   # what's in the graph; source of truth
    assert result["unit"] == "m3"


def test_capacity_unknown_equipment():
    result = get_equipment_capacity("Tank-NOPE")
    assert result["status"] != "answered"
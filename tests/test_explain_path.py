"""Tests for tools/explain_path.py.
 
The central guarantee: explain_equipment_pif_path can prove EXACTLY the PIFs
that get_instrumentation_functions returns — no more, no fewer. If the answer
tool and the proof tool ever drift apart, the identity test fails loudly.
"""
from rdf.tools.explain_path import explain_equipment_pif_path
from rdf.tools.instrumentation import get_instrumentation_functions

EQUIPMENT = "Tank-B001"
 
 
def test_proof_trace_shape():
    result = explain_equipment_pif_path(EQUIPMENT, "PIF_LSHH102A")
    assert result["status"] == "answered"
    assert result["inferred_relation"] == (
        "Tank-B001 hazop:hasPIF PIF_LSHH102A"
    )
    assert result["reasoning"] == {
        "predicate": "hazop:hasPIF",
        "explicitly_asserted": False,
        "available_after_reasoning": True,
        "entailed_by_owl_rl": True,
    }
    assert result["path"] == [
        "Tank-B001 dexpi:hasChamber Chamber_B001_Main",
        "SensingNozzle_LSHH102A dexpi:hasChamber Chamber_B001_Main",
        "PSGF_LSHH102A dexpi:hasSensingLocation SensingNozzle_LSHH102A",
        "PIF_LSHH102A dexpi:hasProcessSignalGeneratingFunction PSGF_LSHH102A",
    ]
 
 
def test_proof_set_equals_answer_set():
    answer = get_instrumentation_functions(EQUIPMENT)
    assert answer["status"] == "answered"
    answer_pifs = {f["pif_label"] for f in answer["functions"]}
 
    proven = {
        pif for pif in answer_pifs
        if explain_equipment_pif_path(EQUIPMENT, pif)["status"] == "answered"
    }
    assert proven == answer_pifs
 
 
def test_pif_from_other_equipment_is_not_provable():
    # PIF_TE109 is instrumentation of Custom-K001, not Tank-B001.
    result = explain_equipment_pif_path(EQUIPMENT, "PIF_TE109")
    assert result["status"] == "not_found"
    assert result["path"] == []
    assert result["reasoning"]["available_after_reasoning"] is False
 
 
def test_unknown_labels_return_not_found():
    assert explain_equipment_pif_path("Tank-DOES-NOT-EXIST", "PIF_LSHH102A")["status"] == "not_found"
    assert explain_equipment_pif_path(EQUIPMENT, "PIF_NOPE")["status"] == "not_found"
 

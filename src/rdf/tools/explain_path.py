from __future__ import annotations
from rdflib import Literal
from .graph_store import load_graph

# Proof that a PIF belongs to an equipment ,retracing the SAME nozzle join that
# get_instrumentation_functions() uses to produce the answer. Direction in the
# trace is written equipment -> nozzle <- sgf <- pif so it reads as ownership:
# the equipment owns the sensing nozzle; the signal function senses there; the
# PIF generates from that signal function.
_PROOF = """
PREFIX dexpi: <http://www.dexpi.org#>
PREFIX rdfs:  <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?sgf_label ?sl_label WHERE {
  ?equipment rdfs:label ?equipment_label .
  ?pif rdfs:label ?pif_label .
  ?pif dexpi:hasProcessSignalGeneratingFunction ?sgf .
  ?sgf dexpi:hasSensingLocation ?sl .
  ?equipment dexpi:hasNozzle ?sl .
  ?sgf rdfs:label ?sgf_label .
  ?sl rdfs:label ?sl_label .
  FILTER(STR(?equipment_label) = ?eq_target)
  FILTER(STR(?pif_label) = ?pif_target)
}
"""

def explain_equipment_pif_path(equipment_id: str, pif_label: str) -> dict:
    """Return the RDF path proving pif_label is instrumentation of equipment_id.
 
    Both arguments are rdfs:label values (e.g. "Tank-B001", "PIF_LSHH102A"),
    matching what get_instrumentation_functions returns as pif_label.
    """
    graph = load_graph()
    rows = list(graph.query(_PROOF, initBindings={
        "eq_target": Literal(equipment_id),
        "pif_target": Literal(pif_label),
    }))
    if not rows:
        # No nozzle-join path: either the equipment/pif label doesn't exist, or
        # the PIF is not instrumentation of this equipment. Same not_found
        # convention as get_instrumentation_functions — distinguishing the two
        # would need entity-type validation we deferred to the LLM step.
        return {
            "equipment": equipment_id,
            "pif": pif_label,
            "path": [],
            "status": "not_found",
        }
 
    sgf_label = str(rows[0].sgf_label)
    sl_label = str(rows[0].sl_label)
    path = [
        f"{equipment_id} dexpi:hasNozzle {sl_label}",
        f"{sgf_label} dexpi:hasSensingLocation {sl_label}",
        f"{pif_label} dexpi:hasProcessSignalGeneratingFunction {sgf_label}",
    ]
    return {
        "equipment": equipment_id,
        "pif": pif_label,
        "path": path,
        "status": "answered",
    }

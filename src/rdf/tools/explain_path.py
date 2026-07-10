from __future__ import annotations

from rdflib import Graph, Literal

from .graph_store import load_reasoned_graph, load_unreasoned_graph


_HAS_PIF = """
PREFIX hazop: <http://p2o.tu-dresden.de/hazop#>
PREFIX rdfs:  <http://www.w3.org/2000/01/rdf-schema#>

ASK {
  ?equipment rdfs:label ?equipment_label .
  ?pif rdfs:label ?pif_label .
  ?equipment hazop:hasPIF ?pif .

  FILTER(STR(?equipment_label) = ?eq_target)
  FILTER(STR(?pif_label) = ?pif_target)
}
"""


# Reconstruct the explicit statements supporting the OWL property chain:
# equipment -> chamber <- sensing nozzle <- signal function <- PIF.
_PROOF = """
PREFIX dexpi: <http://www.dexpi.org#>
PREFIX rdfs:  <http://www.w3.org/2000/01/rdf-schema#>

SELECT DISTINCT ?chamber_label ?sgf_label ?sl_label WHERE {
  ?equipment rdfs:label ?equipment_label .
  ?pif rdfs:label ?pif_label .
  ?equipment dexpi:hasChamber ?chamber .
  ?sl dexpi:hasChamber ?chamber .
  ?pif dexpi:hasProcessSignalGeneratingFunction ?sgf .
  ?sgf dexpi:hasSensingLocation ?sl .
  ?chamber rdfs:label ?chamber_label .
  ?sgf rdfs:label ?sgf_label .
  ?sl rdfs:label ?sl_label .

  FILTER(STR(?equipment_label) = ?eq_target)
  FILTER(STR(?pif_label) = ?pif_target)
}
"""


def _has_pif_relation(
    graph: Graph,
    equipment_id: str,
    pif_label: str,
) -> bool:
    result = graph.query(
        _HAS_PIF,
        initBindings={
            "eq_target": Literal(equipment_id),
            "pif_target": Literal(pif_label),
        },
    )
    return bool(result.askAnswer)


def explain_equipment_pif_path(equipment_id: str, pif_label: str) -> dict:
    """Verify an OWL-derived equipment-PIF relation and explain its RDF path."""
    unreasoned_graph = load_unreasoned_graph()
    reasoned_graph = load_reasoned_graph()

    explicitly_asserted = _has_pif_relation(
        unreasoned_graph, equipment_id, pif_label
    )
    available_after_reasoning = _has_pif_relation(
        reasoned_graph, equipment_id, pif_label
    )
    reasoning = {
        "predicate": "hazop:hasPIF",
        "explicitly_asserted": explicitly_asserted,
        "available_after_reasoning": available_after_reasoning,
        "entailed_by_owl_rl": (
            available_after_reasoning and not explicitly_asserted
        ),
    }

    if not available_after_reasoning:
        return {
            "equipment": equipment_id,
            "pif": pif_label,
            "path": [],
            "reasoning": reasoning,
            "status": "not_found",
        }

    rows = list(
        unreasoned_graph.query(
            _PROOF,
            initBindings={
                "eq_target": Literal(equipment_id),
                "pif_target": Literal(pif_label),
            },
        )
    )
    if not rows:
        return {
            "equipment": equipment_id,
            "pif": pif_label,
            "path": [],
            "reasoning": reasoning,
            "error": (
                "Inferred relation exists, but its supporting RDF path "
                "was not found."
            ),
            "status": "not_found",
        }

    chamber_label = str(rows[0].chamber_label)
    sgf_label = str(rows[0].sgf_label)
    sl_label = str(rows[0].sl_label)
    path = [
        f"{equipment_id} dexpi:hasChamber {chamber_label}",
        f"{sl_label} dexpi:hasChamber {chamber_label}",
        f"{sgf_label} dexpi:hasSensingLocation {sl_label}",
        f"{pif_label} dexpi:hasProcessSignalGeneratingFunction {sgf_label}",
    ]
    return {
        "equipment": equipment_id,
        "pif": pif_label,
        "inferred_relation": f"{equipment_id} hazop:hasPIF {pif_label}",
        "reasoning": reasoning,
        "path": path,
        "status": "answered",
    }

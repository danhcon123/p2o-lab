from __future__ import annotations
from rdflib import Literal
from .graph_store import load_graph

_RESOLVE_LABEL = """
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?eq WHERE { ?eq rdfs:label ?label . FILTER(STR(?label) = ?target) }
"""

_READ_NOZZLES = """
PREFIX dexpi: <http://www.dexpi.org#>
SELECT ?nozzle WHERE { ?eq dexpi:hasNozzle ?nozzle }
"""


def get_nozzle(equipment_id: str) -> dict:
    graph = load_graph()

    # 1. resolve label -> equipment node (the reusable pattern)
    label_rows = list(graph.query(_RESOLVE_LABEL, initBindings={"target": Literal(equipment_id)}))
    if not label_rows:
        return {"equipment": equipment_id, "status": "not_found"}

    # 2. read the capacity triple
    cap_rows = list(graph.query(_READ_NOZZLES, initBindings={"eq": label_rows[0][0]}))
    if not cap_rows:
        return {"equipment": equipment_id, "status": "no_data"}

    # Return all unique Nozzles
    nozzles = sorted({
        str(row[0]).strip()
        for row in cap_rows
    })
    
    return {
        "equipment": equipment_id,
        "nozzle": nozzles,
        "status": "answered",
    }


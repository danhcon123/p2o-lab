from __future__ import annotations
from rdflib import Literal
from .graph_store import load_graph

_RESOLVE_LABEL = """
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?eq WHERE { ?eq rdfs:label ?label . FILTER(STR(?label) = ?target) }
"""

_READ_CAPACITY = """
PREFIX dexpi: <http://www.dexpi.org#>
SELECT ?capacity WHERE { ?eq dexpi:nominalCapacityVolume ?capacity }
"""


def get_equipment_capacity(equipment_id: str) -> dict:
    graph = load_graph()

    # 1. resolve label -> equipment node (the reusable pattern)
    label_rows = list(graph.query(_RESOLVE_LABEL, initBindings={"target": Literal(equipment_id)}))
    if not label_rows:
        return {"equipment": equipment_id, "status": "not_found"}

    # 2. read the capacity triple
    cap_rows = list(graph.query(_READ_CAPACITY, initBindings={"eq": label_rows[0][0]}))
    if not cap_rows:
        return {"equipment": equipment_id, "status": "no_data"}

    raw = str(cap_rows[0][0]).strip()       # "0.05 m3"
    parts = raw.split(maxsplit=1)
    return {
        "equipment": equipment_id,
        "capacity": parts[0] if parts else "",
        "unit": parts[1] if len(parts) > 1 else "",
        "status": "answered",
    }


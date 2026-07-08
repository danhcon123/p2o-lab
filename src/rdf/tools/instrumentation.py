from __future__ import annotations
from rdflib import Literal
from .graph_store import load_graph

# Query all PIFs connected to an equipment through the equipment -> sensing nozzle <- SGF <- PIF path.
# DISTINCT avoids duplicate rows if multiple RDF paths describe the same function
_CHAMBER_PIFS = """
PREFIX dexpi: <http://www.dexpi.org#>
PREFIX rdfs:  <http://www.w3.org/2000/01/rdf-schema#>
SELECT DISTINCT ?pif_label ?tag ?category ?function_code WHERE {
  ?equipment dexpi:hasNozzle ?sl .
  ?sgf dexpi:hasSensingLocation ?sl .
  ?pif dexpi:hasProcessSignalGeneratingFunction ?sgf .
  ?equipment rdfs:label ?equipment_label .
  ?pif rdfs:label ?pif_label .
  OPTIONAL { ?pif dexpi:processInstrumentationFunctionNumber ?tag . }
  OPTIONAL { ?pif dexpi:processInstrumentationFunctionCategory ?category . }
  OPTIONAL { ?pif dexpi:processInstrumentationFunctions ?function_code . }
  FILTER(STR(?equipment_label) = ?target)
}
ORDER BY ?pif_label
"""

# Human-readable names for known PIF categories.
_CATEGORY_NAMES = {
    "L": "level", 
    "P": "pressure", 
    "T": "temperature"
}


def _tag_from_label(pif_label: str) -> str:
    """Fallback: derive the tag from the PIF label."""
    return pif_label.removeprefix("PIF_")


def get_instrumentation_functions(equipment_id: str) -> dict:
    """Return all PIFs connected to an equipment through its sensing nozzles."""
    graph = load_graph()

    # Bind the selected equipment label into the chamber-based SPARQL query.
    rows = list(graph.query(_CHAMBER_PIFS, initBindings={"target": Literal(equipment_id)}))

    if not rows:
        # Single not_found on purpose. Distinguishing "no such equipment" from
        # "equipment exists but has no instruments" would require resolving the
        # label AND checking it's an equipment type — the graph labels thousands
        # of non-equipment nodes (pipe segments, nozzles, valves), so a bare
        # label-exists check would wrongly report "no_data" for a pipe segment.
        # Revisit when/if entity-type validation is added (likely the LLM step).
        return {
            "equipment": equipment_id,
            "functions": [],
            "status": "not_found",
        }

    functions = []
    # Convert RDF rows into a JSON-friendly result structure.
    for pif_label, tag, category, function_code in rows:
        cat = str(category) if category is not None else None
        functions.append({
            "tag": str(tag) if tag is not None else _tag_from_label(str(pif_label)),
            "pif_label": str(pif_label),
            "category": cat,
            "category_name": _CATEGORY_NAMES.get(cat, "unknown") if cat else None,
            "function_code": str(function_code) if function_code is not None else None,
        })

    return {"equipment": equipment_id, "functions": functions, "status": "answered"}
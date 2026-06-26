from __future__ import annotations
from rdflib import Literal
from .graph_store import load_graph

# Query all PIFs connected to an equipment chamber. 
# category "L" means level-related instrumentation. 
# Category-based filtering is preferred over checking tag names.
_CHAMBER_PIFS = """
PREFIX dexpi: <http://www.dexpi.org#>
PREFIX rdfs:  <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?pif_label ?category WHERE {
  ?equipment dexpi:hasChamber ?chamber .
  ?sl  dexpi:hasChamber ?chamber .
  ?sgf dexpi:hasSensingLocation ?sl .
  ?pif dexpi:hasProcessSignalGeneratingFunction ?sgf .
  ?equipment rdfs:label ?equipment_label .
  ?pif rdfs:label ?pif_label .
  OPTIONAL { ?pif dexpi:processInstrumentationFunctionCategory ?category }
  FILTER(STR(?equipment_label) = ?target)
}
ORDER BY ?pif_label
"""
# DEXPI category value for level instrumentation.
LEVEL_CATEGORY = "L"
# Fallback when no category is available in the RDF graph.
LEVEL_PREFIX = "LS"   # fallback only, used when category is missing


def _tag(pif_label: str) -> str:
    """Return the readable instrument tag without the PIF_ prefix."""
    return pif_label.removeprefix("PIF_")


def get_level_monitoring(equipment_id: str) -> dict:
    """Check whether an equipment has level-monitoring functions."""
    graph = load_graph()
    # Bind the selected equipment label into the SPARQL query.
    rows = list(graph.query(_CHAMBER_PIFS, initBindings={"target": Literal(equipment_id)}))
    # No chamber-linked PIFs were found for this equipment.
    if not rows:
        return {
            "equipment": equipment_id,
            "has_level_monitoring": False,
            "status": "not_found",
        }

    # Use category filtering if the graph provides category values.
    have_categories = any(r[1] is not None for r in rows)

    included, excluded = [], []
    if have_categories:
        filter_method = "pif_category"
        # Include only PIFs with category L.
        for pif_label, category in rows:
            tag = _tag(str(pif_label))
            cat = str(category) if category is not None else None
            (included if cat == LEVEL_CATEGORY else excluded).append(tag)
    else:
        filter_method = "tag_prefix_fallback"

        # Fallback: infer level monitoring from tag prefix, e.g. LSHH, LSL.
        for pif_label, _ in rows:
            tag = _tag(str(pif_label))
            (included if tag.startswith(LEVEL_PREFIX) else excluded).append(tag)
    
    # Return both matching and excluded functions for traceability.
    result = {
        "equipment": equipment_id,
        "has_level_monitoring": len(included) > 0,
        "filter_method": filter_method,
        "functions": included,
        "excluded": excluded,
        "status": "answered" if included else "no_data",
    }
    # Add RDF filter details when category-based filtering was used.
    if filter_method == "pif_category":
        result["filter_property"] = "dexpi:processInstrumentationFunctionCategory"
        result["filter_value"] = LEVEL_CATEGORY
    return result
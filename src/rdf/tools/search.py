from __future__ import annotations

from rdflib import Literal

from .graph_store import load_graph


# ================================================================
# SEARCH EQUIPMENT
# ================================================================

# Internal graph objects that users normally do not ask for directly.
# Keep valves/strainers searchable because they may be valid plant items.
_NON_USER_ITEM_TYPES = {
    "Chamber",
    "Nozzle",
    "PipingNode",
    "PipeTee",
    "PipingNetworkSegment",
    "PipingNetworkSystem",
    "FlowInPipeOffPageConnector",
    "FlowOutPipeOffPageConnector",
    "ProcessInstrumentationFunction",
    "ProcessSignalGeneratingFunction",
    "MeasuringLineFunction",
}

_QUERY_ALIASES = {
    "valve": "Valve",
    "valves": "Valve",
    "ball valve": "BallValve",
    "ball valves": "BallValve",
    "ballvalve": "BallValve",
    "ballvalves": "BallValve",
    "pump": "Pump",
    "pumps": "Pump",
    "tank": "Tank",
    "tanks": "Tank",
    "vessel": "Vessel",
    "vessels": "Vessel",
    "heat exchanger": "HeatExchanger",
    "heat exchangers": "HeatExchanger",
}

_DEXPI = "http://www.dexpi.org#"

_SEARCH = """
PREFIX rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT DISTINCT ?resource ?label ?type WHERE {
  ?resource rdf:type ?type .
  ?resource rdfs:label ?label .
  FILTER(CONTAINS(LCASE(STR(?label)), LCASE(STR(?needle))))
}
ORDER BY ?label
"""

_SEARCH_V1 = """
PREFIX rdf:  <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT DISTINCT ?resource ?label ?type WHERE {
  ?resource rdf:type ?type .
  ?resource rdfs:label ?label .
  
  BIND(STRAFTER(STR(?type), "#") AS ?typeLocalHash)
  BIND(REPLACE(STR(?type), "^.*/", "") AS ?typeLocalSlash)
  BIND(IF(?typeLocalHash != "", ?typeLocalHash, ?typeLocalSlash) AS ?typeLocal)
  
  FILTER(
    CONTAINS(LCASE(STR(?label)), LCASE(STR(?needle))) ||
    CONTAINS(LCASE(STR(?typeLocal)), LCASE(STR(?needle)))
  )
}
ORDER BY ?label
"""

def _local_name(uri: str) -> str:
    """Return compact local name from a URI."""
    if uri.startswith(_DEXPI):
        return uri.removeprefix(_DEXPI)
    if "#" in uri:
        return uri.rsplit("#", 1)[-1]
    return uri.rsplit("/", 1)[-1]


def search_equipment(query: str) -> dict:
    """
    Search user-facing plant items by label.
    Finds tanks/pumps. It's built to ignore instruments.
    """

    needle = query.strip()
    needle = _QUERY_ALIASES.get(needle.lower(), needle)
    if not needle:
        return {
            "query": query,
            "candidates": [],
            "status": "invalid_input",
        }

    graph = load_graph()
    rows = list(graph.query(_SEARCH_V1, initBindings={"needle": Literal(needle)}))

    by_uri: dict[str, dict] = {}

    for resource, label, type_uri in rows:
        resource_uri = str(resource)
        type_name = _local_name(str(type_uri))

        if type_name in _NON_USER_ITEM_TYPES:
            continue

        if resource_uri not in by_uri:
            by_uri[resource_uri] = {
                "label": str(label),
                "uri": resource_uri,
                "types": [],
            }

        if type_name not in by_uri[resource_uri]["types"]:
            by_uri[resource_uri]["types"].append(type_name)

    candidates = list(by_uri.values())

    return {
        "query": query,
        "candidates": candidates,
        "normalized_query": needle,
        "count": len(candidates),
        "status": "answered" if candidates else "no_data",
    }


# ================================================================
# SEARCH INSTRUMENTS
# ================================================================

# Everyday word -> DEXPI instrument category code.
# Let use type "level" instead of having to know the code is "L"
_KIND_TO_CATEGORY = {
    # Füllstand
    "level": "L",
    "füllstand": "L",
    "fuellstand": "L",
    "stand": "L",
    # Pressure
    "druck": "P",
    "pressure": "P",
    # Temperatur
    "temperature": "T",
    "temperatur": "T",
    "temp": "T",
    # Flow
    "flow": "F",
    "durchfluss": "F",
    "fluss": "F",
}

# Code -> everyday word, for the human-readable name in the result.
_CATEGORY_NAMES = {"L": "level", "P": "pressure", "T": "temperature", "F": "flow"}

# Grab every instrument (PIF) with the fields we search on. This is the 
# OPPOSITE of search_equipment: there we hide instruments, here we want only them.
_ALL_PIFS = """
PREFIX rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
PREFIX dexpi: <http://www.dexpi.org#>
SELECT ?label ?number ?category ?function_code WHERE {
  ?pif rdf:type dexpi:ProcessInstrumentationFunction .
  ?pif rdfs:label ?label .
  OPTIONAL { ?pif dexpi:processInstrumentationFunctionNumber ?number . }
  OPTIONAL { ?pif dexpi:processInstrumentationFunctionCategory ?category . }
  OPTIONAL { ?pif dexpi:processInstrumentationFunctions ?function_code . }
}
ORDER BY ?label
"""

def search_pifs(query: str) -> dict:
    """Search instruments by tag (e.g. 'LSHH102A') or by category (e.g. 'level')."""
    needle = query.strip()
    if not needle:
        return {
            "query": query,
            "candidates": [],
            "status": "invalid_input",
        }
    
    needle_lc = needle.lower()
    wanted_category = _KIND_TO_CATEGORY.get(needle_lc) # "level" -> "L", else None
    
    graph = load_graph()
    candidates = []
    for label, number, category, function in graph.query(_ALL_PIFS):
        label_s = str(label)
        number_s = str(number) if number is not None else ""
        category_s = str(category) if category is not None else None

        # Keep this instrument if the query matches its kind OR its tag text.
        matches_kind = wanted_category is not None and category_s == wanted_category
        matches_tag = needle_lc in label_s.lower() or needle_lc in number_s.lower()


        if matches_kind or matches_tag:
            candidates.append({
                "label": label_s,
                "tag": number_s or label_s.removeprefix("PIF_"),
                                "category": category_s,
                "category_name": _CATEGORY_NAMES.get(category_s, "unknown") if category_s else None,
                "function_code": str(function) if function is not None else None,
            })

    return {
        "query": query,
        "candidates": candidates,
        "status": "answered" if candidates else "no_data",
    }

# ================================================================
# SEARCH PREDICATES
# ================================================================

# Structural / noise properties a user would never ask about by name.
_SKIP = {"label", "label_description", "labels", "type"}
 
# List every distinct property (predicate) used in the graph, with its name.
_ALL_PREDICATES = """
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT DISTINCT ?predicate WHERE {
  ?s ?predicate ?o .
}
ORDER BY ?predicate
"""
 
def search_predicates(query: str) -> dict:
    """Search property names by a rough word (e.g. 'volume' -> nominalCapacityVolume)."""
    needle = query.strip()
    if not needle:
        return {"query": query, "candidates": [], "status": "invalid_input"}
 
    needle_lc = needle.lower()
    graph = load_graph()
    seen = set()
    candidates = []
    for (predicate,) in graph.query(_ALL_PREDICATES):
        uri = str(predicate)
        name = _local_name(uri)
        if name in _SKIP or name in seen:
            continue
        if needle_lc in name.lower():
            seen.add(name)
            candidates.append({"name": name, "uri": uri})
 
    return {
        "query": query,
        "candidates": candidates,
        "status": "answered" if candidates else "no_data",
    }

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

# Everyday phrases -> broad PIF category.
# These should return all instruments in that category.
_PIF_CATEGORY_ALIASES = {
    "temperature sensor": "temperature",
    "temperature sensors": "temperature",
    "temperature instrument": "temperature",
    "temperature instruments": "temperature",
    "temp sensor": "temperature",
    "temp sensors": "temperature",

    "level sensor": "level",
    "level sensors": "level",
    "filling level sensor": "level",
    "füllstand sensor": "füllstand",
    "füllstandssensor": "füllstand",

    "pressure sensor": "pressure",
    "pressure sensors": "pressure",
    "drucksensor": "druck",
    "druck sensor": "druck",

    "flow sensor": "flow",
    "flow sensors": "flow",
    "durchflusssensor": "durchfluss",
}

# Everyday phrases -> narrower deterministic instrument role.
# These should filter inside the broader category.
_PIF_ROLE_ALIASES = {
    "temperature element": "temperature_element",
    "temperature elements": "temperature_element",
    "temp element": "temperature_element",
    "temp elements": "temperature_element",

    "temperature transmitter": "temperature_transmitter",
    "temperature transmitters": "temperature_transmitter",

    "low level sensor": "level_low",
    "low level sensors": "level_low",
    "low-level sensor": "level_low",
    "low-level sensors": "level_low",

    "high high level sensor": "level_high_high",
    "high-high level sensor": "level_high_high",
    "level high high": "level_high_high",

    "medium level sensor": "level_medium",
    "medium-level sensor": "level_medium",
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
    """Search instruments by tag, broad category, or deterministic instrument role."""
    needle = query.strip()
    if not needle:
        return {
            "query": query,
            "candidates": [],
            "status": "invalid_input",
        }

    parsed = _parse_pif_query(needle)
    needle_lc = _normalize_text(needle)

    wanted_category = parsed["wanted_category"]
    wanted_role = parsed["wanted_role"]

    graph = load_graph()
    candidates = []

    for label, number, category, function in graph.query(_ALL_PIFS):
        label_s = str(label)
        number_s = str(number) if number is not None else ""
        tag_s = number_s or label_s.removeprefix("PIF_")
        category_s = str(category) if category is not None else None
        function_s = str(function) if function is not None else None

        role = _derive_instrument_role(tag_s, category_s, function_s)

        matches_kind = wanted_category is not None and category_s == wanted_category
        matches_role = wanted_role is not None and role == wanted_role
        matches_tag = needle_lc in _normalize_text(label_s) or needle_lc in _normalize_text(number_s)

        # If the user asked for a narrow role, require the role match.
        # Example: "temperature element" should return TE*, not TT*.
        if wanted_role:
            keep = matches_role
        else:
            keep = matches_kind or matches_tag

        if keep:
            item = {
                "label": label_s,
                "tag": tag_s,
                "category": category_s,
                "category_name": _CATEGORY_NAMES.get(category_s, "unknown") if category_s else None,
                "function_code": function_s,
            }

            if role:
                item["instrument_role"] = role
                item["instrument_role_source"] = "deterministic_tag_function_code_mapping"

            candidates.append(item)

    return {
        "query": query,
        "normalized_query": parsed["normalized_query"],
        "wanted_category": wanted_category,
        "wanted_role": wanted_role,
        "candidates": candidates,
        "count": len(candidates),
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


# ================================================================
# HELPERS
# ================================================================


def _normalize_text(value: str) -> str:
    """Normalize user query text for simple phrase matching."""
    return " ".join(value.lower().replace("-", " ").split())


def _role_to_category(role: str | None) -> str | None:
    """Return broad PIF category for a deterministic role."""
    if role in {"temperature_element", "temperature_transmitter"}:
        return "T"
    if role in {"level_low", "level_medium", "level_high_high"}:
        return "L"
    return None


def _derive_instrument_role(tag: str, category: str | None, function_code: str | None) -> str | None:
    """
    Deterministically derive a human-readable instrument role from tag/function code.

    Important: this is not raw RDF evidence. It is a deterministic tool-side mapping.
    """
    tag_u = tag.upper()
    fc_u = (function_code or "").upper()

    if category == "T":
        if tag_u.startswith("TE") or fc_u == "E":
            return "temperature_element"
        if tag_u.startswith("TT") or fc_u in {"T", "TA"}:
            return "temperature_transmitter"

    if category == "L":
        if tag_u.startswith("LSHH") or fc_u.startswith("SHH"):
            return "level_high_high"
        if tag_u.startswith("LSL") or fc_u.startswith("SL"):
            return "level_low"
        if tag_u.startswith("LSM") or fc_u.startswith("SM"):
            return "level_medium"

    return None


def _parse_pif_query(query: str) -> dict:
    """
    Convert user wording into a broad category and/or a narrower role.
    """
    q = _normalize_text(query)

    role = _PIF_ROLE_ALIASES.get(q)
    if role:
        return {
            "normalized_query": q,
            "wanted_category": _role_to_category(role),
            "wanted_role": role,
        }

    category_word = _PIF_CATEGORY_ALIASES.get(q, q)
    wanted_category = _KIND_TO_CATEGORY.get(category_word)

    return {
        "normalized_query": category_word,
        "wanted_category": wanted_category,
        "wanted_role": None,
    }
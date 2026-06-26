from __future__ import annotations

from rdflib import Literal

from .graph_store import load_graph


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


def _local_name(uri: str) -> str:
    """Return compact local name from a URI."""
    if uri.startswith(_DEXPI):
        return uri.removeprefix(_DEXPI)
    if "#" in uri:
        return uri.rsplit("#", 1)[-1]
    return uri.rsplit("/", 1)[-1]


def search_equipment(query: str) -> dict:
    """Search user-facing plant items by label."""

    needle = query.strip()
    if not needle:
        return {
            "query": query,
            "candidates": [],
            "status": "invalid_input",
        }

    graph = load_graph()
    rows = list(graph.query(_SEARCH, initBindings={"needle": Literal(needle)}))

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
        "status": "answered" if candidates else "no_data",
    }
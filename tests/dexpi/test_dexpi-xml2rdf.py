import pytest
from pathlib import Path
from rdflib import Graph, BNode, URIRef

from rdflib.compare import isomorphic
from typing import Callable

# Count the number of unique RDF nodes (subjects, predicates, objects)
# by flattening every triple (s, p, o) into a set.
def nNodes(g: Graph) -> int:
    return len({t for triple in g for t in triple})

# RDFLib's isomorphic() correctly handles blank nodes, but fails when
# a graph contains *auto‑generated URIs* that differ between runs
# (e.g., in frameworks like PyDEXPI that produce random URI identifiers).
#
# To make structural comparison possible anyway, we replace ALL nodes
# in a specific namespace prefix with fresh blank nodes.
#
# This converts unpredictable URIs like http://example.org/123abc...
# into anonymous nodes, preserving graph structure for isomorphism checks.
def normalize_autogen_uris(graph : Graph, prefix : str="http://example.org/"):
    mapping = {}
    new_graph = graph.__class__()
    for s, p, o in graph:
        if isinstance(s, URIRef) and s.startswith(prefix):
            s = mapping.setdefault(s, BNode())
        if isinstance(o, URIRef) and o.startswith(prefix):
            o = mapping.setdefault(o, BNode())
        new_graph.add((s, p, o))
    return new_graph

@pytest.mark.parametrize(
    "xmlFile, expectedFile",
    [("C01V04-VER.EX01.xml", "C01V04-VER.EX01.ttl"),]
)
def test_dexpiXML(run_cli: Callable[[str, list[str]], str], xmlFile : str, expectedFile: str):
    # Resolve important directories (might be moved to conftest.py ? )
    base = Path(".").resolve() 
    dexpi = base / "tests" / "dexpi" 
    build = base / "build"

    # Load expected RDF graph from TTL file
    expected = Graph()
    expected.parse(str(dexpi / expectedFile))

    # Convert XML to RDF using the CLI command under test
    dexpiFile = dexpi / xmlFile
    run_cli("dexpi.xml2rdf", [str(dexpiFile),"-r","-b",str(build)])
    
    # Load result RDF graph from output file
    result = Graph()
    result.parse(str(build / "pydexpi_graph.ttl"))

    # Basic triple count check
    assert len(result) == len(expected), (f"Actual edges {len(result)} != expected {len(expected)}")

    # Basic node count check
    assert nNodes(result) == nNodes(expected), (f"Actual nodes {nNodes(result)} != expected {nNodes(expected)}")

    # Structural isomorphism check with URI normalization 
    assert isomorphic(normalize_autogen_uris(result), normalize_autogen_uris(expected)), (f"normalized graphs are not isomorphic")



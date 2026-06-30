import pytest
from pathlib import Path
from rdflib import Graph
from typing import Callable

@pytest.mark.parametrize(
    "xmlFile, expected",
    [("C01V04-VER.EX01.xml", "C01V04-VER.EX01.ttl"),]
)

def test_dexpiXML(run_cli: Callable[[str, list[str]], str], xmlFile : str, expected: str):
    # Paths
    base = Path(".").resolve() / "tests" / "dexpi"

    # Expected Graph
    gexpected = Graph()
    gexpected.parse(str(base / "expected"))

    dexpiFile = base / xmlFile
    run_cli("dexpi.xml2rdf", [str(dexpiFile),"-r","-b",str(base)])
    
    # Created Graph
    gresult = Graph()
    gresult.parse(str(base / "pydexpi_graph.ttl"))


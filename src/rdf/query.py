from __future__ import annotations

import argparse
from pathlib import Path

from rdflib import Graph
from rdflib.query import Result

from owlrl import DeductiveClosure, RDFS_Semantics, OWLRL_Semantics

from typing import Union, Iterable, Any, cast

def load_graph(filenames: Union[str,Iterable[str]]) -> Graph:
    if isinstance(filenames, str):
        filenames = [filenames]
    else:
        filenames = list(filenames)
    if not filenames:
        raise ValueError("filenames cannot be empty.")
    
    graph : Graph = Graph()
    
    for file in filenames:
        path = Path(file)

        if not path.exists():
            raise FileNotFoundError(f"File not found: {file}")

        graph.parse(str(path))

    return graph

def query(graph: Graph, queryfilename: str, infer: str | None = None) -> Result:
    path = Path(queryfilename)
    if not path.exists():
        raise FileNotFoundError(f"SPARQL query file not found: {queryfilename}")

    if infer == "rdfs":
        DeductiveClosure(RDFS_Semantics).expand(graph)
    elif infer == "owl":
        DeductiveClosure(OWLRL_Semantics).expand(graph)
    elif infer not in (None,"none",):
        raise ValueError("infer must be one of: None, 'none', 'rdfs', 'owl'")    

    query_text = path.read_text(encoding="utf-8")
    result = graph.query(query_text)
    
    return result

def pprint(result : Result) -> None:
    if result.vars is None:
        # No variables → probably ASK / CONSTRUCT / DESCRIBE
        print("No variables in result.")
        return
    
    columns = [str(variable) for variable in result.vars]

    print(" | ".join(columns))
    print("-" * 100)

    rows = cast(Iterable[Iterable[Any]], result)

    for row in rows:
        print(" | ".join(str(value) for value in row))


def parseargs():
    p = argparse.ArgumentParser(description="Run a SPARQL query against one or more RDF/Turtle files.")
    p.add_argument("filenames",nargs="+",help="One or more TTL files that make up the knowledge graph.")
    p.add_argument("-q","--query",required=True,help="Filename of SPARQL query.")
    p.add_argument("-i", "--inference",choices=["rdfs", "owl", "none"],help="Apply RDFS or OWL inferencing before running the query.")
    return p.parse_args()


def main() -> None:
    args = parseargs()

    graph = load_graph(args.filenames)
    result = query(graph, args.query, args.inference)
    pprint(result)


if __name__ == "__main__":
    main()

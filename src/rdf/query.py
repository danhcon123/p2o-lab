from __future__ import annotations

import argparse
from pathlib import Path
from rdflib import Graph
from rdflib.query import Result

# from owlrl import DeductiveClosure, RDFS_Semantics, RDFS_OWLRL_Semantics, OWLRL_Semantics
from typing import Iterable, Union, Any, cast

def load_files(filenames: Union[str,Iterable[str]]) -> Graph:
    if isinstance(filenames, str):
        filenames = [filenames]    
    else:
        filenames = list(filenames)
    if not filenames:
        raise ValueError("filenames list cannot be empty.")

    graph = Graph()

    for file in filenames:
        path = Path(file)
        if not path.exists():
            raise FileNotFoundError(f"rdf file not found: {path}")
        graph.parse(str(path))

    return graph

def query(graph: Graph, queryfile: str) -> Result:
    path = Path(queryfile)
    if not path.exists():
        raise FileNotFoundError(f"sparql file not found: {path}")

    query_text = path.read_text(encoding="utf-8")
    result = graph.query(query_text)

    return result

def pprint(result : Result) -> None:
    if result.vars is None:
        print("No variables in result.")
        return

    columns = [str(variable) for variable in result.vars]

    print(" | ".join(columns))
    print("-" * 40)

    rows = cast(Iterable[Iterable[Any]], result)
    for row in rows:
        print(" | ".join(str(value) for value in row))

def parseargs():
    p = argparse.ArgumentParser("Run a SPARQL query against an rdf tripple-graph")
    p.add_argument("filenames", nargs="+", help="List of ttl files that make up the full konwledge graph (.ttl)")
    p.add_argument("-q","--query", help="Filename of sparql query")
    p.add_argument("-b","--build", default="build", help="Path for all the outputs")
 
    args = p.parse_args()
 
    return args


def main() -> None:
    args = parseargs()

    graph = load_files(args.filenames) 
    result = query(graph, args.query)
    pprint(result)


if __name__ == "__main__":
    main()
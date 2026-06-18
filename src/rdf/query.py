from __future__ import annotations

import argparse
from pathlib import Path
from rdflib import Graph, Namespace, RDF, RDFS
from owlrl import DeductiveClosure, RDFS_Semantics, RDFS_OWLRL_Semantics, OWLRL_Semantics


def run_query(turtle_path: Path, query_path: Path, build: str) -> None:
    if not turtle_path.exists():
        raise FileNotFoundError(f"rdf file not found: {turtle_path}")

    if not query_path.exists():
        raise FileNotFoundError(f"SPARQL query file not found: {query_path}")

    graph = Graph()
    graph.parse(turtle_path, format="turtle")


    query_text = query_path.read_text(encoding="utf-8")
    results = graph.query(query_text)

    columns = [str(variable) for variable in results.vars]

    print(f"Loaded triples: {len(graph)}")
    print()

    if not columns:
        print("The query did not return tabular results.")
        return

    print(" | ".join(columns))
    print("-" * 100)

    row_count = 0

    for row in results:
        values = [
            str(value) if value is not None else ""
            for value in row
        ]

        print(" | ".join(values))
        row_count += 1

    if row_count == 0:
        print("No matching results found.")

def parseargs():
    p = argparse.ArgumentParser("Run a SPARQL query against an rdf tripple-graph")
    p.add_argument("filenames", help="A list of ttl files that make up the full konwledge graph (.ttl)")
    p.add_argument("-q","--query", help="Filename of sparql query")
    p.add_argument("-b","--build", default="build", help="Path for all the outputs")
 
    args = p.parse_args()
 
    return args


def main() -> None:
    args = parseargs()

    run_query(
        turtle_path=args.filename,
        query_path=args.query,
        build=args.build
    )


if __name__ == "__main__":
    main()
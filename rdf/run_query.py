from __future__ import annotations

import argparse
from pathlib import Path

from rdflib import Graph


def run_query(turtle_path: Path, query_path: Path) -> None:
    if not turtle_path.exists():
        raise FileNotFoundError(f"Turtle file not found: {turtle_path}")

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


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Run a SPARQL query against a local RDF Turtle file."
    )

    parser.add_argument(
        "--ttl",
        type=Path,
        default=Path("rdf/output/plant_model.ttl"),
        help="Path to the RDF Turtle file.",
    )

    parser.add_argument(
        "--query",
        type=Path,
        default=Path("rdf/queries/get_tank_attributes.sparql"),
        help="Path to the SPARQL query file.",
    )

    args = parser.parse_args()

    run_query(
        turtle_path=args.ttl,
        query_path=args.query,
    )


if __name__ == "__main__":
    main()
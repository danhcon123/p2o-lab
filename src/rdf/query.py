from __future__ import annotations

import argparse
from pathlib import Path
from rdflib import Graph


def run_query(turtle_paths: list[Path], query_path: Path) -> None:
    for turtle_path in turtle_paths:
        if not turtle_path.exists():
            raise FileNotFoundError(f"RDF file not found: {turtle_path}")

    if not query_path.exists():
        raise FileNotFoundError(f"SPARQL query file not found: {query_path}")

    graph = Graph()

    for turtle_path in turtle_paths:
        print(f"Loading: {turtle_path}")
        graph.parse(turtle_path, format="turtle")

    query_text = query_path.read_text(encoding="utf-8")
    results = graph.query(query_text)

    columns = [str(variable) for variable in results.vars]

    print()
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
    p = argparse.ArgumentParser(
        description="Run a SPARQL query against one or more RDF/Turtle files."
    )

    p.add_argument(
        "filenames",
        nargs="+",
        help="One or more TTL files that make up the knowledge graph."
    )

    p.add_argument(
        "-q",
        "--query",
        required=True,
        help="Filename of SPARQL query."
    )

    return p.parse_args()


def main() -> None:
    args = parseargs()

    run_query(
        turtle_paths=[Path(filename) for filename in args.filenames],
        query_path=Path(args.query)
    )


if __name__ == "__main__":
    main()
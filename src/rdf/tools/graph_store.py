"""
# Cache is on the private loader because list inputs are not hashable.
# load_graph converts input paths to a tuple so repeated calls reuse the parsed graph.

# owlrl expands the graph in place, so there is no return value to store.
"""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
from rdflib import Graph, Namespace

# Repo-relative default, computed from this file's location so the
# working directory doesn't matter (CLI vs pytest run from different cwds).
SRC_DIR = Path(__file__).resolve().parents[2]
DEFAULT_GRAPH = SRC_DIR / "dexpi" / "build" / "pydexpi_graph.ttl"
DEFAULT_HAZOP_ONTOLOGY = Path(__file__).with_name("hazop_metamodel_1.ttl")


DEXPI = Namespace("http://www.dexpi.org#")
SUPPORTED_REASONERS = {"none", "owlrl"}

@lru_cache
def _load_cached(input_paths: tuple[str, ...], ontology_path: str | None, reasoner: str) -> Graph:
    """Load RDF graph files once and reuse the result for identical inputs."""
    graph = Graph()
    graph.bind("dexpi", DEXPI)
    
    # Load one or more Turtle RDF files.
    for p in input_paths:
        path = Path(p)
        if not path.exists():
            raise FileNotFoundError(f"RDF file not found: {path}")
        graph.parse(path, format="turtle")

    # Optionally load the ontology before reasoning.
    if ontology_path:
        opath = Path(ontology_path)
        if not opath.exists():
            raise FileNotFoundError(f"Ontology file not found: {opath}")
        graph.parse(opath, format="turtle")

    # Apply OWL-RL reasoning if requested.
    if reasoner == "owlrl":
        from owlrl import DeductiveClosure, OWLRL_Semantics
        DeductiveClosure(OWLRL_Semantics).expand(graph)   # mutates in place
    elif reasoner != "none":
        raise ValueError(f"Unsupported reasoner {reasoner!r}; use one of {sorted(SUPPORTED_REASONERS)}")

    return graph

def load_graph(
        input_paths: list[Path] | list[str] | None = None,
        ontology_path: Path | str | None = None,
        reasoner: str = "none",
) -> Graph:
    """Public graph loader with a default RDF file and cached loading."""
    # Use the generated DEXPI RDF graph if no custom input is given.
    if input_paths is None:
        input_paths = [DEFAULT_GRAPH]
        
    # Convert paths to strings because lru_cache needs hashable arguments.
    key = tuple(str(p) for p in input_paths)

    # Load the RDF graph, optionally with ontology and reasoning.
    return _load_cached(
        key,
        str(ontology_path) if ontology_path else None,
        reasoner,
    )


def load_unreasoned_graph() -> Graph:
    """Load the plant graph and HAZOP ontology without materialization."""
    return load_graph(ontology_path=DEFAULT_HAZOP_ONTOLOGY)


def load_reasoned_graph() -> Graph:
    """Load the plant graph and materialize OWL-RL entailments."""
    return load_graph(
        ontology_path=DEFAULT_HAZOP_ONTOLOGY,
        reasoner="owlrl",
    )

# RDF Tools

SPARQL-based tools for querying the DEXPI RDF graph. All tools load the graph through `graph_store.py` and return plain dictionaries suitable for LLM consumption.

---

## `graph_store.py` - RDF Graph Loader

Foundation for all other tools. It loads one or more Turtle (`.ttl`) files into an `rdflib.Graph` and uses `lru_cache` so repeated calls reuse the same parsed graph.

The default plant graph is:

```text
src/dexpi/build/pydexpi_graph.ttl
```

The HAZOP ontology used for OWL reasoning is stored beside the tools:

```text
src/rdf/tools/hazop_metamodel_1.ttl
```

The generic loader supports optional ontology loading and OWL-RL materialization:

```python
load_graph() -> Graph
load_graph(input_paths=[...], ontology_path="...", reasoner="owlrl") -> Graph
```

Two convenience loaders provide the graph variants used by the explanation tool:

```python
load_unreasoned_graph() -> Graph
load_reasoned_graph() -> Graph
```

`load_unreasoned_graph()` loads the plant graph and HAZOP ontology without inferred triples. `load_reasoned_graph()` loads the same inputs and materializes OWL-RL entailments. Keeping both variants allows the tools to distinguish explicitly asserted relations from relations produced by reasoning.

---

## `hazop_metamodel_1.ttl` - HAZOP Ontology

Defines inverse helper properties and the inferred shortcut relation `hazop:hasPIF`. Its OWL property chain connects an equipment item to a Process Instrumentation Function (PIF) through the equipment chamber, sensing nozzle, and process signal generating function.

Conceptually, the rule is:

```text
Equipment
  -> dexpi:hasChamber
Chamber
  -> hazop:isChamberOf
SensingNozzle
  -> hazop:isSensingLocationOf
PSGF
  -> hazop:isProcessSignalGeneratingFunctionOf
PIF
```

OWL-RL materialization turns this multi-hop path into a directly queryable relation:

```text
Tank-B001 hazop:hasPIF PIF_LSL102D
```

---

## `search.py` - Graph Search

Three search functions for discovering what is in the graph.

| Function | Purpose |
|---|---|
| `search_equipment(query)` | Full-text label search for plant items such as tanks, pumps, and valves. Hides internal graph objects such as chambers, nozzles, piping nodes, and instruments. |
| `search_pifs(query)` | Searches instruments by tag (for example, `LSHH102A`) or natural-language category (for example, `"level"`, `"pressure"`, or `"Temperatur"`). Translates words to DEXPI category codes (L/P/T/F). |
| `search_predicates(query)` | Searches RDF predicates by keyword (for example, `"volume"` -> `nominalCapacityVolume`). Useful for discovering available properties. |

---

## `capacity.py` - Equipment Capacity Lookup

```python
get_equipment_capacity(equipment_id: str) -> dict
```

Resolves an equipment label such as `"Tank-B001"` and reads its `dexpi:nominalCapacityVolume`. Returns the numeric value and unit, for example `{"capacity": "0.05", "unit": "m3"}`.

---

## `level_monitoring.py` - Level Monitoring Check

```python
get_level_monitoring(equipment_id: str) -> dict
```

Checks whether an equipment item has level-monitoring instruments by querying PIFs connected through its chamber. It filters by DEXPI category `"L"` and falls back to tag-prefix matching (`LS*`) when category data is absent. It returns both matched and excluded tags for traceability.

---

## `instrumentation.py` - All Instrumentation Functions

```python
get_instrumentation_functions(equipment_id: str) -> dict
```

Returns all PIFs attached to an equipment item through its nozzles. Each result includes the tag, PIF label, category code (L/P/T), human-readable category name, and function code.

---

## `explain_path.py` - OWL Relation and RDF Path Explainer

```python
explain_equipment_pif_path(equipment_id: str, pif_label: str) -> dict
```

The tool performs two related checks:

1. It checks whether `hazop:hasPIF` is present before and after OWL-RL reasoning.
2. It reconstructs the explicit RDF path supporting the inferred relation.

The evidence path follows the same chamber-based route as the ontology:

```text
equipment      --dexpi:hasChamber--> chamber
sensing nozzle --dexpi:hasChamber--> chamber
sgf            --dexpi:hasSensingLocation--> sensing nozzle
pif            --dexpi:hasProcessSignalGeneratingFunction--> sgf
```

Example result:

```json
{
  "equipment": "Tank-B001",
  "pif": "PIF_LSL102D",
  "inferred_relation": "Tank-B001 hazop:hasPIF PIF_LSL102D",
  "reasoning": {
    "predicate": "hazop:hasPIF",
    "explicitly_asserted": false,
    "available_after_reasoning": true,
    "entailed_by_owl_rl": true
  },
  "path": [
    "Tank-B001 dexpi:hasChamber Chamber_B001_Main",
    "SensingNozzle_LSL102D dexpi:hasChamber Chamber_B001_Main",
    "PSGF_LSL102D dexpi:hasSensingLocation SensingNozzle_LSL102D",
    "PIF_LSL102D dexpi:hasProcessSignalGeneratingFunction PSGF_LSL102D"
  ],
  "status": "answered"
}
```

The top-level `path` field is preserved for compatibility with the LLM orchestrator and existing evaluation code.

---

## Return value conventions

All tools return a dictionary with a `"status"` field:

| Status | Meaning |
|---|---|
| `"answered"` | The query succeeded and supporting data was found. |
| `"not_found"` | The requested entity or relation was not found. For `explain_equipment_pif_path`, this also means that `hazop:hasPIF` was not available after reasoning. |
| `"no_data"` | The entity exists, but the requested property is missing. |
| `"invalid_input"` | The query string is empty or malformed. |

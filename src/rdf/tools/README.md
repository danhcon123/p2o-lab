# RDF Tools

SPARQL-based tools for querying the DEXPI RDF graph. All tools load the graph via `graph_store.py` and return plain dicts suitable for LLM consumption.

---

## `graph_store.py` — RDF Graph Loader

Foundation for all other tools. Loads one or more Turtle (`.ttl`) files into an `rdflib.Graph` with `lru_cache` so repeated calls reuse the same parsed graph. Defaults to `dexpi/build/pydexpi_graph.ttl`. Supports an optional ontology file and optional OWL-RL reasoning.

```python
load_graph() -> Graph
load_graph(input_paths=[...], ontology_path="...", reasoner="owlrl") -> Graph
```

---

## `search.py` — Graph Search

Three search functions for discovering what's in the graph.

| Function | Purpose |
|---|---|
| `search_equipment(query)` | Full-text label search for plant items (tanks, pumps, valves). Hides internal graph objects (chambers, nozzles, piping nodes, instruments). |
| `search_pifs(query)` | Search instruments by tag (e.g. `LSHH102A`) or natural-language category (e.g. `"level"`, `"pressure"`, `"Temperatur"`). Translates words to DEXPI category codes (L/P/T/F). |
| `search_predicates(query)` | Search all RDF predicates by keyword (e.g. `"volume"` → `nominalCapacityVolume`). Useful for discovering available properties. |

---

## `capacity.py` — Equipment Capacity Lookup

```python
get_equipment_capacity(equipment_id: str) -> dict
```

Resolves an equipment label (e.g. `"Tank-B001"`) and reads its `dexpi:nominalCapacityVolume`. Returns the numeric value and unit (e.g. `{"capacity": "0.05", "unit": "m3"}`).

---

## `level_monitoring.py` — Level Monitoring Check

```python
get_level_monitoring(equipment_id: str) -> dict
```

Checks whether an equipment has level-monitoring instruments by querying PIFs connected via its **chamber**. Filters by DEXPI category `"L"`; falls back to tag-prefix matching (`LS*`) when category data is absent. Returns both matched and excluded tags for traceability.

---

## `instrumentation.py` — All Instrumentation Functions

```python
get_instrumentation_functions(equipment_id: str) -> dict
```

Returns all PIFs attached to an equipment via its **nozzles** (different join path than `level_monitoring.py`). Each result includes tag, PIF label, category code (L/P/T), human-readable category name, and function code.

---

## `explain_path.py` — RDF Path Explainer

```python
explain_equipment_pif_path(equipment_id: str, pif_label: str) -> dict
```

Returns the three-hop RDF proof chain linking a PIF back to its equipment:

```
equipment --dexpi:hasNozzle--> nozzle
sgf       --dexpi:hasSensingLocation--> nozzle
pif       --dexpi:hasProcessSignalGeneratingFunction--> sgf
```

Used to show why an instrument belongs to a piece of equipment.

---

## Return value conventions

All tools return a dict with a `"status"` field:

| Status | Meaning |
|---|---|
| `"answered"` | Query succeeded and data was found |
| `"not_found"` | The requested label does not exist in the graph |
| `"no_data"` | The entity exists but the requested property is missing |
| `"invalid_input"` | Empty or malformed query string |

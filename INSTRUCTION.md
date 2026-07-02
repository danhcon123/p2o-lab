# DEXPI XML to RDF and SPARQL Query Workflow

This small workflow converts a DEXPI / Proteus XML file into an RDF/Turtle knowledge graph and then runs SPARQL queries against the generated `.ttl` file.

The current focus is Task D from the MVP:

* verify that DEXPI XML can be converted into RDF
* inspect equipment such as tanks and custom equipment
* query semantic information such as equipment type, tag name, labels, chambers, nozzles, and capacity
* prepare the basis for later Task E: ontology mapping and inference

---

## 1. Activate virtual environment

From PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

If the virtual environment is already active, the terminal shows something like:

```powershell
(p2o-lab) PS ...
```

The project is installed in editable mode (`Editable project location` points at the
repo root), so once the virtual environment is active, `python -m <package>` commands
below work from **any** current directory — the repository root, `src`, or `src\rdf`.
You do not need to `cd` anywhere first unless you want to use shorter relative paths.

---

## 2. Convert DEXPI XML to RDF/Turtle

Run the XML-to-RDF converter from the project root folder:

Example command:

```powershell
# From project root
python -m src.dexpi.xml2rdf "tests\dexpi_1\AEM_DEXPI_full_visual_v7_1_k001_cleanup.xml" -i -r -b build
```

Explanation:

```text
-i        create interactive HTML visualization
-r        create RDF/Turtle file
-b build  write outputs into the build folder
```

Expected output files:

```text
src\build\pydexpi_graph.html
src\build\pydexpi_graph.ttl
```

---

## 3. Open the interactive HTML graph

From root:

```powershell
start build\pydexpi_graph.html
```

Or:

```powershell
ii build\pydexpi_graph.html
```

This opens the PyVis graph in the browser.

---

## 4. Run SPARQL queries

Preferred: run it as a module from the repository root (works because of the
editable install; paths below are relative to the repo root):

```powershell
python -m rdf.query <list of ttl-files> -q <sparql-query-file> [-i rdfs|owl|none]
```

Important: the `-q` flag is required. `-i` is optional and applies RDFS/OWL
reasoning before querying.

Example:

```powershell
python -m rdf.query "src\dexpi\build\pydexpi_graph.ttl" -q "src\rdf\queries\get_all_tanks.sparql"
```

Alternative: run the script directly from inside `src\rdf` (same script, no module
resolution needed):

```powershell
cd "src\rdf"
python query.py "..\dexpi\build\pydexpi_graph.ttl" -q ".\queries\get_all_tanks.sparql"
```

---

## 5. Query: get all tanks

Example file:

```text
src\rdf\queries\get_all_tanks.sparql
```

Example query:

```sparql
PREFIX rdf:   <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs:  <http://www.w3.org/2000/01/rdf-schema#>
PREFIX dexpi: <http://www.dexpi.org#>

SELECT ?equipment ?type ?label
WHERE {
  ?equipment rdf:type dexpi:Tank .

  OPTIONAL {
    ?equipment rdfs:label ?label .
  }

  BIND(dexpi:Tank AS ?type)
}
ORDER BY ?equipment
```

Example result:

```text
equipment | type | label
------------------------------------------------------------
http://example.org/... | http://www.dexpi.org#Tank | Tank-B001
```

This showed that B001 is typed as `dexpi:Tank`.

---

## 6. Query: find K001

Example file:

```text
src\rdf\queries\inspect_k001.sparql
```

Example query:

```sparql
PREFIX rdfs:  <http://www.w3.org/2000/01/rdf-schema#>
PREFIX dexpi: <http://www.dexpi.org#>

SELECT ?s ?p ?o
WHERE {
  ?s ?p ?o .
  FILTER(
    CONTAINS(STR(?s), "K001") ||
    CONTAINS(STR(?o), "K001")
  )
}
ORDER BY ?s ?p
```

Run:

```powershell
python -m rdf.query "src\dexpi\build\pydexpi_graph.ttl" -q "src\rdf\queries\inspect_k001.sparql"
```

This showed that K001 exists in the RDF graph, but not as a tank.

---

## 7. Query: inspect K001 node

Example file:

```text
src\rdf\queries\inspect_K001_node.sparql
```

Example query:

```sparql
PREFIX rdf:   <http://www.w3.org/1999/02/22-rdf-syntax-ns#>
PREFIX rdfs:  <http://www.w3.org/2000/01/rdf-schema#>
PREFIX dexpi: <http://www.dexpi.org#>

SELECT ?p ?o
WHERE {
  ?k001 dexpi:tagName "K001" .
  ?k001 ?p ?o .
}
ORDER BY ?p
```

Run:

```powershell
python -m rdf.query "src\dexpi\build\pydexpi_graph.ttl" -q "src\rdf\queries\inspect_K001_node.sparql"
```

Important result:

```text
K001 rdf:type dexpi:CustomEquipment
K001 dexpi:typeName AEMRecombiner
K001 dexpi:tagName K001
K001 rdfs:label Custom-K001
```

Conclusion:

```text
B001 = Tank
K001 = CustomEquipment / AEMRecombiner
```

Therefore, the previous tank query was correct. K001 did not appear because it is not typed as `dexpi:Tank`.

---

## 8. Query: inspect one equipment by label

For debugging a specific equipment such as B001:

```sparql
PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>

SELECT ?equipment ?predicate ?object
WHERE {
  ?equipment rdfs:label "Tank-B001" .
  ?equipment ?predicate ?object .
}
ORDER BY ?predicate
```

This query is useful because it shows all direct triples attached to one known node.

---

## 9. Current status

Finished or mostly finished:

```text
Task B: XML to RDF conversion works.
Task C: syntactic pipeline works because XML can be loaded and RDF can be generated.
Task D: first SPARQL queries work and can inspect tanks, K001, and equipment metadata.
```

Not finished yet:

```text
Task E: ontology mapping and inference.
```

Task E still needs:

```text
1. OWL property chain definition
2. reasoner integration, for example HermiT or Pellet
3. inferred property such as hasProcessInstrumentationFunction
4. query support with a reasoner option
```

---

## 10. Useful PowerShell commands

Search inside the generated Turtle file:

```powershell
Select-String -Path "..\dexpi\build\pydexpi_graph.ttl" -Pattern "K001"
```

Search for tank:

```powershell
Select-String -Path "..\dexpi\build\pydexpi_graph.ttl" -Pattern "Tank"
```

Search for capacity:

```powershell
Select-String -Path "..\dexpi\build\pydexpi_graph.ttl" -Pattern "nominalCapacityVolume"
```

Search for instrumentation:

```powershell
Select-String -Path "..\dexpi\build\pydexpi_graph.ttl" -Pattern "ProcessInstrumentationFunction"
```

Start .html

```powershell
start .\build\pydexpi_graph.html
```

---

## 11. Run the RDF agent (orchestrator)

The agent layer (`src\rdf\agents`) turns a natural-language question into a tool
call against the RDF graph and an answer. Run it as a module — same as `rdf.query`,
this works from the repo root, `src`, or `src\rdf` without any `cd`:

```powershell
python -m rdf.agents.orchestrator "What is the capacity of Tank-B001?"
```

This prints a JSON trace with `status`, `tool_calls`, `facts`, and `answer`.

By default (no `.env`, or `LLM_PROVIDER` unset) it runs the deterministic
keyword/rule-based fallback and needs no external service. To use the Ollama
tool-calling path instead, copy `.env.example` to `.env` and set:

```powershell
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=qwen3.5:latest
```

See `src\rdf\README.md` for the full agents architecture (LLM path vs. fallback
path) and `src\rdf\tools\README.md` for the individual RDF query functions the
agent calls.

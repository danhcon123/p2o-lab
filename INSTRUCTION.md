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

---

## 2. Convert DEXPI XML to RDF/Turtle

Run the XML-to-RDF converter from the `src\dexpi` folder:

```powershell
cd "C:\Users\duc.nguyen\OneDrive - CE cideon engineering GmbH & Co. KG\Desktop\p2o-lab\src\dexpi"
```

Example command:

```powershell
python .\xml2rdf.py "..\..\tests\dexpi_1\AEM_DEXPI_full_visual_v7_tank_b001_remodelled.xml" -i -r -b build
```

Explanation:

```text
-i        create interactive HTML visualization
-r        create RDF/Turtle file
-b build  write outputs into the build folder
```

Expected output files:

```text
src\dexpi\build\pydexpi_graph.html
src\dexpi\build\pydexpi_graph.ttl
```

---

## 3. Open the interactive HTML graph

From `src\dexpi`:

```powershell
start .\build\pydexpi_graph.html
```

Or:

```powershell
ii .\build\pydexpi_graph.html
```

This opens the PyVis graph in the browser.

---

## 4. Run SPARQL queries

Go to the RDF query folder:

```powershell
cd "C:\Users\duc.nguyen\OneDrive - CE cideon engineering GmbH & Co. KG\Desktop\p2o-lab\src\rdf"
```

The query script expects this structure:

```powershell
python query.py <ttl-file> -q <sparql-query-file>
```

Important: the `-q` flag is required.

Example:

```powershell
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
src\rdf\queries\find_K001.sparql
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
python query.py "..\dexpi\build\pydexpi_graph.ttl" -q ".\queries\find_K001.sparql"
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
python query.py "..\dexpi\build\pydexpi_graph.ttl" -q ".\queries\inspect_K001_node.sparql"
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
um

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
mlpython -m dexpi.xml2rdf "tests\dexpi_1\AEM_DEXPI_full_visual_v7_1_k001_cleanup.xml" -i -r -b "src\dexpi\build"u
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
## 5. Run the RDF agent (orchestrator)

The setup instructions and commands for running the RDF agent are documented in:  

[`src/rdf/README.md`](src/rdf/README.md)

---

## 6. Useful PowerShell commands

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



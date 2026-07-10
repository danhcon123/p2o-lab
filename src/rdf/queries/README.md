# SPARQL Verification and OWL Inference

This folder contains the SPARQL queries used to verify the DEXPI instrumentation path and the inferred HAZOP shortcut relation for the MVP.

## Manual SPARQL verification

This task checks whether the DEXPI RDF graph contains the full semantic path from equipment to instrumentation.

For level monitoring on `Tank-B001`, the verified path is:

```text
Tank-B001
→ Chamber_B001_Main
← SensingNozzle_LSHH102A
← PSGF_LSHH102A
← PIF_LSHH102A
→ MLF_LSHH102A
```

The relevant query is:

```text
src/rdf/queries/check_level_monitoring_property_path.sparql
```

Run it with:

```bash
# From root
python -m rdf.query ./src/dexpi/build/pydexpi_graph.ttl \
  -q ./src/rdf/queries/check_level_monitoring_property_path.sparql
```

Expected tested output:

```text
equipment_label | pif_label | mlf_label
----------------------------------------------------------------------------------------------------
Tank-B001 | PIF_LSHH102A | MLF_LSHH102A
Tank-B001 | PIF_LSL102D | MLF_LSL102D
Tank-B001 | PIF_LSM102C | MLF_LSM102C
```

This proves that `Tank-B001` has level-monitoring evidence in the RDF graph.

## OWL PropertyChain inference

This task defines a HAZOP shortcut relation in:

```text
src/rdf/tools/hazop_metamodel_1.ttl
```

The ontology defines `hazop:hasPIF` as an inferred relation using a property chain over the DEXPI path:

```text
Equipment
→ dexpi:hasChamber
→ Chamber
→ hazop:isChamberOf
→ SensingNozzle
→ hazop:isSensingLocationOf
→ PSGF
→ hazop:isProcessSignalGeneratingFunctionOf
→ PIF
```

The reasoner can then infer a direct shortcut:

```text
Tank-B001 → hazop:hasPIF → PIF_LSHH102A
```

The general inferred PIF query is:

```text
src/rdf/queries/check_inferred_has_pif.sparql
```

Run it with OWL inference:

```bash
python -m rdf.query ./src/dexpi/build/pydexpi_graph.ttl \
  ./src/rdf/tools/hazop_metamodel_1.ttl \
  -q ./src/rdf/queries/check_inferred_has_pif.sparql \
  -i owl
```

Successfully tested output:

```text
equipment_label | pif_label
----------------------------------------------------------------------------------------------------
Tank-B001 | PIF_LSHH102A
Tank-B001 | PIF_LSL102D
Tank-B001 | PIF_LSM102C
Tank-B001 | PIF_PSH102
Tank-B001 | PIF_TE102
Tank-B001 | PIF_TT102A
```

The level-monitoring-only inferred query is:

```text
src/rdf/queries/check_inferred_level_monitoring.sparql
```

Run it with:

```bash
python -m rdf.query ./src/dexpi/build/pydexpi_graph.ttl \
  ./src/rdf/tools/hazop_metamodel_1.ttl \
  -q ./src/rdf/queries/check_inferred_level_monitoring.sparql \
  -i owl
```

Successfully tested output:

```text
equipment_label | pif_label
----------------------------------------------------------------------------------------------------
Tank-B001 | PIF_LSHH102A
Tank-B001 | PIF_LSL102D
Tank-B001 | PIF_LSM102C
```

## Current result

2 Tasks are successful for the MVP:

* Task 1 manually verifies the long DEXPI instrumentation path with SPARQL.
* Task 2 uses an OWL property chain to infer the shortcut `hazop:hasPIF`.
* The current `-i owl` inference mode is sufficient for the tested AEM graph.
* HermiT/Pellet support is not required for this minimal test yet, but can be added later for more complex OWL reasoning.

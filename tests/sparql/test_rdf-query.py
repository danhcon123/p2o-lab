import pytest
from pathlib import Path
import re
import copy

ANY_URI = re.compile(r"https?://.+")
ANY_UUID = re.compile(
    r"[0-9a-fA-F]{8}-"
    r"[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{12}"
)

def match_field(actual: str, expected) -> bool:
    # literal string → exact match
    if isinstance(expected, str):
        return actual == expected
    # compiled regex → regex match
    if hasattr(expected, "match"):
        return bool(expected.fullmatch(actual))
    raise TypeError(f"Unsupported expected type: {type(expected)}")

def match_rows(actual_lines: list[str], expected_rows: list[list]) -> bool:
    if len(actual_lines) != len(expected_rows):
        return False

    for actual_line, expected_fields in zip(actual_lines, expected_rows):
        actual_fields = [f.strip() for f in actual_line.split("|")]

        if len(actual_fields) != len(expected_fields):
            return False

        for a, e in zip(actual_fields, expected_fields):
            if not match_field(a, e):
                print(f"mismatch actual={a},e={e}")
                return False

    return True

def is_separator(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    # Count only dashes
    dash_count = stripped.count("-")

    # Consider it a separator if 90%+ are dashes
    return dash_count / len(stripped) >= 0.9

def extract_data_lines(output: str) -> list[str]:
    """
    Return all lines after the first separator line (e.g. ----...).
    """
    lines = output.splitlines()

    data_started = False
    result : list[str] = []

    for line in lines:
        if not data_started:
            # detect separator line (only '-' and maybe spaces)
            if is_separator(line):
                data_started = True
            continue

        # after separator: collect real data lines
        if line.strip():
            result.append(line.strip())
    return result

C01V04_ALL_INSTRUMENTS_INFERRED = [["HS-4750.01", "None", "None"],
 ["PI-4712.01", "BlindFlange-1", "None"],
 ["PICSA-4712.02", "BlindFlange-2", "None" ],
 ["TICSA-4750.03", "Nozzle-17", "Tank-1" ]]
C01V04_ALL_INSTRUMENTS_PLAIN = copy.deepcopy(C01V04_ALL_INSTRUMENTS_INFERRED)
C01V04_ALL_INSTRUMENTS_PLAIN[3][2] = "None"

C01V04_ALL_EQUIPMENT = [["H1007","PlateHeatExchanger-1", ANY_URI ],
         ["H1008","TubularHeatExchanger-1", ANY_URI ],
         ["P4711","CentrifugalPump-1", ANY_URI ],
         ["P4712","ReciprocatingPump-1", ANY_URI ],
         ["T4750","Tank-1", ANY_URI ]]

@pytest.mark.parametrize(
    "abox, inference, queryFile, expected", [ 
    ( 
        "C01V04-VER.EX01.ttl", "none", "allHasProcessInstrumentationFunctionGraphPattern.sparql", 
        C01V04_ALL_INSTRUMENTS_PLAIN 
    ),
    ( 
        "C01V04-VER.EX01.ttl", "rdfs", "allHasProcessInstrumentationFunctionGraphPattern.sparql",         
        C01V04_ALL_INSTRUMENTS_INFERRED 
    ),
    ( 
        "C01V04-VER.EX01.ttl", "owl", "allHasProcessInstrumentationFunctionGraphPattern.sparql", 
        C01V04_ALL_INSTRUMENTS_INFERRED 
    ),
    ( 
        "C01V04-VER.EX01.ttl", "none", "allEquipmentInstances.sparql", 
        [ ] 
    ),
    ( 
        "C01V04-VER.EX01.ttl", "rdfs", "allEquipmentInstances.sparql", 
        C01V04_ALL_EQUIPMENT 
    ),
    ( 
        "C01V04-VER.EX01.ttl", "owl", "allEquipmentInstances.sparql", 
        C01V04_ALL_EQUIPMENT 
    ),
    ( 
        "C01V04-VER.EX01.ttl", "none", "allEquipmentsviaTaggedPlantItem.sparql", 
        C01V04_ALL_EQUIPMENT 
    ),
    ( 
        "C01V04-VER.EX01.ttl", "rdfs", "allEquipmentsviaTaggedPlantItem.sparql", 
        C01V04_ALL_EQUIPMENT 
    ),
    ( 
        "C01V04-VER.EX01.ttl", "owl", "allEquipmentsviaTaggedPlantItem.sparql",
        C01V04_ALL_EQUIPMENT 
    ),
    ],
)
def test_dexpiQuery(run_cli, DEXPI, abox, inference, queryFile, expected):
    # Paths
    base = Path(".").resolve()

    query_file = base / "tests" / "sparql" / queryFile

    # Run the module exactly as from the CLI
    fileList = DEXPI(abox)
    output = run_cli("rdf.query", [*map(str, fileList),"-i",inference,"--q",str(query_file)])
    data = extract_data_lines(output)

    assert match_rows(data, expected), (f"Actual rows: {data}\nExpected: {expected}")

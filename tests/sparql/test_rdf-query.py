import pytest
from pathlib import Path
import re
from re import Pattern
import copy
from typing import Callable, TypedDict, Union

# type aliases for the expected results tables
Field = Union[str,Pattern[str]]
Row = list[Field]
Table = list[Row]

# patterns for the expexted results
ANY_URI = re.compile(r"https?://.+")
ANY_UUID = re.compile(
    r"[0-9a-fA-F]{8}-"
    r"[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{4}-"
    r"[0-9a-fA-F]{12}"
)

def match_field(actual: str, expected: Field) -> bool:
    # literal string → exact match
    if isinstance(expected, str):
        return actual == expected
    # compiled regex → regex match
    if hasattr(expected, "match"):
        return bool(expected.fullmatch(actual))
    raise TypeError(f"Unsupported expected type: {type(expected)}")

def match_rows(actual_lines: list[str], expected_rows: Table) -> bool:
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

C01V04_ALL_INSTRUMENTS_INFERRED : Table = [["HS-4750.01", "None", "None"],
 ["PI-4712.01", "BlindFlange-1", "None"],
 ["PICSA-4712.02", "BlindFlange-2", "None" ],
 ["TICSA-4750.03", "Nozzle-17", "Tank-1" ]]
C01V04_ALL_INSTRUMENTS_PLAIN : Table = copy.deepcopy(C01V04_ALL_INSTRUMENTS_INFERRED)
C01V04_ALL_INSTRUMENTS_PLAIN[3][2] = "None"

C01V04_ALL_EQUIPMENT : Table = [["H1007","PlateHeatExchanger-1", ANY_URI ],
         ["H1008","TubularHeatExchanger-1", ANY_URI ],
         ["P4711","CentrifugalPump-1", ANY_URI ],
         ["P4712","ReciprocatingPump-1", ANY_URI ],
         ["T4750","Tank-1", ANY_URI ]]

class QueryCase(TypedDict):
    abox: str
    inference: str
    queryFile: str
    expected: Table

cases: list[QueryCase] = [ 
    { "abox": "C01V04-VER.EX01.ttl", 
     "inference": "none",
     "queryFile":" allHasProcessInstrumentationFunctionGraphPattern.sparql", 
     "expected" : C01V04_ALL_INSTRUMENTS_PLAIN 
    },
    {
    "abox": "C01V04-VER.EX01.ttl",
    "inference": "rdfs",
    "queryFile": "allHasProcessInstrumentationFunctionGraphPattern.sparql",
    "expected": C01V04_ALL_INSTRUMENTS_INFERRED
    },
    {
    "abox": "C01V04-VER.EX01.ttl",
    "inference": "owl",
    "queryFile": "allHasProcessInstrumentationFunctionGraphPattern.sparql",
    "expected": C01V04_ALL_INSTRUMENTS_INFERRED
    },
    {
    "abox": "C01V04-VER.EX01.ttl",
    "inference": "none",
    "queryFile": "allEquipmentInstances.sparql",
    "expected": []
    },
    {
    "abox": "C01V04-VER.EX01.ttl",
    "inference": "rdfs",
    "queryFile": "allEquipmentInstances.sparql",
    "expected": C01V04_ALL_EQUIPMENT
    },
    {
    "abox": "C01V04-VER.EX01.ttl",
    "inference": "owl",
    "queryFile": "allEquipmentInstances.sparql",
    "expected": C01V04_ALL_EQUIPMENT
    },
    {
    "abox": "C01V04-VER.EX01.ttl",
    "inference": "none",
    "queryFile": "allEquipmentsviaTaggedPlantItem.sparql",
    "expected": C01V04_ALL_EQUIPMENT
    },
    {
    "abox": "C01V04-VER.EX01.ttl",
    "inference": "rdfs",
    "queryFile": "allEquipmentsviaTaggedPlantItem.sparql",
    "expected": C01V04_ALL_EQUIPMENT
    },
    {
    "abox": "C01V04-VER.EX01.ttl",
    "inference": "owl",
    "queryFile": "allEquipmentsviaTaggedPlantItem.sparql",
    "expected": C01V04_ALL_EQUIPMENT
    }
]

@pytest.mark.parametrize("case", cases)
def test_dexpiQuery(run_cli: Callable[[str, list[str]], str], DEXPI : Callable[[str],list[Path]], case: QueryCase):
    # Paths
    abox = case["abox"]
    inference = case["inference"]
    queryFile = case["queryFile"]
    expected = case["expected"]

    base = Path(".").resolve()

    query_file = base / "tests" / "sparql" / queryFile

    # Run the module exactly as from the CLI
    fileList = DEXPI(abox)
    output = run_cli("rdf.query", [*map(str, fileList),"-i",inference,"--q",str(query_file)])
    data = extract_data_lines(output)

    assert match_rows(data, expected), (f"Actual rows: {data}\nExpected: {expected}")

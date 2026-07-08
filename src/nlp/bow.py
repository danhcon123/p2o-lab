import pandas as pd
from pathlib import Path

CAUSES_FILE=Path(".") / "tests" / "hazop" / "causes.txt"
df = pd.read_csv(CAUSES_FILE, sep=";", dtype="str")
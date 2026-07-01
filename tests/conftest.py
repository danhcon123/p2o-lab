from pathlib import Path
import pytest
import subprocess
import sys

from typing import Callable


@pytest.fixture
def run_cli() -> Callable[[str, list[str]], str]:
    def _run(module: str, args: list[str]) -> str:
        result = subprocess.run(
            [sys.executable, "-m", module, *args],
            capture_output=True,
            text=True,
            check=True,
        )
        print("----")
        print(result.stderr)
        print("----")
        print(result.stdout)
        print("----")
        return result.stdout
    return _run

@pytest.fixture
def DEXPI() -> Callable[[str],list[Path]]:
    """
    Provide the list of graph files used in multiple tests.
    Shared for the entire test session.
    """
    def _kg(abox : str) -> list[Path]:
        base = Path(".").resolve()

        return [
            base / "tests" / "dexpi" / abox,
            base / "model" / "dexpi" / "dexpi_metamodel_1.3.ttl",
            base / "model" / "hazop" / "hazop_metamodel.ttl",
        ]
    return _kg
"""
Runs the RDF agent (rdf.agents.orchestrator.answer_question) repeatedly over a
fixed set of evaluation questions and stores the answers in a CSV file for
later manual evaluation (e.g. in Excel).

Output layout: one row per question, one set of columns per run. Each run keeps
the agent mode, tool calls and model-provided arguments, tool results, answers,
evidence, limitations, fallback/error information, elapsed time, and the full
raw result as JSON.

Usage (from src/, matching how the agent itself is normally run):
    uv run python -m rdf.benchmark.run_benchmark
    uv run python -m rdf.benchmark.run_benchmark --runs 3 --output results/my_run.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from datetime import datetime
from pathlib import Path

# Make sure "rdf" is importable even if this script is invoked with a plain
# `python path/to/run_benchmark.py` instead of `python -m rdf.benchmark...`.
_SRC_DIR = Path(__file__).resolve().parents[2]
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from rdf.agents.orchestrator import answer_question

QUESTIONS = [
    "Welche Kapazität hat der Behälter B001?",
    "Ist die Aussage „B001 kann bis zu 0,05 m³ Lauge speichern“ durch das Anlagenmodell vollständig belegt?",
    "Wird der Füllstand von Tank-B001 überwacht?",
    "Ist die Füllstandsüberwachung von Tank-B001 durch LSL102D nachvollziehbar belegt?",
    "Welches Fassungsvermögen besitzt der Behälter?",
    "Wird der Füllstand von Behälter-B001 überwacht?",
    "Gibt es eine Level-Messung am Tank b001?",
    "Welche Messfunktionen sind dem Behälter zugeordnet?",
    "Welche Kapazität hat der Behälter B099?",
    "Welchen Betriebsdruck hat der Behälter B001?",
    "Ist die Lauge in B001 korrosiv gegenüber dem Behälterwerkstoff?",
]

RESULTS_DIR = Path(__file__).resolve().parent / "results"

RUN_FIELDS = [
    "mode",
    "intent",
    "entity",
    "tool_calls",
    "tool_arguments",
    "tool_executed_arguments",
    "tool_results",
    "facts",
    "status",
    "answer",
    "hazop_answer",
    "technical_evidence",
    "limitations",
    "used_fallback",
    "llm_error",
    "elapsed_seconds",
    "raw_result",
]


def _to_json(value: object) -> str:
    """Serialize nested benchmark data losslessly for storage in one CSV cell."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def _extract_tool_trace(result: dict) -> tuple[list, list, list]:
    """Extract model arguments and tool results from an LLM-mode facts trace."""
    arguments: list = []
    executed_arguments: list = []
    tool_results: list = []
    facts = result.get("facts", [])

    if not isinstance(facts, list):
        return arguments, executed_arguments, tool_results

    for fact in facts:
        if not isinstance(fact, dict) or "tool" not in fact:
            continue
        arguments.append({
            "tool": fact.get("tool", ""),
            "arguments": fact.get(
                "model_arguments", fact.get("arguments", {})
            ),
        })
        executed_arguments.append({
            "tool": fact.get("tool", ""),
            "arguments": fact.get(
                "executed_arguments", fact.get("arguments", {})
            ),
        })
        tool_results.append({
            "tool": fact.get("tool", ""),
            "result": fact.get("result", {}),
        })

    return arguments, executed_arguments, tool_results


def _run_once(question: str) -> dict[str, str | float | bool]:
    """Call the agent once and retain all fields needed for evaluation."""
    start = time.perf_counter()
    try:
        result = answer_question(question)
        elapsed = time.perf_counter() - start
        tool_arguments, executed_arguments, tool_results = _extract_tool_trace(
            result
        )
        return {
            "mode": result.get("mode", ""),
            "intent": result.get("intent", ""),
            "entity": result.get("entity", ""),
            "tool_calls": _to_json(result.get("tool_calls", []) or []),
            "tool_arguments": _to_json(tool_arguments),
            "tool_executed_arguments": _to_json(executed_arguments),
            "tool_results": _to_json(tool_results),
            "facts": _to_json(result.get("facts", []) or []),
            "status": result.get("status", ""),
            "answer": result.get("answer", ""),
            "hazop_answer": result.get("hazop_answer", ""),
            "technical_evidence": _to_json(
                result.get("technical_evidence", []) or []
            ),
            "limitations": _to_json(result.get("limitations", []) or []),
            "used_fallback": bool(result.get("used_fallback", False)),
            "llm_error": result.get("llm_error", ""),
            "elapsed_seconds": round(elapsed, 6),
            "raw_result": _to_json(result),
        }
    except Exception as exc:  # keep the benchmark going even if one call blows up
        elapsed = time.perf_counter() - start
        return {
            "mode": "",
            "intent": "",
            "entity": "",
            "tool_calls": "[]",
            "tool_arguments": "[]",
            "tool_executed_arguments": "[]",
            "tool_results": "[]",
            "facts": "[]",
            "status": "error",
            "answer": f"{type(exc).__name__}: {exc}",
            "hazop_answer": "",
            "technical_evidence": "[]",
            "limitations": "[]",
            "used_fallback": False,
            "llm_error": f"{type(exc).__name__}: {exc}",
            "elapsed_seconds": round(elapsed, 6),
            "raw_result": _to_json({
                "status": "error",
                "error_type": type(exc).__name__,
                "error": str(exc),
            }),
        }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=3, help="How many times to run each question (default: 3).")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Output CSV path (default: results/benchmark_<timestamp>.csv next to this script).",
    )
    parser.add_argument("--sleep", type=float, default=0.0, help="Seconds to wait between calls (default: 0).")
    args = parser.parse_args()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    output_path = args.output or RESULTS_DIR / f"benchmark_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"

    fieldnames = ["question_id", "question"]
    for run in range(1, args.runs + 1):
        fieldnames.extend(f"{field}_run_{run}" for field in RUN_FIELDS)

    total_calls = len(QUESTIONS) * args.runs
    call_index = 0

    with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for question_id, question in enumerate(QUESTIONS, start=1):
            row = {"question_id": question_id, "question": question}

            for run in range(1, args.runs + 1):
                call_index += 1
                data = _run_once(question)

                for field in RUN_FIELDS:
                    row[f"{field}_run_{run}"] = data[field]

                print(
                    f"[{call_index}/{total_calls}] q{question_id} run={run} "
                    f"status={data['status']} "
                    f"({data['elapsed_seconds']:.2f}s)"
                )

                if args.sleep:
                    time.sleep(args.sleep)

            writer.writerow(row)
            f.flush()

    print(f"\nDone. Wrote {len(QUESTIONS)} rows ({args.runs} runs each) to {output_path}")


if __name__ == "__main__":
    main()

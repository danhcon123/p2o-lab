import json

from rdf.benchmark import run_benchmark


def test_run_once_preserves_complete_agent_trace(monkeypatch):
    agent_result = {
        "mode": "ollama_tool_calling",
        "tool_calls": ["search_equipment", "get_equipment_capacity"],
        "facts": [
            {
                "tool": "search_equipment",
                "arguments": {"query": "tank"},
                "result": {
                    "candidates": [{"label": "Tank-B001"}],
                    "status": "answered",
                },
            },
            {
                "tool": "get_equipment_capacity",
                "arguments": {"equipment_id": "Tank-B001"},
                "model_arguments": {},
                "executed_arguments": {"equipment_id": "Tank-B001"},
                "result": {
                    "capacity": "0.05",
                    "unit": "m3",
                    "status": "answered",
                },
            },
        ],
        "status": "partially_answered",
        "answer": "The capacity is documented.",
        "hazop_answer": "The medium is not documented.",
        "technical_evidence": ["capacity: 0.05 m3"],
        "limitations": ["Stored medium is unavailable."],
        "used_fallback": False,
        "llm_error": "",
    }
    monkeypatch.setattr(
        run_benchmark,
        "answer_question",
        lambda question: agent_result,
    )

    row = run_benchmark._run_once("test question")

    assert row["mode"] == "ollama_tool_calling"
    assert json.loads(row["tool_calls"]) == [
        "search_equipment",
        "get_equipment_capacity",
    ]
    assert json.loads(row["tool_arguments"]) == [
        {"tool": "search_equipment", "arguments": {"query": "tank"}},
        {
            "tool": "get_equipment_capacity",
            "arguments": {},
        },
    ]
    assert json.loads(row["tool_executed_arguments"])[1] == {
        "tool": "get_equipment_capacity",
        "arguments": {"equipment_id": "Tank-B001"},
    }
    assert json.loads(row["tool_results"])[1]["result"]["capacity"] == "0.05"
    assert json.loads(row["limitations"]) == ["Stored medium is unavailable."]
    assert json.loads(row["raw_result"]) == agent_result
    assert row["elapsed_seconds"] >= 0


def test_run_fields_include_complete_evaluation_data():
    expected = {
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
    }

    assert set(run_benchmark.RUN_FIELDS) == expected

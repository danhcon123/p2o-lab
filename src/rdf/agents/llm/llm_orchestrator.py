from __future__ import annotations

import os

from rdf.agents.llm.llm_client import ask_ollama_json
from rdf.agents.llm.prompts import build_initial_messages, build_tool_observation_message
from rdf.agents.llm.tool_registry import execute_tool


def answer_question_llm(question: str, verbose: bool) -> dict:
    """
    Ollama tool-caling loop.

    The LLM chooses tools.
    Python executes tools.
    The LLM answers only from tool results.
    """
    max_steps = int(os.getenv("MAX_AGENT_STEPS", "5"))

    messages = build_initial_messages(question)
    if verbose: 
        print(messages)

    trace = {
        "question": question,
        "mode": "ollama_tool_calling",
        "tool_calls": [],
        "facts": [],
        "status": "not_answerable",
        "answer": "",
        "hazop_answer": "",
        "technical_evidence": [],
        "limitations": [],
    }

    for _step in range(max_steps):
        decision = ask_ollama_json(messages)

        action = decision.get("action")

        if action == "tool_call":
            tool_name = decision.get("tool")
            arguments = decision.get("arguments", {})

            if not isinstance(arguments, dict):
                trace["status"] = "not_answerable"
                trace["answer"] = "The LLM returned invalid tool arguments."
                return trace

            model_arguments = dict(arguments)
            executed_arguments = _resolve_equipment_from_observations(
                arguments, trace["facts"]
            )
            result = execute_tool(tool_name, executed_arguments)

            trace["tool_calls"].append(tool_name)
            trace["facts"].append(
                {
                    "tool": tool_name,
                    # Keep "arguments" for backward compatibility.
                    # "arguments": executed_arguments,
                    "model_arguments": model_arguments,
                    "executed_arguments": executed_arguments,
                    "result": result,
                }
            )

            messages.append(build_tool_observation_message(tool_name, result))
            continue

        if action == "final_answer":
            trace["status"] = decision.get("status", "answered")
            trace["answer"] = decision.get("answer", "")
            trace["hazop_answer"] = decision.get("hazop_answer", "")
            trace["technical_evidence"] = decision.get("technical_evidence", [])
            trace["limitations"] = decision.get("limitations", [])
            return trace

        trace["status"] = "not_answerable"
        trace["answer"] = f"The LLM returned an invalid action: {action}"
        return trace

    trace["status"] = "not_answerable"
    trace["answer"] = (
        "The agent reached the maximum number of tool steps without enough "
        "evidence to answer. "
    )
    return trace


def _resolve_equipment_from_observations(arguments: dict, facts: list[dict]) -> dict:
    """
    If the LLM uses a URI from search_equipment, replace it with the candidate label.
    Also helps if the LLM searched first and then forgot to use the label.
    """

    args = dict(arguments or {})

    equipment_value = (
        args.get("equipment_id")
        or args.get("equipment_name")
        or args.get("equipment")
        or args.get("name")
        or args.get("label")
    )

    if not equipment_value:
        return args

    # If already a normal label like Tank-B001, keep it.
    if not str(equipment_value).startswith("http"):
        return args

    # Look through earlier search_equipment results.
    for fact in reversed(facts):
        if fact.get("tool") != "search_equipment":
            continue

        result = fact.get("result", {})
        candidates = result.get("candidates", [])

        for candidate in candidates:
            if candidate.get("uri") == equipment_value:
                args["equipment_id"] = candidate.get("label")
                return args

    return args

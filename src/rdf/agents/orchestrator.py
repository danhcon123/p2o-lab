from __future__ import annotations

import json
import os
import re

from dotenv import load_dotenv

from .fallback_intent import detect_intent, detect_entity, detect_pif_tag
from .llm_client import ask_ollama_json, LLMClientError
from .prompts import build_initial_messages, build_tool_observation_message
from .tool_registry import execute_tool

from ..tools.capacity import get_equipment_capacity
from ..tools.level_monitoring import get_level_monitoring
from ..tools.instrumentation import get_instrumentation_functions
from ..tools.explain_path import explain_equipment_pif_path
from ..tools.search import search_equipment, search_pifs

# ==========================================================================
# LLM
# ==========================================================================


load_dotenv()

def answer_question(question: str) -> dict:
    """
    Main entry point.

    Uses Ollama tool-calling mode if LLM_PROVIDER=ollama.
    Falls back to deterministic rule-based orchestrator otherwise. 
    """
    provider = os.getenv("LLM_PROVIDER", "none").lower()
    
    if provider == "ollama":
        try:
            return answer_question_llm(question)
        except LLMClientError as exc:
            fallback = answer_question_fallback(question)
            fallback["llm_error"] = str(exc)
            fallback["used_fallback"] = True
            return fallback
        
    return answer_question_fallback(question)

def answer_question_llm(question: str) -> dict:
    """
    Ollama tool-caling loop.
    
    The LLM chooses tools.
    Python executes tools.
    The LLM answers only from tool results.
    """
    max_steps = int(os.getenv("MAX_AGENT_STEPS", "3"))
    
    messages = build_initial_messages(question)
    
    trace = {
        "question": question,
        "mode": "ollama_tool_calling",
        "tool_calls": [],
        "facts": [],
        "status": "not_answerable",
        "answer": "",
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
            
            arguments = _resolve_equipment_from_observations(arguments, trace["facts"])
            result = execute_tool(tool_name, arguments)
            
            trace["tool_calls"].append(tool_name)
            trace["facts"].append(
                {
                    "tool": tool_name,
                    "arguments": arguments,
                    "result": result,
                }
            )
            
            messages.append(build_tool_observation_message(tool_name, result))
            continue
        
        if action == "final_answer":
            trace["status"] = decision.get("status", "answered")
            trace["answer"] = decision.get("answer", "")
            return trace

        trace["status"] = "not_answerable"
        trace["name"] = f"The LLM returned an invalid action: {action}"
        return trace
    
    trace["status"] = "not_answerable"
    trace["answer"] = (
        "The agent reached the maximum number of tool steps without enough "
        "evidence to answer. "
    )
    return trace

# ==========================================================================
# FALLBACK (provider = None)
# ==========================================================================

# intent -> (tool function, tool name string for the trace)
_TOOL_FOR_INTENT = {
    "equipment_capacity": (
        get_equipment_capacity,
        "get_equipment_capacity",
    ),
    "level_monitoring": (
        get_level_monitoring,
        "get_level_monitoring",
    ),
    "instrumentation_overview": (
        get_instrumentation_functions,
        "get_instrumentation_functions",
    ),
}

def answer_question_fallback(question: str) -> dict:
    intent = detect_intent(question)
    raw_entity = detect_entity(question)

    trace = {
        "question": question,
        "mode": "fallback_rule_based",
        "intent": intent,
        "entity": raw_entity,
        "tool_calls": [],
        "facts": {},
        "status": "not_answerable",
        "answer": "",
    }

    # Unsupported intent -> honest refusal, no tool call.
    if intent == "unsupported":
        trace["answer"] = (
            "I cannot answer this from the current RDF graph. "
            "The graph contains equipment, capacity, and instrumentation relations, "
            "but not the information this question asks for."
        )
        return trace

    # Resolve raw entity to canonical equipment label.
    equipment = _resolve_equipment(question, raw_entity)

    if equipment is None:
        trace["answer"] = "I could not identify which equipment the question is about."
        return trace

    trace["entity"] = equipment

    # Special handling for explain_path because it needs equipment + PIF tag.
    if intent == "explain_path":
        return _answer_explain_path(question, trace, equipment)

    # Normal one-equipment tools.
    tool_fn, tool_name = _TOOL_FOR_INTENT[intent]

    trace["tool_calls"].append(tool_name)
    result = tool_fn(equipment)
    trace["facts"] = result

    if result.get("status") == "answered":
        trace["status"] = "answered"
        trace["answer"] = _format_answer(intent, result)
    else:
        trace["answer"] = (
            f"I could not find this information for {equipment} in the RDF graph."
        )

    return trace

# ==========================================================================
# HELPERS
# ==========================================================================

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


def _resolve_equipment(question: str, raw_entity: str | None) -> str | None:
    """
    Resolve user wording to canonical equipment label.

    Examples:
    - Tank-B001 -> Tank-B001
    - B001      -> Tank-B001
    - tank      -> Tank-B001
    """

    # 1. Try explicit entity first.
    if raw_entity is not None:
        result = search_equipment(raw_entity)
        candidate = _first_candidate_label(result)
        if candidate:
            return candidate

    # 2. Try common natural-language equipment words.
    q = question.lower()

    equipment_words = [
        "tank",
        "vessel",
        "pump",
        "junction",
        "behälter",
        "behaelter",
        "pumpe",
    ]

    for word in equipment_words:
        if word in q:
            result = search_equipment(word)
            candidate = _first_candidate_label(result)
            if candidate:
                return candidate

    return None


def _first_candidate_label(search_result: dict) -> str | None:
    """
    Your search tools return:
    {
      "candidates": [...]
    }

    This helper extracts the first candidate label.
    """
    if search_result.get("status") != "answered":
        return None

    candidates = search_result.get("candidates", [])
    if not candidates:
        return None

    return candidates[0].get("label")


def _answer_explain_path(question: str, trace: dict, equipment: str) -> dict:
    """
    Explain RDF path from equipment to one PIF.

    Needs:
    - equipment, e.g. Tank-B001
    - PIF tag, e.g. LSHH102A
    """

    raw_tag = detect_pif_tag(question)
    pif_label = _resolve_pif_label(question, raw_tag)
    # pif_tag = _resolve_pif_tag(question, raw_tag)

    if pif_label is None:
        trace["tool_calls"].append("search_pifs")
        trace["status"] = "not_answerable"
        trace["answer"] = (
            f"I found the equipment {equipment}, but I could not identify which "
            "instrument/PIF tag should be explained. Please specify a tag such as "
            "LSHH102A, PSH102, TE102, or TT102A."
        )
        return trace

    trace["tool_calls"].append("explain_equipment_pif_path")
    result = explain_equipment_pif_path(equipment, pif_label)
    trace["facts"] = result

    if result.get("status") == "answered":
        trace["status"] = "answered"
        trace["answer"] = _format_answer("explain_path", result)
    else:
        trace["answer"] = (
            f"I could not prove the RDF path between {equipment} and {pif_label}."
        )

    return trace


def _resolve_pif_label(question: str, raw_tag: str | None) -> str | None:
    """
    Resolve explicit or vague PIF wording to a label.

    Important:
    explain_equipment_pif_path() expects the rdfs:label value:
    - PIF_LSHH102A

    Not only the short tag:
    - LSHH102A
    """

    if raw_tag is not None:
        result = search_pifs(raw_tag)
        candidate = _first_pif_label(result)

        if candidate:
            return candidate or raw_tag

        # Safe fallback for explicit tags
        # LSHH102A -> PIF_LSHH102A
        if raw_tag.upper().startswith("PIF_"):
            return raw_tag.upper()

        return f"PIF_{raw_tag.upper()}"
    
    result = search_pifs(question)

    if result.get("status") != "answered":
        return None

    candidates = result.get("candidates", [])

    # Only auto-select if unambiguos.
    if len(candidates) == 1:
        return candidates[0].get("label")

    return None


def _first_pif_label(search_result: dict) -> str | None:
    """
    Extract RDF PIF label from search_pifs() result.

    search_pifs() returns both:
    - label: PIF_LSHH102A
    - tag: LSHH102A
    """
    if search_result.get("status") != "answered":
        return None

    candidates = search_result.get("candidates", [])

    if not candidates:
        return None

    return candidates[0].get("label")


def _format_answer(intent: str, result: dict) -> str:
    if intent == "equipment_capacity":
        return (
            f"{result['equipment']} has a nominal capacity volume of "
            f"{result['capacity']} {result['unit']}."
        )

    if intent == "level_monitoring":
        fns = ", ".join(result["functions"])
        return (
            f"Yes. {result['equipment']} has filling-level monitoring using {fns}."
        )

    if intent == "instrumentation_overview":
        functions = result.get("functions", [])

        if not functions:
            return f"No instrumentation functions were found for {result['equipment']}."

        tags = ", ".join(fn["tag"] for fn in functions)
        return (
            f"{result['equipment']} has the following instrumentation functions: "
            f"{tags}."
        )

    if intent == "explain_path":
        equipment = result.get("equipment")
        pif = result.get("pif") or result.get("pif_tag") or result.get("tag")

        path = result.get("path", [])
        if path:
            path_text = " -> ".join(path)
            return f"{pif} is connected to {equipment} through this RDF path: {path_text}."

        return f"The RDF graph contains a valid connection between {equipment} and {pif}."

    return ""


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser()
    parser.add_argument("question", type=str)
    args = parser.parse_args()

    result = answer_question(args.question)
    print(json.dumps(result, indent=2, ensure_ascii=False))
from __future__ import annotations
from .fallback_intent import detect_intent, detect_entity
from ..tools.capacity import get_equipment_capacity
from ..tools.level_monitoring import get_level_monitoring

# intent -> (tool function, tool name string for the trace)
_TOOL_FOR_INTENT = {
    "equipment_capacity": (get_equipment_capacity, "get_equipment_capacity"),
    "level_monitoring":   (get_level_monitoring, "get_level_monitoring"),
}


def answer_question(question: str) -> dict:
    intent = detect_intent(question)
    entity = detect_entity(question)

    trace = {
        "question": question,
        "intent": intent,
        "entity": entity,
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

    # No entity -> can't query.
    if entity is None:
        trace["answer"] = "I could not identify which equipment the question is about."
        return trace

    tool_fn, tool_name = _TOOL_FOR_INTENT[intent]
    trace["tool_calls"].append(tool_name)
    result = tool_fn(entity)
    trace["facts"] = result

    if result.get("status") == "answered":
        trace["status"] = "answered"
        trace["answer"] = _format_answer(intent, result)
    else:
        trace["answer"] = (
            f"I could not find this information for {entity} in the RDF graph."
        )
    return trace


def _format_answer(intent: str, result: dict) -> str:
    if intent == "equipment_capacity":
        return f"{result['equipment']} has a nominal capacity volume of {result['capacity']} {result['unit']}."
    if intent == "level_monitoring":
        fns = ", ".join(result["functions"])
        return f"Yes. {result['equipment']} has filling-level monitoring using {fns}."
    return ""
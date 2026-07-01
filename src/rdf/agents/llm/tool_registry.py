"""
Tool registry for the HAZOP / DEXPI RDF agent.

Only tools listed here are callable by the LLM.
The LLM chooses the tool name and arguments.
Python executes the real RDF tool.
"""
from __future__ import annotations
from typing import Any, Callable

from rdf.tools.capacity import get_equipment_capacity
from rdf.tools.level_monitoring import get_level_monitoring
from rdf.tools.instrumentation import get_instrumentation_functions
from rdf.tools.explain_path import explain_equipment_pif_path
from rdf.tools.search import search_equipment, search_pifs, search_predicates

ToolFunction = Callable[..., dict[str, Any]]

# Normal tools exposed to the HAZOP agent.
TOOL_REGISTRY: dict[str, ToolFunction] = {
    "search_equipment": search_equipment,
    "search_pifs": search_pifs,
    "search_predicates": search_predicates,
    "get_equipment_capacity": get_equipment_capacity,
    "get_level_monitoring": get_level_monitoring,
    "get_instrumentation_functions": get_instrumentation_functions,
    "explain_equipment_pif_path": explain_equipment_pif_path,
}

_EQUIPMENT_TOOLS = {
    "get_equipment_capacity",
    "get_level_monitoring",
    "get_instrumentation_functions"
}

_PIF_PATH_TOOL = "explain_equipment_pif_path"

def normalize_arguments(tool_name:str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Normalize common LLM argument mistake before executing a tool."""
    args = dict(arguments or {})
    
    # Normalize equipment argument aliases.
    if tool_name in _EQUIPMENT_TOOLS or tool_name == _PIF_PATH_TOOL:
        if "equipment_id" not in args:
            for alias in ["equipment_name", "equipment", "name", "label"]:
                if alias in args:
                    args["equipment_id"] = args.pop(alias)
                    break

    # Normalize search_equipment aliases.
    if tool_name == "search_equipment":
        if "query" not in args:
            for alias in ["equipment_id", "equipment_name", "equipment", "name", "label"]:
                if alias in args:
                    args["query"] = args.pop(alias)
                    break

    # Normalize search_pifs aliases.
    if tool_name == "search_pifs":
        if "query" not in args:
            for alias in ["pif_label", "pif_tag", "tag", "instrument", "name", "label"]:
                if alias in args:
                    args["query"] = args.pop(alias)
                    break

    # Normalize PIF path aliases.
    if tool_name == _PIF_PATH_TOOL:
        if "pif_label" not in args:
            for alias in ["pif_id", "pif", "pif_tag", "tag", "instrument"]:
                if alias in args:
                    args["pif_label"] = args.pop(alias)
                    break
    
    return args


# Debug/discovery tools.
# Keep this separate for now. Not need to expose to normal LLM prompts yet.
DEBUG_TOOL_REGISTRY: dict[str, ToolFunction] = {
    "search_predicates": search_predicates,
}


TOOL_DESCRIPTIONS = """
Available tools:

1. search_equipment
Arguments:
{"query": "string"}
Use for plant equipment/components and equipment classes, such as tanks, pumps, valves, vessels, heat exchangers, BallValve, or equipment count questions.
If candidates are returned, use the candidate "label" as equipment_id for later tools. Do not use the candidate "uri".

2. search_pifs
Arguments:
{"query": "string"}
Use only for instruments/PIFs/sensors/transmitters/switches or instrument categories such as level, pressure, temperature, and flow.
Do not use for valves, pumps, tanks, vessels, heat exchangers, or equipment classes.

3. get_equipment_capacity
Arguments:
{"equipment_id": "string"}
Use for storage, volume, capacity, "speichert", "Volumen", "0.5 m³", "nominalCapacityVolume".
Important: equipment_id must be the equipment label, e.g. "Tank-B001". Do not use URI.

4. get_level_monitoring
Arguments:
{"equipment_id": "string"}
Use for "Füllstand", "Füllstandüberwachung", "level monitoring", "filling level", "überwacht Füllstand".
Important: equipment_id must be the equipment label, e.g. "Tank-B001". Do not use URI.

5. get_instrumentation_functions
Arguments:
{"equipment_id": "string"}
Use for general questions about all instruments connected to an equipment.
Important: equipment_id must be the equipment label, e.g. "Tank-B001". Do not use URI.

6. explain_equipment_pif_path
Arguments:
{"equipment_id": "string", "pif_label": "string"}
Use only when the user asks why or how a specific PIF belongs to an equipment.
Example pif_label: "PIF_LSHH102A".
"""

def execute_tool(tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """Execute a registered tool safely."""
    if tool_name not in TOOL_REGISTRY:
        return {
            "status": "not_answerable",
            "reason": f"Tool '{tool_name}' is not available for the normal HAZOP agent.",
            "available_tools": list(TOOL_REGISTRY.keys()),
            }
        
    tool = TOOL_REGISTRY[tool_name]
    normalized_arguments = normalize_arguments(tool_name, arguments)

    try:
        result = tool(**normalized_arguments)
    except TypeError as exc:
        return {
            "status": "invalid_input",
            "reason": f"Invalid arguments for tool '{tool_name}': {exc}",
            "arguments": normalized_arguments,
            "original_arguments": arguments,
        }
    except Exception as exc:
        return {
            "status": "error",
            "reason": f"Tool '{tool_name}' failed: {exc}",
            "arguments": normalized_arguments,
            "original_arguments": arguments,
        }
    return result
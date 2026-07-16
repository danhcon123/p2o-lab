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
from rdf.tools.nozzle import get_nozzle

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
    "get_nozzle": get_nozzle,
}

_EQUIPMENT_TOOLS = {
    "get_equipment_capacity",
    "get_level_monitoring",
    "get_instrumentation_functions",
    "get_nozzle",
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
Use for "Füllstand", "Füllstandsüberwachung", "level monitoring", "filling level", "überwacht Füllstand".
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
Verifies the OWL-inferred hazop:hasPIF relation and returns its supporting RDF path.

Argument rules:

- pif_label must use the exact PIF-label format and start with PIF_.
- If the user or a previous tool provides an instrument tag such as LSL102D, convert it to PIF_LSL102D before calling this tool.
- Do not pass an instrument tag without the PIF_ prefix.
If the input is a natural-language description rather than an exact tag, resolve it to an exact instrument tag first and then co- nstruct the PIF label.

Correct argument:{"equipment_id": "Tank-B001", "pif_label": "PIF_LSHH102A"}
Wrong argument:{"equipment_id": "Tank-B001", "pif_label": "LSHH102A"}
Example conversion:LSL102D -> PIF_LSL102D

"""

TOOL_DESCRIPTIONS_V1 = """
Available tools:

General tool rules:
- Use labels, not URIs, when calling tools.
- If the exact equipment_id is unknown, call search_equipment first.
- If search_equipment returns candidates, use the candidate "label" as equipment_id for later tools.
- Do not use the candidate "uri".
- If a specific PIF must be explained, use its exact pif_label, e.g. "PIF_LSHH102A".

1. search_equipment
Arguments:
{"query": "string"}
Use for finding plant equipment/components and equipment classes, such as tanks, pumps, valves, vessels, heat exchangers, BallValve, or equipment count questions.
Do not use for PIFs, sensors, transmitters, switches, or instrument categories.

2. search_pifs
Arguments:
{"query": "string"}
Use only for finding instruments/PIFs/sensors/transmitters/switches or instrument categories such as level, pressure, temperature, and flow.
Do not use for valves, pumps, tanks, vessels, heat exchangers, or equipment-count questions.

3. get_equipment_capacity
Arguments:
{"equipment_id": "string"}
Use for storage, volume, capacity, "speichert", "Volumen", "0.5 m³", "nominalCapacityVolume".
Important: equipment_id must be the equipment label, e.g. "Tank-B001". Do not use URI.

4. get_level_monitoring
Arguments:
{"equipment_id": "string"}
Use for questions about whether an equipment monitors level/Füllstand.
Relevant keywords: "Füllstand", "Füllstandsüberwachung", "Füllstandüberwachung", "level monitoring", "filling level", "überwacht Füllstand".
Important: equipment_id must be the equipment label, e.g. "Tank-B001". Do not use URI.

5. get_instrumentation_functions
Arguments:
{"equipment_id": "string"}
Use for general questions about all PIFs/instrumentation functions connected to an equipment.
This returns PIFs whose signal-generating function senses at a nozzle/sensing location belonging to the equipment.
Important: equipment_id must be the equipment label, e.g. "Tank-B001". Do not use URI.

6. explain_equipment_pif_path
Arguments:
{"equipment_id": "string", "pif_label": "string"}
Use when the agent needs to explain or prove why a specific PIF belongs to a specific equipment.
The tool verifies the OWL-inferred hazop:hasPIF relation and returns the explicit RDF path supporting that inference.
Use for evidence/traceability questions, especially when the user asks with terms such as:
"nachvollziehbar", "belegt", "zugeordnet", "Evidenz", "Grundlage", "traceable", "evidence", "proof", "assignment".
Use this when the user asks whether a specific PIF/tag is documented or traceably assigned to an equipment.
Examples:
- "Ist LSHH102A für Tank-B001 nachvollziehbar belegt?"
- "Wie ist LSL102D dem Tank-B001 zugeordnet?"
- "Welche Evidenz zeigt, dass PIF_LSHH102A zu Tank-B001 gehört?"
Also use it after get_instrumentation_functions or get_level_monitoring when RDF path evidence is required.

Argument rules:
equipment_id: exact equipment label, e.g. "Tank-B001".

pif_label: exact PIF label starting with "PIF_".
Convert instrument tags by adding the prefix:
"LSL102D" → "PIF_LSL102D"
Never pass an unprefixed tag or a URI.
For natural-language descriptions, first resolve the exact instrument tag, then add "PIF_".
Correct:
{"equipment_id": "Tank-B001", "pif_label": "PIF_LSHH102A"}
Wrong:
{"equipment_id": "Tank-B001", "pif_label": "LSHH102A"}

7. get_nozzle
Arguments:
{"equipment_id": "string"}
Use to get Nozzles of a equipment for e.g. "Tank-B001".
Important: equipment_id must be the equipment label, e.g. "Tank-B001". Do not use URI.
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

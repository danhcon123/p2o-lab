# RDF Package

RDF/SPARQL layer for the DEXPI knowledge graph: a low-level query CLI, a library of
saved exploratory SPARQL queries, a set of Python "tools" that answer specific
questions against the graph, and an agent layer that turns a natural-language
question into a tool call and an answer.

## Folder overview

```
rdf/
  query.py            Generic CLI: run any .sparql file against one or more TTL files.
  queries/             Saved, hand-written SPARQL queries for manual exploration/debugging.
  tools/                Python functions that query the graph and return structured dicts.
  agents/               Turns a natural-language question into tool calls + an answer.
```


| Path               | What it is                                                                                                                                                                                          |
| -------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `query.py`         | Standalone CLI. Loads TTL files, runs one`.sparql` file against them, prints the result table. Not used by the agents — it's a manual debugging/exploration tool.                                  |
| `queries/*.sparql` | A library of saved queries (`inspect_*`, `check_*`, `get_*`) used with `query.py` while exploring the graph by hand. Not imported by any Python code.                                               |
| `tools/`           | Python functions used by the agents. Each function loads the graph via`tools/graph_store.py` and returns a plain dict with a `status` field. See `tools/README.md` for the full function reference. |
| `agents/`          | Orchestration layer described below.                                                                                                                                                                |

## Agents architecture

`agents/orchestrator.py` is the single entry point, `answer_question(question: str) -> dict`.
It picks one of two independent code paths based on the `LLM_PROVIDER` env var and
otherwise does no work itself:

```
agents/
  orchestrator.py               Dispatcher only: picks llm vs fallback, has the CLI entry point.
  llm/
    llm_orchestrator.py          answer_question_llm(): the Ollama tool-calling loop.
    llm_client.py                Minimal HTTP client for local/cloud Ollama.
    tool_registry.py             TOOL_REGISTRY the LLM is allowed to call + execute_tool().
    prompts.py                   SYSTEM_PROMPT and chat message builders.
  fallback/
    fallback_orchestrator.py     answer_question_fallback(): deterministic rule-based path.
    fallback_intent.py           Keyword/regex based intent + entity/tag detection.
```

**LLM path** (`LLM_PROVIDER=ollama`): `answer_question_llm` sends the question and
`prompts.SYSTEM_PROMPT` to Ollama. The model replies with either a `tool_call`
(name + arguments) or a `final_answer`. Python executes the requested tool via
`tool_registry.execute_tool`, feeds the result back as an observation message, and
loops (bounded by `MAX_AGENT_STEPS`) until the model returns a `final_answer`. The
model never answers from its own knowledge — only from tool results.

If the Ollama request itself fails (`LLMClientError`, e.g. server unreachable), the
orchestrator transparently falls back to the rule-based path and marks the result
with `used_fallback: true` and `llm_error`.

**Fallback path** (any other `LLM_PROVIDER`, or default): `answer_question_fallback`
detects intent/entity with plain keyword and regex matching
(`fallback_intent.detect_intent`, `detect_entity`, `detect_pif_tag`), resolves the
entity to a canonical equipment label via `tools.search`, then calls exactly one
matching tool from `tools/` and formats its result into a sentence. No LLM involved.

Both paths return the same trace shape: `question`, `mode`, `tool_calls`, `facts`,
`status`, `answer`.

## Running the agent

⚠️ Before running the agent, the DEXPI XML must already be converted to a `.ttl` knowledge graph and saved under `src/dexpi/build/`, for example `src/dexpi/build/your_turtle_file.ttl`. The instructions for generating this file are described in [`../../INSTRUCTION.md`](../../INSTRUCTION.md).

Before using the LLM/Ollama path, copy the `.env.example` file in the repository root to a new `.env` file, also in the repository root:

```bash
cp .env.example .env
```

For local Ollama, keep the default local settings. For Ollama Cloud, set `OLLAMA_BASE_URL=https://ollama.com/api`, use `OLLAMA_MODEL=gemma4:31b-cloud`, and add your own `OLLAMA_API_KEY`.

```bash
# from the repo root
python -m rdf.agents.orchestrator "What is the capacity of Tank-B001?"

# if using uv, then
uv sync
cd src
uv run python -m rdf.agents.orchestrator "What is the capacity of the Tank-B001?"
```

This prints the full trace as JSON, e.g.:

```json
{
  "question": "What is the capacity of Tank-B001?",
  "mode": "fallback_rule_based",
  "tool_calls": ["get_equipment_capacity"],
  "status": "answered",
  "answer": "Tank-B001 has a nominal capacity volume of 0.05 m3."
}
```

By default (no `.env` / `LLM_PROVIDER` unset) it runs the deterministic fallback
path against the default graph (`src/dexpi/build/pydexpi_graph.ttl`, loaded by
`tools/graph_store.py`).

To use the Ollama tool-calling path instead, set in `.env` (see `.env.example`):

```bash
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434   # or https://ollama.com/api for cloud
OLLAMA_MODEL=qwen3.5:latest
MAX_AGENT_STEPS=3
# OLLAMA_API_KEY=...                     # only needed for the cloud endpoint
```

## Running `query.py`

`query.py` is independent of the agents/tools layer — a thin CLI around
`rdflib` for running any SPARQL file against any set of TTL files, mainly used
with the saved queries in `queries/`.

```bash
# from the repo root
python -m rdf.query <ttl-file> [<ttl-file> ...] -q <query.sparql> [-i rdfs|owl|none]
```

- `<ttl-file>...` — one or more Turtle files that make up the graph (ABox and, if
  needed, TBox/ontology files).
- `-q / --query` — path to a `.sparql` file (e.g. one of `queries/*.sparql`).
- `-i / --inference` — optional: apply `rdfs` or `owl` reasoning before querying.

Example, using the DEXPI test graph and one of the saved queries:

```bash
python -m rdf.query ./src/dexpi/build/pydexpi_graph.ttl  -q ./src/rdf/queries/check_equipment_to_instrument_direct_sensing_nozzle.sparql
```

Output is a plain `|`-separated table of the SELECT result's bindings.

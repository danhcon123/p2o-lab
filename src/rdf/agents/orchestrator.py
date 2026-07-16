from __future__ import annotations

import os

from dotenv import load_dotenv

from rdf.agents.llm.llm_client import LLMClientError
from rdf.agents.llm.llm_orchestrator import answer_question_llm
from rdf.agents.fallback.fallback_orchestrator import answer_question_fallback

load_dotenv()

def answer_question(question: str, verbose: bool) -> dict:
    """
    Main entry point.

    Uses Ollama tool-calling mode if LLM_PROVIDER=ollama.
    Falls back to deterministic rule-based orchestrator otherwise.
    """
    provider = os.getenv("LLM_PROVIDER", "none").lower()

    if provider == "ollama":
        try:
            return answer_question_llm(question, verbose)
        except LLMClientError as exc:
            fallback = answer_question_fallback(question)
            fallback["llm_error"] = str(exc)
            fallback["used_fallback"] = True
            return fallback

    return answer_question_fallback(question)


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser()
    parser.add_argument("question", type=str)
    parser.add_argument("-v", "--verbose", action="store_true")
    args = parser.parse_args()

    result = answer_question(args.question, args.verbose)
    print(json.dumps(result, indent=2, ensure_ascii=False))

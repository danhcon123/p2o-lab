"""Minimal Ollama client for local or cloud usage.

Local:
    OLLAMA_BASE_URL=http://localhost:11434/api
    OLLAMA_MODEL=qwen3.5:latest

Cloud:
    OLLAMA_BASE_URL=https://ollama.com/api
    OLLAMA_MODEL=gpt-oss:120b
    OLLAMA_API_KEY=your_api_key
"""

from __future__ import annotations

import json
import os
from typing import Any

import requests
from dotenv import load_dotenv

load_dotenv()

class LLMClientError(RuntimeError):
    """Raised when the LLM client cannot produce a valid response."""


def _get_base_url() -> str:
    """Return Ollama API base URL
    
    Supports both:
    - http://localhost:11434
    - http://localhost:11434/api
    - https://ollama.com/api
    """
    base_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/api").rstrip("/")

    if not base_url.endswith("/api"):
        base_url = f"{base_url}/api"

    return base_url

def _get_headers() -> dict[str, str]:
    """Return HTTP headers for local or cloud Ollama."""
    headers = {
        "Content-Type": "application/json",
    }

    api_key = os.getenv("OLLAMA_API_KEY")
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    return headers


def ask_ollama_json(
    messages: list[dict[str, str]],
    model: str | None = None,
    temperature: float = 0.0,
) -> dict[str, Any]:
    """Send chat messages to Ollama and parse the response as JSON.

    The prompt must instruct the model to return only JSON.
    """
    model_name = model or os.getenv("OLLAMA_MODEL", "qwen2.5:7b-instruct")
    url = f"{_get_base_url()}/chat"

    payload = {
        "model": model_name,
        "messages": messages,
        "stream": False,
        "options": {
            "temperature": temperature,
        },
    }

    try:
        response = requests.post(
            url,
            headers=_get_headers(),
            json=payload,
            timeout=60,
        )
        response.raise_for_status()
    except requests.RequestException as exc:
        raise LLMClientError(f"Ollama request failed: {exc}") from exc

    data = response.json()

    try:
        content = data["message"]["content"]
    except KeyError as exc:
        raise LLMClientError(f"Unexpected Ollama response shape: {data}") from exc

    return _parse_json_content(content)


def _parse_json_content(content: str) -> dict[str, Any]:
    """Parse JSON even if the model wraps it in Markdown fences."""
    cleaned = content.strip()

    if cleaned.startswith("```json"):
        cleaned = cleaned.removeprefix("```json").strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.removeprefix("```").strip()
    if cleaned.endswith("```"):
        cleaned = cleaned.removesuffix("```").strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as exc:
        raise LLMClientError(f"Model did not return valid JSON: {content}") from exc

    if not isinstance(parsed, dict):
        raise LLMClientError(f"Model JSON must be an object, got: {type(parsed)}")

    return parsed


if __name__ == "__main__":
    test_messages = [
        {
            "role": "system",
            "content": "Return only valid JSON.",
        },
        {
            "role": "user",
            "content": 'Return this exact JSON: {"ok": true}',
        },
    ]

    print(ask_ollama_json(test_messages))
from __future__ import annotations

import json
import os
import threading
from typing import Any


class BedrockError(RuntimeError):
    """Raised when AWS Bedrock is required but unavailable or returns unusable output."""


_LOG: list[dict[str, Any]] = []
_LOG_LOCK = threading.Lock()
_MAX_LOG = 40


def bedrock_available() -> bool:
    """True when the LLM path is enabled and AWS credentials are present."""
    if os.environ.get("FOOTY_AGENT_LLM", "auto") == "off":
        return False
    return bool(os.environ.get("AWS_ACCESS_KEY_ID") and os.environ.get("AWS_SECRET_ACCESS_KEY"))


def get_log() -> list[dict[str, Any]]:
    with _LOG_LOCK:
        return list(_LOG)


def clear_log() -> None:
    with _LOG_LOCK:
        _LOG.clear()


def _record(entry: dict[str, Any]) -> None:
    with _LOG_LOCK:
        entry["id"] = len(_LOG) + 1
        _LOG.append(entry)
        if len(_LOG) > _MAX_LOG:
            del _LOG[0 : len(_LOG) - _MAX_LOG]


def _model_id() -> str:
    return os.environ.get("FOOTY_AGENT_MODEL_ID", "eu.amazon.nova-lite-v1:0")


def _create_model():
    from strands.models.bedrock import BedrockModel

    return BedrockModel(
        model_id=_model_id(),
        region_name=os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION") or "eu-central-1",
        temperature=0,
        max_tokens=400,
    )


def extract_json(system_prompt: str, user_prompt: str, label: str = "Bedrock call") -> dict[str, Any]:
    """Ask Bedrock for a compact JSON object. AWS Bedrock is required — this raises BedrockError on any failure.

    Every call (success or failure) is recorded in the request/response log exposed via get_log().
    """
    entry: dict[str, Any] = {
        "label": label,
        "model": _model_id(),
        "system": system_prompt,
        "request": user_prompt,
        "response": None,
        "ok": False,
        "error": None,
    }

    if os.environ.get("FOOTY_AGENT_LLM", "auto") == "off":
        entry["error"] = "AWS Bedrock is disabled (FOOTY_AGENT_LLM=off)."
        _record(entry)
        raise BedrockError("AWS Bedrock is disabled (FOOTY_AGENT_LLM=off) but is required to run FootyAgent.")
    if not (os.environ.get("AWS_ACCESS_KEY_ID") and os.environ.get("AWS_SECRET_ACCESS_KEY")):
        entry["error"] = "Missing AWS credentials."
        _record(entry)
        raise BedrockError("AWS Bedrock credentials are required. Set AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY.")

    try:
        from strands import Agent
    except ImportError as error:
        entry["error"] = "strands-agents not installed."
        _record(entry)
        raise BedrockError("strands-agents is not installed; AWS Bedrock is required.") from error

    try:
        agent = Agent(model=_create_model(), system_prompt=system_prompt, tools=[])
        raw = str(agent(user_prompt))
    except Exception as error:  # noqa: BLE001 - surface any Bedrock/boto failure uniformly
        entry["error"] = str(error)
        _record(entry)
        raise BedrockError(f"AWS Bedrock request failed: {error}") from error

    entry["response"] = raw
    data = _coerce_json(raw)
    if data is None:
        entry["error"] = "No parseable JSON in response."
        _record(entry)
        raise BedrockError("AWS Bedrock returned no parseable JSON.")

    entry["ok"] = True
    _record(entry)
    return data


def _coerce_json(raw: str) -> dict[str, Any] | None:
    try:
        start = raw.index("{")
        end = raw.rindex("}") + 1
        return json.loads(raw[start:end])
    except (ValueError, json.JSONDecodeError):
        return None

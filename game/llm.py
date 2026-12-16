"""
Which model the agents talk to: OpenAI, or any OpenAI-compatible server
(Ollama, LM Studio, llama.cpp, vLLM, ...). Everything is read from the environment.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Dict, Optional

from agents import ModelSettings, OpenAIChatCompletionsModel, RunConfig

# Importing config loads the env files
from game import config as _config  # noqa: F401

DEFAULT_BASE_URLS = {
    "ollama": "http://localhost:11434/v1",
    "lmstudio": "http://localhost:1234/v1",
    "custom": "",
}
PROVIDERS = ("openai", *DEFAULT_BASE_URLS)


@dataclass(frozen=True)
class LLMSettings:
    provider: str
    model: Optional[str]  # None: let the Agents SDK pick its default OpenAI model
    referee_model: Optional[str]
    base_url: str
    api_key: str
    reasoning_effort: str

    @property
    def is_openai(self) -> bool:
        return self.provider == "openai"


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, "").strip() or default


def get_settings() -> LLMSettings:
    provider = _env("LLM_PROVIDER", "openai").lower()
    model = _env("LLM_MODEL") or None
    return LLMSettings(
        provider=provider,
        model=model,
        referee_model=_env("LLM_REFEREE_MODEL") or model,
        base_url=_env("LLM_BASE_URL", DEFAULT_BASE_URLS.get(provider, "")),
        # Local servers ignore the key, but the client refuses an empty one
        api_key=_env("LLM_API_KEY", "not-needed"),
        # Hidden "thinking" makes small local models several times slower
        reasoning_effort=_env("LLM_REASONING_EFFORT", "none" if provider == "ollama" else ""),
    )


def config_problem() -> Optional[str]:
    """Return a player-readable description of what is misconfigured, or None."""
    s = get_settings()
    if s.provider not in PROVIDERS:
        return f"Unknown LLM_PROVIDER '{s.provider}'. Use one of: {', '.join(PROVIDERS)}."
    if s.is_openai:
        if not _env("OPENAI_API_KEY"):
            return (
                "No OPENAI_API_KEY found. Add it to .env, or set LLM_PROVIDER=ollama "
                "and LLM_MODEL to play with a local model."
            )
        return None
    if not s.model:
        return f"LLM_PROVIDER={s.provider} also needs LLM_MODEL, e.g. LLM_MODEL=qwen3.5:9b."
    if not s.base_url:
        return f"LLM_PROVIDER={s.provider} also needs LLM_BASE_URL."
    return None


@lru_cache(maxsize=4)
def _client(base_url: str, api_key: str):
    from openai import AsyncOpenAI

    return AsyncOpenAI(base_url=base_url, api_key=api_key)


def agent_options(model: Optional[str], precise: bool = False) -> Dict[str, Any]:
    """
    Keyword arguments that point an Agent at the configured model. `precise` asks for the
    most likely answer rather than a varied one; OpenAI's reasoning models reject that setting,
    so it applies to other servers only.
    """
    s = get_settings()
    options: Dict[str, Any] = {}
    tuning: Dict[str, Any] = {}
    if not s.is_openai:
        options["model"] = OpenAIChatCompletionsModel(
            model=model or "", openai_client=_client(s.base_url, s.api_key)
        )
    elif model:
        options["model"] = model
    if s.reasoning_effort:
        from openai.types.shared import Reasoning

        tuning["reasoning"] = Reasoning(effort=s.reasoning_effort)
    if precise and not s.is_openai:
        tuning["temperature"] = 0.0
    if tuning:
        options["model_settings"] = ModelSettings(**tuning)
    return options


def run_config() -> RunConfig:
    """Traces are uploaded to OpenAI, so they are only kept on when OpenAI runs the game."""
    return RunConfig(tracing_disabled=not get_settings().is_openai)


def explain_error(error: Exception) -> str:
    """Turn a failed model call into something the player can act on."""
    s = get_settings()
    if type(error).__name__ in ("APIConnectionError", "APITimeoutError") and not s.is_openai:
        return f"Couldn't reach the model server at {s.base_url}. Is it running?"
    return f"Error: {error!s}"

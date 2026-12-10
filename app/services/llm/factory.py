"""Explicit provider selection; live mode never falls back to mock."""

from app.services.llm.mock import MockProvider


def get_provider(settings, call_budget=None):
    if settings.provider == "mock":
        return MockProvider()
    if settings.provider == "gemini":
        from app.services.llm.gemini import GeminiProvider
        return GeminiProvider(settings.gemini_api_key, settings.gemini_model, call_budget=call_budget)
    raise ValueError("LLM_PROVIDER must be either mock or gemini")
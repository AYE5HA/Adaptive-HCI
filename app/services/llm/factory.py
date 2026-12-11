"""Explicit provider selection; live mode never falls back to mock."""

from app.services.llm.mock import MockProvider


def get_provider(settings, call_budget=None):
    if settings.provider == "mock":
        return MockProvider()
    if settings.provider == "gemini":
        from app.services.llm.gemini import GeminiProvider
        return GeminiProvider(settings.gemini_api_key, settings.gemini_model, call_budget=call_budget)
    raise ValueError("LLM_PROVIDER must be either mock or gemini")

def get_judge_provider(settings, call_budget=None):
    """Create a separately configured Gemini judge at temperature zero."""
    if settings.provider != "gemini":
        raise ValueError("An independent Gemini judge is available only in Gemini mode")
    if not settings.gemini_judge_model:
        raise ValueError("Set GEMINI_JUDGE_MODEL to a separate judge model")
    if settings.gemini_judge_model == settings.gemini_model:
        raise ValueError("GEMINI_JUDGE_MODEL must differ from GEMINI_MODEL")
    from app.services.llm.gemini import GeminiProvider
    return GeminiProvider(
        settings.gemini_api_key,
        settings.gemini_judge_model,
        call_budget=call_budget,
        temperature=0.0,
    )

from app.core.config import Settings, get_settings
from app.llm.anthropic_provider import AnthropicLLM
from app.llm.base import LLMClient
from app.llm.fallback import FallbackLLM
from app.llm.openrouter_provider import OpenRouterLLM


def build_llm(settings: Settings) -> LLMClient | None:
    if settings.llm_provider == "anthropic":
        key = settings.anthropic_api_key.get_secret_value() if settings.anthropic_api_key else None
        return AnthropicLLM(settings.llm_model, api_key=key, timeout=settings.llm_timeout_seconds)
    if settings.llm_provider == "openrouter" and settings.openrouter_api_key:
        api_key = settings.openrouter_api_key.get_secret_value()
        models = [settings.llm_model]
        models += [m for m in settings.llm_fallback_models if m not in models]
        clients = [
            OpenRouterLLM(model, api_key=api_key, timeout=settings.llm_timeout_seconds)
            for model in models
        ]
        if len(clients) == 1:
            return clients[0]
        return FallbackLLM(clients, total_budget_seconds=settings.llm_total_budget_seconds)
    return None


def get_llm() -> LLMClient | None:
    """FastAPI dependency (overridden in tests). None means no model is configured."""
    return build_llm(get_settings())

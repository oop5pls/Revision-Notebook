from collections.abc import AsyncGenerator
from contextlib import aclosing
from dotenv import load_dotenv
from pathlib import Path
import os
from backend.llm.provider import ModelInfo, Provider
from backend.llm.OpenRouterProvider import OpenRouterProvider
from backend.llm.OllamaProvider import OllamaProvider
from backend.models.query_models import RetrievedDocument


load_dotenv(Path(__file__).resolve().parents[1] / "core" / ".env")


def pick_model(models: list[ModelInfo]) -> str | None:
    print(f"Available models: {[model.id for model in models]}")
    eligible = [model for model in models
                if model.context_length is not None
                and 20_000 <= model.context_length
                and model.parameter_count is not None and model.parameter_count > 0]
    eligible.sort(key=lambda model: (model.parameter_count, model.id))
    print(f"Eligible models: {eligible}")
    return eligible[len(eligible) // 2].id if eligible else None


def reasnoningmodel_hardcoded() -> str:
    return "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free"


def smallmodel() -> str:
    return "liquid/lfm-3-1.7b:free"


def create_provider() -> Provider | None:
    openrouter_key = (os.getenv("OPEN_ROUTER_API_KEY")
                      or os.getenv("OPENROUTER_API_KEY") or "").strip()

    # Automatic provider and model selection is paused for the comparison.
    ollama_key = os.getenv("OLLAMA_API_KEY", "").strip()
    name = os.getenv("LLM_PROVIDER", "").strip().lower()
    if not name:
        name = "openrouter" if openrouter_key else "ollama" if ollama_key else ""
    if name == "openrouter" and openrouter_key:
        model = pick_model(Provider.get_openrouter_free_models())
        if model:
            return OpenRouterProvider(openrouter_key, model)
    if name == "ollama":
        model = pick_model(Provider.get_ollama_free_models(ollama_key))
        if model:
            return OllamaProvider(ollama_key, model)
    return None

    # testing code for the comparison
    # if not openrouter_key:
    # return None
    # model = reasnoningmodel_hardcoded()
    # model = smallmodel()
    # return OpenRouterProvider(openrouter_key, model)


async def generate_answer(
    question: str, context_docs: list[RetrievedDocument], provider: Provider
) -> AsyncGenerator[str, None]:
    """Stream a paraphrase grounded solely in the retrieved database definitions."""
    if not context_docs:
        yield "No matching terms found in the knowledge base."
        return

    context = [
        f"Term: {document.term}\nDefinition: {document.definition}"
        for document in context_docs
    ]
    async with aclosing(provider.get_answer(question, context)) as stream:
        async for chunk in stream:
            yield chunk

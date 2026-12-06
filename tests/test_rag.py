from backend.services.rag import generate_answer, pick_model
from backend.models.query_models import RetrievedDocument, RetrievalResponse
from backend.llm.provider import ModelInfo, Provider
from backend.llm.OpenRouterProvider import OpenRouterProvider
from backend.llm.OllamaProvider import OllamaProvider
from backend.api.server import app, lifespan
from httpx import ASGITransport, AsyncClient
import os
import json
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

os.environ.setdefault(
    "DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test")


async def chunks(*values):
    for value in values:
        yield value


class RagTests(unittest.IsolatedAsyncioTestCase):
    def test_pick_model_middle_size(self):
        models = [
            ModelInfo("large", 100_000, 30_000_000_000),
            ModelInfo("small", 20_000, 7_000_000_000),
            ModelInfo("middle", 64_000, 14_000_000_000),
            ModelInfo("too-short", 19_999, 10_000_000_000),
            ModelInfo("too-long", 100_001, 10_000_000_000),
            ModelInfo("unknown", 64_000, None),
        ]
        self.assertEqual(pick_model(models), "middle")
        self.assertIsNone(pick_model(models[3:]))
        self.assertIsNone(pick_model([]))

    def test_openrouter_discovery_metadata(self):
        with patch("backend.llm.provider.requests.get") as get:
            get.return_value.json.return_value = {"data": [
                {"id": "org/model-14b:free", "context_length": 64_000},
                {"id": "org/model-30b", "context_length": 64_000},
            ]}
            self.assertEqual(Provider.get_openrouter_free_models(), [
                ModelInfo("org/model-14b:free", 64_000, 14_000_000_000)
            ])

    def test_ollama_discovery_metadata(self):
        with patch("backend.llm.provider.requests.get") as get, \
                patch("backend.llm.provider.requests.post") as post:
            get.return_value.json.return_value = {"models": [
                {"name": "local:8b"}, {"name": "remote:cloud"}
            ]}
            post.return_value.json.return_value = {"capabilities": ["completion"],
                                                   "model_info": {"general.architecture": "llama",
                                                                  "llama.context_length": 32_768,
                                                                  "general.parameter_count": 8_000_000_000}}
            self.assertEqual(Provider.get_ollama_free_models(), [
                ModelInfo("local:8b", 32_768, 8_000_000_000)
            ])
            post.assert_called_once()

    async def test_openrouter_stream(self):
        with patch("backend.llm.OpenRouterProvider.AsyncOpenAI") as factory:
            provider = OpenRouterProvider("test", "openrouter/free")
            stream = MagicMock()
            stream.__aenter__ = AsyncMock(return_value=stream)
            stream.__aexit__ = AsyncMock(return_value=False)
            stream.__aiter__.return_value = [
                SimpleNamespace(choices=[]),
                SimpleNamespace(choices=[SimpleNamespace(
                    finish_reason=None, delta=SimpleNamespace(content="Hello")
                )]),
            ]
            create = provider.client.chat.completions.create = AsyncMock(
                return_value=stream)
            for _ in range(2):
                self.assertEqual([x async for x in provider.get_answer("Q", ["C"])], ["Hello"])
            factory.assert_called_once()
            self.assertEqual(create.await_count, 2)
            self.assertTrue(create.call_args.kwargs["stream"])
            self.assert_grounded_messages(create.call_args.kwargs["messages"])

    async def test_ollama_stream(self):
        with patch("backend.llm.OllamaProvider.AsyncClient") as factory:
            provider = OllamaProvider("test", "gemma4:31b")
            provider.client.chat = AsyncMock(return_value=chunks(
                SimpleNamespace(message=SimpleNamespace(content="Hi")),
                SimpleNamespace(message=SimpleNamespace(content="")),
            ))
            self.assertEqual([x async for x in provider.get_answer("Q", ["C"])], ["Hi"])
            factory.assert_called_once()
            self.assertTrue(provider.client.chat.call_args.kwargs["stream"])
            self.assert_grounded_messages(provider.client.chat.call_args.kwargs["messages"])

    def assert_grounded_messages(self, messages):
        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("Do not use your own knowledge", messages[0]["content"])
        self.assertIn("insufficient", messages[0]["content"])
        self.assertEqual(messages[1]["role"], "user")
        self.assertEqual(json.loads(messages[1]["content"]), {
            "question": "Q", "retrieved_context": ["C"]
        })

    async def test_answer_route_and_lifespan(self):
        provider = MagicMock()
        provider.close = AsyncMock()
        provider.get_answer.side_effect = lambda *_: chunks("First", " second")
        doc = RetrievedDocument(term_id="a", term="A", definition="Definition")
        response = RetrievalResponse(query="Q", results=[doc])
        with patch("backend.api.server.create_provider", return_value=provider) as factory, \
                patch("backend.api.query_router.incoming_query", AsyncMock(return_value=response)):
            async with lifespan(app):
                async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                    for _ in range(2):
                        result = await client.post("/query/answer", json={"query": "Q"})
                        self.assertEqual(result.status_code, 200)
                        self.assertEqual(result.text, "First second")
            factory.assert_called_once()
            provider.close.assert_awaited_once()
            provider.get_answer.assert_called_with(
                "Q", ["Term: A\nDefinition: Definition"])

    async def test_no_context_does_not_call_provider(self):
        provider = MagicMock()
        self.assertIn("No matching terms", "".join([x async for x in generate_answer("Q", [], provider)]))
        provider.get_answer.assert_not_called()

    async def test_no_provider(self):
        with patch("backend.api.server.create_provider", return_value=None):
            async with lifespan(app):
                async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
                    response = await client.post("/query/answer", json={"query": "Q"})
                    self.assertEqual(response.status_code, 503)

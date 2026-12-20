from backend.llm.provider import Provider
from collections.abc import AsyncGenerator
from openai import AsyncOpenAI


class OpenRouterProvider(Provider):
    def __init__(self, apiKey: str, model: str):
        super().__init__(apiKey, model)
        self.client = AsyncOpenAI(
            api_key=apiKey, base_url="https://openrouter.ai/api/v1", timeout=60.0
        )

    async def get_answer(self, question: str, context: list[str]) -> AsyncGenerator[str, None]:
        stream = await self.client.chat.completions.create(
            model=self.model, messages=self.messages(question, context), stream=True
        )
        async with stream:
            async for chunk in stream:
                if not chunk.choices:
                    continue
                choice = chunk.choices[0]
                if choice.finish_reason == "error":
                    raise RuntimeError("OpenRouter generation failed")
                if choice.delta.content:
                    yield choice.delta.content

    async def close(self) -> None:
        await self.client.close()

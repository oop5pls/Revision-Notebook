from backend.llm.provider import Provider
from collections.abc import AsyncGenerator
from contextlib import aclosing
from ollama import AsyncClient


class OllamaProvider(Provider):
    def __init__(self, apiKey: str, model: str):
        super().__init__(apiKey, model)
        if apiKey:
            self.client = AsyncClient(
                host="https://ollama.com",
                headers={"Authorization": f"Bearer {apiKey}"}, timeout=60.0,
            )
        else:
            self.client = AsyncClient(host="http://localhost:11434", timeout=60.0)

    async def get_answer(self, question: str, context: list[str]) -> AsyncGenerator[str, None]:
        stream = await self.client.chat(
            model=self.model, messages=self.messages(question, context), stream=True
        )
        async with aclosing(stream):
            async for chunk in stream:
                if chunk.message.content:
                    yield chunk.message.content

    async def close(self) -> None:
        await self.client.close()

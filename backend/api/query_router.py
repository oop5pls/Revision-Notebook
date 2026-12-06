import logging
from contextlib import aclosing

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import StreamingResponse
from backend.models.query_models import QueryRequest, RetrievalResponse
from backend.services.retrieval import incoming_query
from backend.services.rag import generate_answer


router = APIRouter(prefix="/query")
logger = logging.getLogger(__name__)


# @router.post('', response_model=RetrievalResponse)
# async def run_query(request: QueryRequest):
#    return await incoming_query(request)


@router.post('/answer', response_class=StreamingResponse)
async def run_answer(request: QueryRequest, http_request: Request):
    provider = getattr(http_request.app.state, "llm_provider", None)
    if provider is None:
        raise HTTPException(503, "No LLM provider configured")

    try:
        response = await incoming_query(request)
    except Exception:
        logger.exception("Retrieval failed")
        raise HTTPException(500, "Error retrieving study notes")

    stream = generate_answer(request.query, response.results, provider)
    # Start the upstream request before sending HTTP headers, so initial errors
    # can still be returned as a normal HTTP error response.
    try:
        first_chunk = await anext(stream, None)
    except Exception:
        await stream.aclose()
        logger.exception("LLM generation failed")
        raise HTTPException(502, "LLM provider failed to generate an answer")

    async def body():
        async with aclosing(stream):
            if first_chunk is not None:
                yield first_chunk
            async for chunk in stream:
                yield chunk

    return StreamingResponse(body(), media_type="text/plain", headers={"Cache-Control": "no-store"})

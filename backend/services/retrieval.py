from backend.chroma import term_repository as chroma_funcs
from backend.database import term_repository as pg_funcs
from asyncio import to_thread
from backend.models.query_models import (
    QueryRequest,
    RetrievedDocument,
    RetrievalResponse
)


async def incoming_query(request: QueryRequest) -> RetrievalResponse:
    try:
        ids = await to_thread(
            chroma_funcs.query_natural_language,
            request.query,
            request.top_k
        )
    except Exception as e:
        raise Exception(f"Error querying Chroma: {str(e)}")

    terms = await pg_funcs.get_rows_by_id(ids)

    return RetrievalResponse(
        query=request.query,
        results=[
            RetrievedDocument.model_validate(term)
            for term in terms
        ]
    )

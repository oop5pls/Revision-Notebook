from fastapi import APIRouter
from backend.models.query_models import QueryRequest, RetrievalResponse
from backend.services.retrieval import incoming_query

router = APIRouter(prefix="/query")


@router.post('', response_model=RetrievalResponse)
async def run_query(request: QueryRequest):
    return await incoming_query(request)

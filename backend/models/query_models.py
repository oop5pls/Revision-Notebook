from pydantic import BaseModel, ConfigDict, Field


class QueryRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    query: str = Field(min_length=1)
    top_k: int = Field(default=5, ge=1, le=50)


class RetrievedDocument(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    term_id: str
    term: str
    definition: str
    subject_id: str | None = None
    category_id: str | None = None
    file_of_origin: str | None = None


class RetrievalResponse(BaseModel):
    query: str
    results: list[RetrievedDocument]

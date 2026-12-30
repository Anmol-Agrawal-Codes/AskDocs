"""Pydantic request and response models for the HTTP API."""

from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class PageTextResponse(BaseModel):
    page_number: int
    text: str


class DocumentExtractionResponse(BaseModel):
    filename: str
    page_count: int
    pages: list[PageTextResponse]


class DocumentIndexResponse(BaseModel):
    document_id: UUID
    filename: str
    page_count: int
    chunk_count: int


class SearchRequest(BaseModel):
    document_id: UUID
    query: str = Field(min_length=1, max_length=1000)
    top_k: int = Field(default=5, ge=1, le=10)

    @field_validator("query")
    @classmethod
    def query_must_not_be_blank(cls, value: str) -> str:
        query = value.strip()
        if not query:
            raise ValueError("The search query must not be blank.")
        return query


class SearchMatchResponse(BaseModel):
    filename: str
    page_number: int
    text: str


class SearchResponse(BaseModel):
    results: list[SearchMatchResponse]


class AnswerSource(SearchMatchResponse):
    source_number: int


class AnswerResponse(BaseModel):
    answer: str
    insufficient_evidence: bool
    sources: list[AnswerSource]

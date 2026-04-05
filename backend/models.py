from pydantic import BaseModel


class SearchResult(BaseModel):
    title: str
    url: str
    snippet: str


class EntityCell(BaseModel):
    value: str
    source_url: str


class Entity(BaseModel):
    attributes: dict[str, EntityCell]


class TableResponse(BaseModel):
    query: str
    columns: list[str]
    entities: list[Entity]

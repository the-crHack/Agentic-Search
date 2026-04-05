from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from pipeline.extractor import ExtractionError, extract_all
from pipeline.merger import merge_entities
from pipeline.scraper import scrape_all
from pipeline.search import SearchError, search_web
from models import TableResponse, Entity

app = FastAPI(title="Topic Table API")
DEFAULT_SCRAPE_TIMEOUT = 12

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class QueryRequest(BaseModel):
    query: str
    num_results: int = Field(default=6, ge=1, le=10)


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.post("/api/search", response_model=TableResponse)
async def run_pipeline(req: QueryRequest):
    if not req.query.strip():
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    try:
        search_results = search_web(req.query, num_results=req.num_results)
    except SearchError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)

    if not search_results:
        raise HTTPException(status_code=404, detail="No search results found")

    pages = await scrape_all(search_results, timeout=DEFAULT_SCRAPE_TIMEOUT)

    if not pages:
        raise HTTPException(status_code=502, detail="Failed to fetch readable content from search results")

    try:
        all_entities: list[Entity] = await extract_all(pages, req.query)
    except ExtractionError as e:
        raise HTTPException(status_code=e.status_code, detail=e.message)

    if not all_entities:
        raise HTTPException(status_code=404, detail="No entities could be extracted")

    columns, merged = merge_entities(all_entities)

    return TableResponse(query=req.query, columns=columns, entities=merged)

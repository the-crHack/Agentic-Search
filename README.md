# Topic Table

A system that takes any topic query and returns a structured, source-traced table of discovered entities — built for the CIIR Agentic Search Challenge.

**Live demo:** *(deploy to Railway/Render and add URL here)*

---

## What it does

Type a query like `"AI startups in healthcare"` or `"top pizza places in Brooklyn"` and get back a table like:

| Name | Description | Location | Founded | Source |
|------|-------------|----------|---------|--------|
| Tempus | AI-driven cancer diagnostics platform using genomic data | Chicago, IL | 2015 | techcrunch.com |
| Viz.ai | Stroke detection AI that alerts care teams in real time | San Francisco, CA | 2016 | forbes.com |

Every cell traces back to the exact URL it was extracted from.

---

## Architecture

```
Query
  │
  ▼
┌─────────────┐
│  1. Search  │  Tavily API → top N URLs + snippets, domain-diversified
└──────┬──────┘
       │
  ▼
┌─────────────┐
│  2. Scrape  │  Concurrent httpx fetches, HTML → clean text, snippet fallback
└──────┬──────┘
       │
  ▼
┌─────────────┐
│  3. Extract │  Single Groq (Llama 3.3 70B) call, per-cell source attribution
└──────┬──────┘
       │
  ▼
┌─────────────┐
│  4. Merge   │  Fuzzy dedup by name, richer values win, official sources preferred
└──────┬──────┘
       │
  ▼
TableResponse (JSON) → React frontend
```

**Stack:**
- Backend: Python 3.11+, FastAPI, httpx, BeautifulSoup
- LLM: Groq (Llama 3.3 70B) — free tier, ~2s latency
- Search: Tavily — built for AI agents, returns clean snippets
- Frontend: React + TypeScript + Vite

---

## Design decisions

### 1. Single LLM call per query (not one per page)
The naive approach calls the LLM once per scraped page. With 5–8 pages that's 5–8 API calls, adding latency and cost. Instead, all pages are batched into one prompt. Groq's 128k context window handles this easily. Result: **1 LLM call per search**, regardless of page count.

### 2. Per-cell source attribution
Each cell in the output carries its own `source_url`, not just the row. This means a single entity can have its `description` from one page and its `founded` date from another — which is accurate to how information is actually distributed across the web.

### 3. Domain diversification in search
Tavily sometimes returns multiple results from the same domain. A round-robin diversification pass ensures the LLM sees content from different sources, which directly improves entity variety in the output.

### 4. Scrape fallback to snippet
Many pages block scrapers (LinkedIn, Yelp, etc.). Rather than failing, the scraper falls back to the Tavily snippet for that URL. The snippet is usually enough for basic entity extraction and keeps the pipeline resilient.

### 5. Fuzzy entity deduplication
The merger uses `difflib.SequenceMatcher` with corporate suffix stripping to identify the same entity appearing across multiple pages (e.g. "OpenAI" and "OpenAI Inc." are the same). When merging, richer/longer values win, and official sources (where the entity name appears in the domain) are preferred for factual fields like location.

### 6. Few-shot prompting for description quality
Early versions produced generic descriptions like "pizza restaurant" or "AI company". The fix was a few-shot example in the system prompt showing the model the contrast between a bad and good description. This reliably produces specific, page-grounded descriptions.

### 7. In-memory caching
Both the search layer (`lru_cache`) and extraction layer (dict cache keyed by content hash) cache results. Repeated queries with the same content skip the LLM entirely.

---

## Trade-offs

| Decision | Upside | Downside |
|----------|--------|----------|
| Single batched LLM call | Fast, cheap | Large prompts can hit context limits on 10+ pages |
| Groq free tier | Zero cost | 14,400 req/day limit, occasional rate limits |
| Tavily free tier | 1000 searches/month free | Quota exhausts quickly under heavy use |
| Scraping raw HTML | No paid scraping service needed | JS-heavy sites return empty content |
| In-memory cache | Fast repeat queries | Cache lost on server restart, no persistence |
| No streaming | Simpler implementation | User waits for full result before seeing anything |

---

## Known limitations

- **JS-rendered pages** (React SPAs, LinkedIn, Yelp) can't be scraped — falls back to snippet only
- **LinkedIn/people searches** are unreliable: multiple people share names, profiles are gated
- **Cache is in-memory** — restarts clear it; a Redis layer would fix this
- **No streaming** — the full pipeline runs before anything is shown to the user
- **LLM hallucination** — the model occasionally invents plausible-sounding facts; the system prompt instructs it not to, but this can't be fully prevented
- **Source diversity** depends on Tavily's index — niche topics may return results from few domains

---

## Setup

### Prerequisites
- Python 3.11+
- Node.js 18+
- A [Tavily](https://app.tavily.com) API key (free: 1000 searches/month)
- A [Groq](https://console.groq.com) API key (free: 14,400 requests/day)

### Backend

```bash
cd topic-table/backend

python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

pip install -r requirements.txt

cp .env.example .env
# Edit .env and fill in your keys:
#   TAVILY_API_KEY=tvly-...
#   GROQ_API_KEY=gsk_...

uvicorn main:app --reload
# → http://localhost:8000
```

### Frontend

```bash
cd topic-table/frontend

npm install
npm run dev
# → http://localhost:5173
```

### API

```
POST /api/search
Content-Type: application/json

{
  "query": "AI startups in healthcare",
  "num_results": 5
}
```

Response:
```json
{
  "query": "AI startups in healthcare",
  "columns": ["name", "description", "location", "founded"],
  "entities": [
    {
      "attributes": {
        "name":        { "value": "Tempus",  "source_url": "https://..." },
        "description": { "value": "AI-driven cancer diagnostics...", "source_url": "https://..." },
        "location":    { "value": "Chicago, IL", "source_url": "https://..." }
      }
    }
  ]
}
```

---

## Project structure

```
topic-table/
├── backend/
│   ├── main.py                  # FastAPI app, pipeline orchestration
│   ├── models.py                # Pydantic schemas (SearchResult, Entity, TableResponse)
│   ├── requirements.txt
│   ├── .env.example
│   └── pipeline/
│       ├── search.py            # Tavily search + domain diversification
│       ├── scraper.py           # Concurrent httpx scraping + fallback
│       ├── extractor.py         # Groq LLM extraction, caching, error handling
│       └── merger.py            # Fuzzy dedup + attribute merging
└── frontend/
    └── src/
        ├── App.tsx              # Main UI, search, controls, loading states
        ├── api.ts               # Fetch wrapper
        ├── types.ts             # TypeScript types
        └── components/
            └── ResultTable.tsx  # Sortable table, source hover highlight
```

---

## Possible extensions

- **Streaming responses** — stream entities as they're extracted rather than waiting for the full batch
- **Redis caching** — persist cache across restarts
- **Playwright scraping** — handle JS-rendered pages
- **CSV export** — alongside the existing JSON export
- **Query refinement** — let the LLM suggest better queries if results are sparse
- **Confidence scores** — have the LLM rate how confident it is in each extracted value

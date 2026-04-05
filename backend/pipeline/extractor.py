"""
Stage 3: LLM Extraction
Single Groq call with all pages batched.
Each entity must declare which page it came from via source_url.
Noisy attributes (rating, website, pricing) are stripped.
"""
import asyncio
import json
import os
import re
from groq import Groq
from models import Entity, EntityCell

MODEL_NAME = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
BLOCKED_ATTRS = {"rating", "website", "url", "price", "pricing", "cost", "score"}


class ExtractionError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        self.message = message
        self.status_code = status_code
        super().__init__(message)


SYSTEM_PROMPT = """You extract structured entities from multiple web pages for a topic query.

RULES:
1. Extract every named entity relevant to the query. Pull from ALL pages — not just the first one.
2. For each entity provide these fields (omit if not found on the page):
   - name
   - description: 2-3 sentences SPECIFIC to this entity. Quote or closely paraphrase the page. Include style, specialty, signature items, what makes it unique. NEVER write generic labels like "pizza restaurant" or "AI company".
   - highlights: the single most interesting fact (award, signature dish, founding story, famous customer, unique feature)
   - category: specific type (e.g. "Neapolitan Pizza", "Healthcare AI", "Vector Database")
   - location: city or address if mentioned
   - founded: year if mentioned
   - key_people: owner/founder names if mentioned
3. Every attribute value must be: {"value": "...", "source_url": "<URL of the page this fact came from>"}
4. source_url must be one of the exact URLs provided in the pages below.
5. Do not invent facts. Only use what the pages actually say.
6. Do not repeat the same entity twice.

BAD description: "Pizza restaurant in Brooklyn" / "AI startup" / "Open source tool"
GOOD description: "Coal-fired pies where owner Dom DeMarco has hand-stretched every dough since 1965, finishing each pie with fresh-cut basil and imported olive oil — the crust has a distinct char unlike any other slice in the city"

Return ONLY valid JSON:
{
  "entities": [
    {
      "name":        {"value": "...", "source_url": "https://..."},
      "description": {"value": "...", "source_url": "https://..."},
      "highlights":  {"value": "...", "source_url": "https://..."},
      "category":    {"value": "...", "source_url": "https://..."},
      "location":    {"value": "...", "source_url": "https://..."},
      "founded":     {"value": "...", "source_url": "https://..."},
      "key_people":  {"value": "...", "source_url": "https://..."}
    }
  ]
}"""


def _build_prompt(pages: list[dict], query: str) -> str:
    sections = []
    for i, page in enumerate(pages, 1):
        sections.append(
            f"=== PAGE {i} ===\n"
            f"URL: {page.get('url', '')}\n"
            f"Title: {page.get('title', '')}\n"
            f"Content:\n{page.get('text', '') or page.get('snippet', '')}"
        )
    return (
        f"Topic query: {query}\n\n"
        "Extract entities from ALL pages below. "
        "Each page likely contains different entities — spread extraction across all sources.\n\n"
        + "\n\n".join(sections)
    )


def extract_all_sync(pages: list[dict], query: str) -> list[Entity]:
    key = os.getenv("GROQ_API_KEY", "")
    if not key:
        raise ExtractionError(
            "GROQ_API_KEY is missing. Get a free key at https://console.groq.com",
            status_code=401,
        )
    if not pages:
        return []

    valid_urls = {p.get("url", "") for p in pages if p.get("url")}
    fallback_url = pages[0].get("url", "")

    try:
        client = Groq(api_key=key)
        resp = client.chat.completions.create(
            model=MODEL_NAME,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": _build_prompt(pages, query)},
            ],
            temperature=0.1,
            response_format={"type": "json_object"},
            max_tokens=4096,
        )
        raw = resp.choices[0].message.content or "{}"
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            m = re.search(r"\{.*\}", raw, re.DOTALL)
            payload = json.loads(m.group(0)) if m else {}

    except ExtractionError:
        raise
    except Exception as ex:
        msg = str(ex)
        low = msg.lower()
        if "invalid_api_key" in low or "401" in msg or "authentication" in low:
            raise ExtractionError(
                "Your GROQ_API_KEY is invalid. Get a new key at https://console.groq.com",
                status_code=401,
            )
        if "429" in msg or "rate_limit" in low or "quota" in low:
            raise ExtractionError(
                "Groq rate limit hit. Wait a moment and retry — https://console.groq.com",
                status_code=429,
            )
        raise ExtractionError(f"Groq error: {msg}", status_code=502)

    entities: list[Entity] = []
    for raw_entity in payload.get("entities", []):
        if not isinstance(raw_entity, dict):
            continue

        attrs: dict[str, EntityCell] = {}
        for attr, raw_val in raw_entity.items():
            if attr.lower() in BLOCKED_ATTRS:
                continue
            if isinstance(raw_val, dict):
                value = str(raw_val.get("value", "")).strip()
                src = str(raw_val.get("source_url", "")).strip()
                # validate source — must be one of our actual pages
                src = src if src in valid_urls else fallback_url
            else:
                value = str(raw_val).strip()
                src = fallback_url

            if value:
                attrs[attr] = EntityCell(value=value, source_url=src)

        name_cell = attrs.get("name")
        if not name_cell or not name_cell.value.strip():
            continue
        entities.append(Entity(attributes=attrs))

    return entities


async def extract_all(pages: list[dict], query: str) -> list[Entity]:
    return await asyncio.to_thread(extract_all_sync, pages, query)

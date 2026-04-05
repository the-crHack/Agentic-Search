"""
Stage 4: Merger
Combines entities extracted from multiple pages.
Uses pragmatic normalization so obvious aliases merge without collapsing unrelated rows too aggressively.
"""
import re
from difflib import SequenceMatcher
from urllib.parse import urlparse
from models import Entity


CORPORATE_SUFFIXES = {
    "inc", "incorporated", "llc", "ltd", "limited", "corp", "corporation",
    "co", "company", "plc", "group", "technologies", "technology",
}


def _normalize_text(value: str) -> str:
    tokens = re.findall(r"[a-z0-9]+", value.lower())
    return " ".join(tokens)


def _canonical_name(value: str) -> str:
    tokens = [token for token in re.findall(r"[a-z0-9]+", value.lower()) if token not in CORPORATE_SUFFIXES]
    return " ".join(tokens)


def _attr_value(entity: Entity, attr: str) -> str:
    cell = entity.attributes.get(attr)
    return _normalize_text(cell.value) if cell else ""


def _source_domain(entity: Entity, attr: str) -> str:
    cell = entity.attributes.get(attr)
    if not cell:
        return ""
    try:
        return urlparse(cell.source_url).netloc.lower().removeprefix("www.")
    except Exception:
        return ""


def _looks_like_official_source(entity_name: str, source_url: str) -> bool:
    try:
        domain = urlparse(source_url).netloc.lower().removeprefix("www.")
    except Exception:
        return False
    name_tokens = [token for token in re.findall(r"[a-z0-9]+", entity_name.lower()) if token not in CORPORATE_SUFFIXES]
    if not name_tokens:
        return False
    joined = "".join(name_tokens)
    return joined in domain.replace("-", "").replace(".", "")


def _should_replace(existing_value: str, candidate_value: str) -> bool:
    existing_len = len(existing_value.strip())
    candidate_len = len(candidate_value.strip())
    if candidate_len <= existing_len:
        return False
    if existing_len < 18:
        return candidate_len >= existing_len + 8
    return candidate_len >= max(int(existing_len * 1.5), existing_len + 20)


def _is_same_entity(left: Entity, right: Entity) -> bool:
    left_name = left.attributes.get("name")
    right_name = right.attributes.get("name")
    if not left_name or not right_name:
        return False

    left_canonical = _canonical_name(left_name.value)
    right_canonical = _canonical_name(right_name.value)
    if left_canonical and left_canonical == right_canonical:
        return True

    similarity = SequenceMatcher(None, left_canonical, right_canonical).ratio()
    if similarity >= 0.95:
        return True

    if similarity >= 0.86:
        for attr in ("location", "headquarters", "category"):
            left_value = _attr_value(left, attr)
            right_value = _attr_value(right, attr)
            if left_value and left_value == right_value:
                return True

    return False


def merge_entities(all_entities: list[Entity]) -> tuple[list[str], list[Entity]]:
    merged: list[Entity] = []

    for entity in all_entities:
        name_cell = entity.attributes.get("name")
        if not name_cell or not name_cell.value.strip():
            continue

        match = next((candidate for candidate in merged if _is_same_entity(candidate, entity)), None)
        if not match:
            merged.append(entity)
            continue

        for attr, cell in entity.attributes.items():
            existing = match.attributes.get(attr)
            if not existing:
                match.attributes[attr] = cell
                continue

            if _normalize_text(existing.value) == _normalize_text(cell.value):
                continue

            entity_name = match.attributes["name"].value
            if attr in {"location", "address", "headquarters"}:
                existing_official = _looks_like_official_source(entity_name, existing.source_url)
                candidate_official = _looks_like_official_source(entity_name, cell.source_url)
                if candidate_official and not existing_official:
                    match.attributes[attr] = cell
                    continue
                if existing_official and not candidate_official:
                    continue

            if _source_domain(match, attr) != (urlparse(cell.source_url).netloc.lower().removeprefix("www.") if cell.source_url else ""):
                if not _should_replace(existing.value, cell.value):
                    continue
            elif _should_replace(existing.value, cell.value):
                match.attributes[attr] = cell

    col_counts: dict[str, int] = {}
    for entity in merged:
        for col in entity.attributes:
            col_counts[col] = col_counts.get(col, 0) + 1

    columns = sorted(col_counts.keys(), key=lambda col: (col != "name", -col_counts[col], col))
    merged.sort(
        key=lambda entity: (
            -len(entity.attributes),
            entity.attributes.get("name").value.lower() if entity.attributes.get("name") else "",
        )
    )
    return columns, merged

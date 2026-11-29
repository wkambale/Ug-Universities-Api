from __future__ import annotations

import re
import unicodedata
from urllib.parse import urlsplit

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

AUA_ID_PATTERN = re.compile(r"^AUA-([A-Z]{2})-([0-9]{6})$")
COUNTRY_ALPHA2_PATTERN = re.compile(r"^[A-Z]{2}$")
DOMAIN_HOSTNAME_PATTERN = re.compile(
    r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$"
)
_SLUG_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def normalize_search_text(text: str) -> str:
    """Fold Unicode accents, lowercase, and collapse whitespace for consistent matching."""
    decomposed = unicodedata.normalize("NFKD", text)
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return " ".join(ascii_only.lower().split())


def slugify_institution(name: str, country_alpha2: str | None = None) -> str:
    """Generate a stable ASCII URL slug from an institution name and optional country code."""
    base = normalize_search_text(name)
    slug = _SLUG_NON_ALNUM.sub("-", base).strip("-")
    if not slug:
        raise ValueError("Institution name must contain at least one alphanumeric character.")
    if country_alpha2:
        code = country_alpha2.strip().lower()
        if not re.fullmatch(r"[a-z]{2}", code):
            raise ValueError(f"Invalid ISO alpha-2 country code: {country_alpha2!r}")
        return f"{slug}-{code}"
    return slug


def format_aua_id(country_alpha2: str, sequence: int) -> str:
    """Format a permanent institutional identifier such as AUA-UG-000001."""
    code = country_alpha2.strip().upper()
    if not COUNTRY_ALPHA2_PATTERN.fullmatch(code):
        raise ValueError(f"Invalid ISO alpha-2 country code: {country_alpha2!r}")
    if sequence < 1 or sequence > 999999:
        raise ValueError(f"Sequence number must be between 1 and 999999, got {sequence}")
    return f"AUA-{code}-{sequence:06d}"


def validate_aua_id(value: str) -> str:
    """Validate and normalize a permanent AUA institutional identifier."""
    cleaned = value.strip().upper()
    if not AUA_ID_PATTERN.fullmatch(cleaned):
        raise ValueError(f"Invalid AUA identifier: {value!r}")
    return cleaned


def normalize_domain(raw: str) -> str:
    """Normalize a raw domain, email address, or URL into a clean lowercase hostname."""
    candidate = raw.strip().lower()
    if not candidate:
        raise ValueError("Domain must not be blank.")
    if "@" in candidate and "://" not in candidate:
        candidate = candidate.rsplit("@", 1)[1]
    if "://" in candidate:
        parsed = urlsplit(candidate)
        candidate = (parsed.hostname or "").lower()
    else:
        candidate = candidate.split("/", 1)[0].split("?", 1)[0].split("#", 1)[0]
        if ":" in candidate:
            candidate = candidate.split(":", 1)[0]
    candidate = candidate.rstrip(".")
    if candidate.startswith("www.") and candidate.count(".") >= 2:
        candidate = candidate[4:]
    if not candidate or not DOMAIN_HOSTNAME_PATTERN.fullmatch(candidate):
        raise ValueError(f"Invalid domain name: {raw!r}")
    return candidate


async def next_aua_id(db: AsyncSession, country_alpha2: str) -> str:
    """Compute the next sequential permanent AUA identifier for the given country code."""
    from app.catalog.models import Institution

    code = country_alpha2.strip().upper()
    if not COUNTRY_ALPHA2_PATTERN.fullmatch(code):
        raise ValueError(f"Invalid ISO alpha-2 country code: {country_alpha2!r}")

    prefix = f"AUA-{code}-"
    result = await db.execute(
        select(Institution.aua_id).where(Institution.aua_id.like(f"{prefix}%"))
    )
    max_seq = 0
    for (existing_id,) in result.all():
        match = AUA_ID_PATTERN.fullmatch(existing_id)
        if match:
            max_seq = max(max_seq, int(match.group(2)))
    return format_aua_id(code, max_seq + 1)

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from difflib import SequenceMatcher

from app.catalog.datapack import InstitutionPackEntry
from app.catalog.identifiers import normalize_search_text


@dataclass(frozen=True)
class DuplicateCandidate:
    reason: str
    left_aua_id: str
    right_aua_id: str
    similarity: float
    detail: str


def _name_variants(inst: InstitutionPackEntry) -> list[str]:
    raw = [inst.name, inst.official_name, *inst.alternative_names, *inst.former_names]
    variants: list[str] = []
    for item in raw:
        norm = normalize_search_text(item)
        if norm and norm not in variants:
            variants.append(norm)
    return variants


def detect_duplicates(
    institutions: Sequence[InstitutionPackEntry],
    *,
    name_threshold: float = 0.88,
) -> list[DuplicateCandidate]:
    """Flag potential duplicate institutions for human review without auto-merging."""
    candidates: list[DuplicateCandidate] = []
    seen_pairs: set[tuple[str, str, str]] = set()

    def record(reason: str, left_id: str, right_id: str, similarity: float, detail: str) -> None:
        a, b = sorted((left_id, right_id))
        key = (reason, a, b)
        if key not in seen_pairs:
            seen_pairs.add(key)
            candidates.append(
                DuplicateCandidate(
                    reason=reason,
                    left_aua_id=a,
                    right_aua_id=b,
                    similarity=round(similarity, 3),
                    detail=detail,
                )
            )

    # Index primary/secondary domains across all institutions
    domain_owners: dict[str, list[str]] = {}
    abbrev_owners: dict[tuple[str, str], list[str]] = {}
    variants_by_id: dict[str, list[str]] = {}

    for inst in institutions:
        variants_by_id[inst.aua_id] = _name_variants(inst)
        for dom in inst.domains:
            domain_owners.setdefault(dom.domain, []).append(inst.aua_id)
        if inst.abbreviation:
            ab_key = (inst.country, normalize_search_text(inst.abbreviation))
            abbrev_owners.setdefault(ab_key, []).append(inst.aua_id)

    for domain_name, owners in domain_owners.items():
        if len(owners) > 1:
            for i in range(len(owners)):
                for j in range(i + 1, len(owners)):
                    record(
                        "shared_domain",
                        owners[i],
                        owners[j],
                        1.0,
                        f"Both records reference domain {domain_name!r}",
                    )

    for (country_code, abbrev), owners in abbrev_owners.items():
        if len(owners) > 1:
            for i in range(len(owners)):
                for j in range(i + 1, len(owners)):
                    record(
                        "shared_abbreviation_same_country",
                        owners[i],
                        owners[j],
                        1.0,
                        f"Both records in {country_code} share abbreviation {abbrev!r}",
                    )

    # Same-country name similarity (exact and fuzzy)
    by_country: dict[str, list[InstitutionPackEntry]] = {}
    for inst in institutions:
        by_country.setdefault(inst.country, []).append(inst)

    for _country_code, group in by_country.items():
        for i in range(len(group)):
            left = group[i]
            left_variants = variants_by_id[left.aua_id]
            for j in range(i + 1, len(group)):
                right = group[j]
                right_variants = variants_by_id[right.aua_id]
                best_ratio = 0.0
                best_pair = ("", "")
                for lv in left_variants:
                    for rv in right_variants:
                        ratio = 1.0 if lv == rv else SequenceMatcher(None, lv, rv).ratio()
                        if ratio > best_ratio:
                            best_ratio = ratio
                            best_pair = (lv, rv)
                if best_ratio == 1.0:
                    record(
                        "exact_name",
                        left.aua_id,
                        right.aua_id,
                        1.0,
                        f"Exact normalized name match: {best_pair[0]!r}",
                    )
                elif best_ratio >= name_threshold:
                    record(
                        "fuzzy_name",
                        left.aua_id,
                        right.aua_id,
                        best_ratio,
                        f"Similar names: {best_pair[0]!r} vs {best_pair[1]!r}",
                    )

    return candidates

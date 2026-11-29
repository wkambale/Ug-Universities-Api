from __future__ import annotations

from contextlib import suppress
from typing import Any
from urllib.parse import quote

import httpx

from african_universities.exceptions import (
    AfricanUniversitiesError,
    AuthenticationError,
    NotFoundError,
    RateLimitError,
    ValidationError,
)
from african_universities.models import (
    AccreditationRecord,
    AccreditationStats,
    Campus,
    CountryCoverageStats,
    CountryDetail,
    DomainLookupResult,
    DomainRecord,
    ExportResult,
    Institution,
    InstitutionListPage,
    InstitutionStats,
    NearbyCampusHit,
    RegulatoryAuthority,
    SourceRecord,
)


def _clean_params(params: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in params.items() if v is not None}


def _build_headers(admin_token: str | None) -> dict[str, str]:
    headers = {"Accept": "application/json"}
    if admin_token:
        headers["Authorization"] = f"Bearer {admin_token}"
    return headers


def _raise_for_status(response: httpx.Response) -> None:
    if response.status_code < 400:
        return

    message = f"HTTP {response.status_code}"
    with suppress(ValueError):
        payload = response.json()
        if isinstance(payload, dict) and payload.get("message"):
            message = str(payload["message"])

    if response.status_code in {401, 403}:
        raise AuthenticationError(
            f"Authentication failed ({response.status_code}).",
            status_code=response.status_code,
        )
    if response.status_code == 404:
        raise NotFoundError(message, status_code=404)
    if response.status_code in {400, 422}:
        raise ValidationError(message, status_code=response.status_code)
    if response.status_code == 429:
        retry_header = response.headers.get("Retry-After")
        retry_after = int(retry_header) if retry_header and retry_header.isdigit() else None
        raise RateLimitError(message, status_code=429, retry_after=retry_after)
    raise AfricanUniversitiesError(message, status_code=response.status_code)


def _parse_export(response: httpx.Response, *, is_json: bool) -> ExportResult:
    parsed_json: dict[str, Any] | None = None
    if is_json:
        raw = response.json()
        if isinstance(raw, dict):
            parsed_json = raw
    return ExportResult(
        content=response.content,
        content_type=response.headers.get("content-type", ""),
        dataset_version=response.headers.get("X-Dataset-Version"),
        generated_at=response.headers.get("X-Generated-At"),
        attribution=response.headers.get("X-Data-Attribution"),
        parsed_json=parsed_json,
    )


class AfricanUniversitiesClient:
    """Synchronous typed client for the African Universities API."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        *,
        timeout: float = 15.0,
        admin_token: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.Client(
            base_url=self._base_url,
            timeout=timeout,
            headers=_build_headers(admin_token),
            transport=transport,
        )

    def __repr__(self) -> str:
        return f"AfricanUniversitiesClient(base_url={self._base_url!r})"

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> AfricanUniversitiesClient:
        return self

    def __exit__(self, *args: object) -> None:
        self.close()

    def _get_json(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            response = self._client.get(path, params=_clean_params(params or {}))
        except httpx.RequestError as exc:
            raise AfricanUniversitiesError(f"Network error requesting {path}") from exc
        _raise_for_status(response)
        payload = response.json()
        if not isinstance(payload, dict):
            raise AfricanUniversitiesError(f"Unexpected non-object JSON payload from {path}")
        return payload

    def list_institutions(
        self,
        *,
        country: str | None = None,
        institution_type: str | None = None,
        ownership: str | None = None,
        accreditation_status: str | None = None,
        verification_status: str | None = None,
        city: str | None = None,
        region: str | None = None,
        is_active: bool | None = None,
        has_verified_domain: bool | None = None,
        search: str | None = None,
        ordering: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> InstitutionListPage:
        payload = self._get_json(
            "/api/v1/institutions",
            {
                "country": country,
                "institution_type": institution_type,
                "ownership": ownership,
                "accreditation_status": accreditation_status,
                "verification_status": verification_status,
                "city": city,
                "region": region,
                "is_active": is_active,
                "has_verified_domain": has_verified_domain,
                "search": search,
                "ordering": ordering,
                "page": page,
                "page_size": page_size,
            },
        )
        return InstitutionListPage.model_validate(payload)

    def search_institutions(
        self,
        q: str,
        *,
        country: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> InstitutionListPage:
        payload = self._get_json(
            "/api/v1/institutions/search",
            {"q": q, "country": country, "page": page, "page_size": page_size},
        )
        return InstitutionListPage.model_validate(payload)

    def get_institution(self, identifier: str) -> Institution:
        payload = self._get_json(f"/api/v1/institutions/{quote(identifier, safe='')}")
        return Institution.model_validate(payload["data"])

    def resolve(self, identifier: str) -> dict[str, Any]:
        payload = self._get_json(f"/api/v1/resolve/{quote(identifier, safe='')}")
        return dict(payload["data"])

    def get_campuses(self, identifier: str) -> list[Campus]:
        payload = self._get_json(f"/api/v1/institutions/{quote(identifier, safe='')}/campuses")
        return [Campus.model_validate(item) for item in payload["data"]]

    def get_domains(self, identifier: str) -> list[DomainRecord]:
        payload = self._get_json(f"/api/v1/institutions/{quote(identifier, safe='')}/domains")
        return [DomainRecord.model_validate(item) for item in payload["data"]]

    def get_accreditation(self, identifier: str) -> list[AccreditationRecord]:
        payload = self._get_json(f"/api/v1/institutions/{quote(identifier, safe='')}/accreditation")
        return [AccreditationRecord.model_validate(item) for item in payload["data"]]

    def get_sources(self, identifier: str) -> list[SourceRecord]:
        payload = self._get_json(f"/api/v1/institutions/{quote(identifier, safe='')}/sources")
        return [SourceRecord.model_validate(item) for item in payload["data"]]

    def list_countries(
        self,
        *,
        subregion: str | None = None,
        coverage_status: str | None = None,
        has_institutions: bool | None = None,
    ) -> list[CountryDetail]:
        payload = self._get_json(
            "/api/v1/countries",
            {
                "subregion": subregion,
                "coverage_status": coverage_status,
                "has_institutions": has_institutions,
            },
        )
        return [CountryDetail.model_validate(item) for item in payload["data"]]

    def get_country(self, code: str) -> CountryDetail:
        payload = self._get_json(f"/api/v1/countries/{quote(code.upper(), safe='')}")
        return CountryDetail.model_validate(payload["data"])

    def lookup_domain(self, domain: str) -> DomainLookupResult:
        payload = self._get_json("/api/v1/domains/lookup", {"domain": domain})
        return DomainLookupResult.model_validate(payload["data"])

    def list_authorities(self, *, country: str | None = None) -> list[RegulatoryAuthority]:
        payload = self._get_json("/api/v1/accreditation/authorities", {"country": country})
        return [RegulatoryAuthority.model_validate(item) for item in payload["data"]]

    def geo_nearby(
        self,
        lat: float,
        lng: float,
        *,
        radius_km: float = 25.0,
        limit: int = 20,
    ) -> list[NearbyCampusHit]:
        payload = self._get_json(
            "/api/v1/geo/nearby",
            {"lat": lat, "lng": lng, "radius_km": radius_km, "limit": limit},
        )
        return [NearbyCampusHit.model_validate(item) for item in payload["data"]]

    def get_country_coverage_stats(self) -> CountryCoverageStats:
        payload = self._get_json("/api/v1/stats/countries")
        return CountryCoverageStats.model_validate(payload["data"])

    def get_institution_stats(self) -> InstitutionStats:
        payload = self._get_json("/api/v1/stats/institutions")
        return InstitutionStats.model_validate(payload["data"])

    def get_accreditation_stats(self) -> AccreditationStats:
        payload = self._get_json("/api/v1/stats/accreditation")
        return AccreditationStats.model_validate(payload["data"])

    def export_country(self, code: str, *, fmt: str = "json") -> ExportResult:
        path = f"/api/v1/export/countries/{quote(code.upper(), safe='')}"
        try:
            response = self._client.get(path, params={"format": fmt})
        except httpx.RequestError as exc:
            raise AfricanUniversitiesError(f"Network error requesting {path}") from exc
        _raise_for_status(response)
        return _parse_export(response, is_json=(fmt.lower() == "json"))


class AsyncAfricanUniversitiesClient:
    """Asynchronous typed client for the African Universities API."""

    def __init__(
        self,
        base_url: str = "http://127.0.0.1:8000",
        *,
        timeout: float = 15.0,
        admin_token: str | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self._base_url,
            timeout=timeout,
            headers=_build_headers(admin_token),
            transport=transport,
        )

    def __repr__(self) -> str:
        return f"AsyncAfricanUniversitiesClient(base_url={self._base_url!r})"

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> AsyncAfricanUniversitiesClient:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    async def _get_json(self, path: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
        try:
            response = await self._client.get(path, params=_clean_params(params or {}))
        except httpx.RequestError as exc:
            raise AfricanUniversitiesError(f"Network error requesting {path}") from exc
        _raise_for_status(response)
        payload = response.json()
        if not isinstance(payload, dict):
            raise AfricanUniversitiesError(f"Unexpected non-object JSON payload from {path}")
        return payload

    async def list_institutions(
        self,
        *,
        country: str | None = None,
        institution_type: str | None = None,
        ownership: str | None = None,
        verification_status: str | None = None,
        search: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> InstitutionListPage:
        payload = await self._get_json(
            "/api/v1/institutions",
            {
                "country": country,
                "institution_type": institution_type,
                "ownership": ownership,
                "verification_status": verification_status,
                "search": search,
                "page": page,
                "page_size": page_size,
            },
        )
        return InstitutionListPage.model_validate(payload)

    async def search_institutions(
        self,
        q: str,
        *,
        country: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> InstitutionListPage:
        payload = await self._get_json(
            "/api/v1/institutions/search",
            {"q": q, "country": country, "page": page, "page_size": page_size},
        )
        return InstitutionListPage.model_validate(payload)

    async def get_institution(self, identifier: str) -> Institution:
        payload = await self._get_json(f"/api/v1/institutions/{quote(identifier, safe='')}")
        return Institution.model_validate(payload["data"])

    async def list_countries(
        self,
        *,
        subregion: str | None = None,
        coverage_status: str | None = None,
    ) -> list[CountryDetail]:
        payload = await self._get_json(
            "/api/v1/countries",
            {"subregion": subregion, "coverage_status": coverage_status},
        )
        return [CountryDetail.model_validate(item) for item in payload["data"]]

    async def lookup_domain(self, domain: str) -> DomainLookupResult:
        payload = await self._get_json("/api/v1/domains/lookup", {"domain": domain})
        return DomainLookupResult.model_validate(payload["data"])

    async def geo_nearby(
        self,
        lat: float,
        lng: float,
        *,
        radius_km: float = 25.0,
        limit: int = 20,
    ) -> list[NearbyCampusHit]:
        payload = await self._get_json(
            "/api/v1/geo/nearby",
            {"lat": lat, "lng": lng, "radius_km": radius_km, "limit": limit},
        )
        return [NearbyCampusHit.model_validate(item) for item in payload["data"]]

    async def get_country_coverage_stats(self) -> CountryCoverageStats:
        payload = await self._get_json("/api/v1/stats/countries")
        return CountryCoverageStats.model_validate(payload["data"])

    async def get_institution_stats(self) -> InstitutionStats:
        payload = await self._get_json("/api/v1/stats/institutions")
        return InstitutionStats.model_validate(payload["data"])

    async def get_accreditation_stats(self) -> AccreditationStats:
        payload = await self._get_json("/api/v1/stats/accreditation")
        return AccreditationStats.model_validate(payload["data"])

    async def export_country(self, code: str, *, fmt: str = "json") -> ExportResult:
        path = f"/api/v1/export/countries/{quote(code.upper(), safe='')}"
        try:
            response = await self._client.get(path, params={"format": fmt})
        except httpx.RequestError as exc:
            raise AfricanUniversitiesError(f"Network error requesting {path}") from exc
        _raise_for_status(response)
        return _parse_export(response, is_json=(fmt.lower() == "json"))

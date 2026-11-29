from __future__ import annotations

import socket
from dataclasses import dataclass

import httpx

from app.catalog.identifiers import normalize_domain


@dataclass(frozen=True)
class DomainTechnicalReport:
    raw: str
    normalized: str | None
    syntax_valid: bool
    dns_resolves: bool | None = None
    https_reachable: bool | None = None
    https_status_code: int | None = None
    final_url: str | None = None
    ownership_verified: bool = False
    note: str = "Technical DNS and HTTPS checks do not establish official institutional ownership."


def check_domain_syntax(raw: str) -> DomainTechnicalReport:
    """Validate and normalize domain syntax offline without network calls."""
    try:
        normalized = normalize_domain(raw)
    except ValueError as exc:
        return DomainTechnicalReport(
            raw=raw,
            normalized=None,
            syntax_valid=False,
            note=str(exc),
        )
    return DomainTechnicalReport(
        raw=raw,
        normalized=normalized,
        syntax_valid=True,
    )


def check_domain_technical(
    raw: str, *, perform_network_checks: bool = False, timeout: float = 5.0
) -> DomainTechnicalReport:
    """Run syntax checks and optional DNS/HTTPS reachability probes (never implying ownership)."""
    syntax_report = check_domain_syntax(raw)
    if not syntax_report.syntax_valid or syntax_report.normalized is None:
        return syntax_report
    if not perform_network_checks:
        return syntax_report

    host = syntax_report.normalized
    dns_ok = False
    try:
        socket.getaddrinfo(host, 443)
        dns_ok = True
    except OSError:
        dns_ok = False

    https_ok: bool | None = None
    status_code: int | None = None
    final_url: str | None = None
    if dns_ok:
        try:
            with httpx.Client(timeout=timeout, follow_redirects=True) as client:
                response = client.head(f"https://{host}/")
                status_code = response.status_code
                https_ok = response.status_code < 500
                final_url = str(response.url)
        except httpx.HTTPError:
            https_ok = False

    return DomainTechnicalReport(
        raw=raw,
        normalized=host,
        syntax_valid=True,
        dns_resolves=dns_ok,
        https_reachable=https_ok,
        https_status_code=status_code,
        final_url=final_url,
        ownership_verified=False,
    )

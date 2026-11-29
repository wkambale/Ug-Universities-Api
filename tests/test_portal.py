from __future__ import annotations

import re
from pathlib import Path

import pytest

PORTAL_PATH = Path(__file__).resolve().parent.parent / "index.html"


@pytest.mark.asyncio
async def test_portal_route_serves_html_with_portal_csp(client):
    """GET /portal serves index.html and root advertises the portal route."""
    root_res = await client.get("/")
    assert root_res.status_code == 200
    assert root_res.json()["portal"] == "/portal"

    res = await client.get("/portal")
    assert res.status_code == 200
    assert "text/html" in res.headers.get("content-type", "")
    assert "fonts.googleapis.com" in res.headers.get("Content-Security-Policy", "")
    assert "African Universities API" in res.text


def test_portal_design_accessibility_and_code_hygiene():
    """Verify index.html enforces design principles, WCAG 2.2 AA markup, and fixed JS recipes."""
    html = PORTAL_PATH.read_text(encoding="utf-8")

    # Editorial and typography rules from principles.md
    assert "\u2014" not in html, "Em dash found in index.html"
    assert "\u2013" not in html, "En dash found in index.html"
    assert "text-transform: uppercase" not in html
    assert "text-transform: capitalize" not in html
    assert "scroll-behavior: smooth" not in html
    assert "#000000" not in html.lower()
    assert "rounded-full" not in html
    assert not re.search(r"border-radius:\s*(20px|40px|50%|9999px)", html)
    assert "Inter" in html
    assert "JetBrains Mono" in html
    assert 'font-feature-settings: "cv11", "ss01"' in html
    assert "text-wrap: balance" in html
    assert "text-wrap: pretty" in html
    assert "tabular-nums" in html

    # No hardcoded hex outside :root token block
    style_match = re.search(r"<style>(.*?)</style>", html, flags=re.DOTALL)
    assert style_match is not None
    style_body = style_match.group(1)
    without_root = re.sub(r":root\s*\{.*?\}", "", style_body, flags=re.DOTALL)
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", without_root), (
        "Hardcoded hex color found outside :root in CSS"
    )

    # Fixed interactive and security issues
    assert "uniapi.aiforuganda.org" not in html
    assert "const { data } = await res.json();" in html
    assert "bindPopup(`<b>" not in html
    assert "new URLSearchParams(" in html
    assert 'class="inline-code">country<' in html
    assert 'aria-label="Go to top"' in html

    # Every target="_blank" link carries rel="noopener noreferrer"
    blank_links = re.findall(r"<a\b[^>]*target=\"_blank\"[^>]*>", html)
    assert blank_links, "Expected external links with target=_blank"
    for tag in blank_links:
        assert 'rel="noopener noreferrer"' in tag, f"Missing rel=noopener noreferrer on {tag}"

    # Accessible accordions, tabs, mobile drawer, and labeled form inputs
    assert 'role="tablist"' in html
    assert 'role="tab"' in html
    assert 'role="tabpanel"' in html
    assert 'aria-expanded="false"' in html
    assert 'id="mobile-menu-open"' in html
    assert 'event.key === "Escape"' in html

    for input_id in (
        "hero-base-url",
        "dir-search",
        "dir-country",
        "dir-ownership",
        "dir-verification",
        "dir-domain",
        "country-subregion",
        "country-status",
        "download-country",
        "explorer-endpoint",
        "explorer-type",
        "explorer-ordering",
        "explorer-location",
        "explorer-search",
        "explorer-page-size",
    ):
        assert f'for="{input_id}"' in html, f"Missing <label for={input_id!r}>"
        assert f'id="{input_id}"' in html, f"Missing control id={input_id!r}"

    # Continental directory, coverage dashboard, methodology, downloads, and governance sections
    for section_id in (
        'id="coverage"',
        'id="directory"',
        'id="countries"',
        'id="methodology"',
        'id="downloads"',
        'id="governance"',
    ):
        assert section_id in html, f"Missing portal section {section_id}"

    assert "/api/v1/stats/countries" in html
    assert "/api/v1/stats/institutions" in html
    assert "/api/v1/institutions/search" in html
    assert "/api/v1/domains/lookup" in html
    assert "/api/v1/export/json" in html
    assert "innerHTML" not in html, "Unsafe innerHTML usage found in index.html"

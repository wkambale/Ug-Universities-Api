from __future__ import annotations

import json
import logging

import pytest

from app.core.logging import JsonLogFormatter, resolve_request_id


@pytest.mark.asyncio
async def test_request_id_generated_and_propagated(client):
    """Responses include a generated X-Request-ID and echo valid caller IDs."""
    res_auto = await client.get("/health")
    assert res_auto.status_code == 200
    assert res_auto.headers.get("X-Request-ID")

    res_echo = await client.get("/health", headers={"X-Request-ID": "req-abc-123.4"})
    assert res_echo.headers.get("X-Request-ID") == "req-abc-123.4"


def test_resolve_request_id_rejects_unsafe_values():
    """Control characters, spaces, and overly long IDs are replaced with UUID v4."""
    assert resolve_request_id("valid_id-1.2") == "valid_id-1.2"
    for bad in ("bad\r\nid", "has spaces", "a" * 200, ""):
        generated = resolve_request_id(bad)
        assert generated != bad
        assert len(generated) == 36


def test_json_log_formatter_emits_cloud_logging_fields():
    """JsonLogFormatter outputs structured JSON with severity and HTTP telemetry fields."""
    formatter = JsonLogFormatter()
    record = logging.LogRecord(
        name="africa_universities_api.http",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="%s %s %s",
        args=("GET", "/health", 200),
        exc_info=None,
    )
    record.request_id = "req-test-1"
    record.method = "GET"
    record.path = "/health"
    record.status_code = 200
    record.latency_ms = 1.25

    parsed = json.loads(formatter.format(record))
    assert parsed["severity"] == "INFO"
    assert parsed["message"] == "GET /health 200"
    assert parsed["request_id"] == "req-test-1"
    assert parsed["status_code"] == 200
    assert parsed["latency_ms"] == 1.25

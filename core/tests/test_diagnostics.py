"""Tests for diagnostics crash endpoints (H3)."""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from voltengine.api.routes_diagnostics import router


@pytest.fixture
def test_app():
    """Create a test FastAPI app with the diagnostics router."""
    from fastapi import FastAPI
    app = FastAPI()
    app.include_router(router)
    return app


@pytest.fixture
def client(test_app):
    """TestClient for the diagnostics endpoints."""
    return TestClient(test_app)


@pytest.fixture
def temp_crash_log():
    """Temporarily redirect crash log to a temp file."""
    with tempfile.TemporaryDirectory() as tmpdir:
        temp_log = Path(tmpdir) / "crash-log.jsonl"
        with patch("voltengine.api.routes_diagnostics.CRASH_LOG_FILE", temp_log):
            with patch("voltengine.api.routes_diagnostics.CRASH_LOG_DIR", Path(tmpdir)):
                yield temp_log


def test_post_crash_append(temp_crash_log, client):
    """Test that POST /diagnostics/crash appends a JSONL entry."""
    response = client.post(
        "/diagnostics/crash",
        json={"source": "web", "message": "Test error", "stack": "traceback...", "context": {"user": "test"}},
    )
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

    # Verify file content
    lines = temp_crash_log.read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["source"] == "web"
    assert entry["message"] == "Test error"
    assert entry["stack"] == "traceback..."
    assert entry["context"] == {"user": "test"}
    assert "ts" in entry


def test_post_crash_missing_fields(temp_crash_log, client):
    """Test that missing source or message returns 400."""
    response = client.post("/diagnostics/crash", json={"source": "web"})
    assert response.status_code == 400
    
    response = client.post("/diagnostics/crash", json={"message": "test"})
    assert response.status_code == 400
    
    response = client.post("/diagnostics/crash", json={})
    assert response.status_code == 400


def test_get_crash_read(temp_crash_log, client):
    """Test that GET /diagnostics/crash returns last N entries."""
    # Write some entries
    for i in range(5):
        client.post("/diagnostics/crash", json={"source": "test", "message": f"Error {i}"})
    
    # Read last 3
    response = client.get("/diagnostics/crash?limit=3")
    assert response.status_code == 200
    entries = response.json()
    assert len(entries) == 3
    assert entries[0]["message"] == "Error 2"
    assert entries[1]["message"] == "Error 3"
    assert entries[2]["message"] == "Error 4"


def test_get_crash_default_limit(temp_crash_log, client):
    """Test default limit of 20."""
    for i in range(25):
        client.post("/diagnostics/crash", json={"source": "test", "message": f"Error {i}"})
    
    response = client.get("/diagnostics/crash")
    assert response.status_code == 200
    entries = response.json()
    assert len(entries) == 20
    assert entries[0]["message"] == "Error 5"
    assert entries[-1]["message"] == "Error 24"


def test_get_crash_empty(temp_crash_log, client):
    """Test reading from empty log."""
    response = client.get("/diagnostics/crash")
    assert response.status_code == 200
    assert response.json() == []


def test_crash_log_rotation(temp_crash_log, client):
    """Test log rotation at ~1MB."""
    from voltengine.api.routes_diagnostics import CRASH_LOG_MAX_SIZE
    
    # First write enough data to get close to the limit
    chunk = "x" * 10000
    for _ in range(100):  # ~1MB total
        client.post("/diagnostics/crash", json={"source": "test", "message": chunk})
    
    # Now write a large entry to trigger rotation
    large_message = "y" * (CRASH_LOG_MAX_SIZE + 100)
    client.post("/diagnostics/crash", json={"source": "test", "message": large_message})
    
    # Original file should be rotated to .1
    rotated = temp_crash_log.with_suffix(".1")
    assert rotated.exists()
    
    # New file should have the entry
    lines = temp_crash_log.read_text(encoding="utf-8").strip().split("\n")
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["message"] == large_message


def test_crash_log_multiple_sources(temp_crash_log, client):
    """Test logging from different sources."""
    client.post("/diagnostics/crash", json={"source": "web", "message": "Web error"})
    client.post("/diagnostics/crash", json={"source": "desktop", "message": "Desktop panic"})
    client.post("/diagnostics/crash", json={"source": "api", "message": "API error"})
    
    response = client.get("/diagnostics/crash")
    assert response.status_code == 200
    entries = response.json()
    sources = [e["source"] for e in entries]
    assert sources == ["web", "desktop", "api"]


def test_invalid_json_body(temp_crash_log, client):
    """Test that invalid JSON returns 400."""
    response = client.post(
        "/diagnostics/crash",
        content="not json",
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 400


def test_crash_log_context_optional(temp_crash_log, client):
    """Test that stack and context are optional."""
    response = client.post(
        "/diagnostics/crash",
        json={"source": "web", "message": "Minimal error"},
    )
    assert response.status_code == 200
    
    lines = temp_crash_log.read_text(encoding="utf-8").strip().split("\n")
    entry = json.loads(lines[0])
    assert entry["stack"] is None
    assert entry["context"] is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

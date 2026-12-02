"""The historical DEV repair only rewrites published articles, and only on request."""

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/blog/devto-strip-jsonld-repair.py"
spec = importlib.util.spec_from_file_location("devto_repair", SCRIPT)
repair = importlib.util.module_from_spec(spec)
spec.loader.exec_module(repair)


@pytest.mark.parametrize("apply", [False, True])
def test_only_public_articles_are_candidates(monkeypatch, capsys, apply):
    article = {
        "id": 1,
        "body_markdown": "Hello\n<script>structured data</script>\nEnd",
        "published_at": "2026-11-30T11:30:17Z",
        "url": "https://dev.to/author/public-123",
    }
    batch = [
        {**article, "id": 2, "published_at": None},
        {**article, "id": 3, "published": False},
        {**article, "id": 4, "url": article["url"] + "?preview=private"},
        article,
    ]
    writes = []

    def fake_request(method, path, key, payload=None):
        if method == "GET":
            assert path == "/articles/me/published?page=1&per_page=100"
            return batch
        writes.append((method, path, payload))
        return {}

    monkeypatch.setattr(repair, "request", fake_request)
    monkeypatch.setattr(repair.time, "sleep", lambda s: None)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT)] + (["--apply"] if apply else []))
    monkeypatch.setenv("DEVTO_API_KEY", "fake")
    assert repair.main() == 0
    log = capsys.readouterr().out
    assert "1 of 1 affected" in log
    assert "preview" not in log
    assert writes == (
        [("PUT", "/articles/1", {"article": {"body_markdown": "Hello\nEnd"}})] if apply else []
    )

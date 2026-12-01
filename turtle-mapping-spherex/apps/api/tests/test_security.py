import pytest
import redis
from fastapi import HTTPException
from starlette.requests import Request

from app.security import rate_limit


def _request():
    return Request({"type": "http", "client": ("127.0.0.1", 8000)})


def _redis_unavailable(monkeypatch):
    def fail(cls, *args, **kwargs):
        raise redis.ConnectionError("test Redis outage")

    monkeypatch.setattr(redis.Redis, "from_url", classmethod(fail))


def test_required_rate_limiter_fails_closed_when_redis_is_unavailable(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://unavailable.invalid/0")
    monkeypatch.setenv("RATE_LIMIT_FAIL_CLOSED", "true")
    _redis_unavailable(monkeypatch)

    with pytest.raises(HTTPException) as error:
        rate_limit(_request(), "security-test-closed", 2)

    assert error.value.status_code == 503


def test_development_rate_limiter_keeps_local_fallback(monkeypatch):
    monkeypatch.setenv("REDIS_URL", "redis://unavailable.invalid/0")
    monkeypatch.setenv("RATE_LIMIT_FAIL_CLOSED", "false")
    _redis_unavailable(monkeypatch)

    rate_limit(_request(), "security-test-local-fallback", 2)

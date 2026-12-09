from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.security import SecurityMiddleware


def make(per_minute: int = 3) -> TestClient:
    app = FastAPI()
    app.add_middleware(SecurityMiddleware, per_minute=per_minute)

    @app.get("/x")
    def x() -> dict:
        return {"ok": 1}

    @app.get("/boom")
    def boom() -> dict:
        raise RuntimeError("secret stack detail")

    return TestClient(app, raise_server_exceptions=False)


def test_rate_limit_returns_429() -> None:
    c = make(3)
    codes = [c.get("/x").status_code for _ in range(5)]
    assert codes[:3] == [200, 200, 200] and codes[3] == 429


def test_errors_are_masked() -> None:
    r = make().get("/boom")
    assert r.status_code == 500 and "secret" not in r.text


def test_body_cap() -> None:
    r = make().post("/x", content=b"a" * 10, headers={"content-length": "2000000"})
    assert r.status_code == 413

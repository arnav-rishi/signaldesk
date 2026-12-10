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


def test_only_the_docs_pages_get_the_looser_csp_so_swagger_can_load() -> None:
    from fastapi import FastAPI as _F

    app = _F()
    app.add_middleware(SecurityMiddleware, per_minute=100)

    @app.get("/data")
    def data() -> dict:
        return {"ok": 1}

    c = TestClient(app)
    docs = c.get("/docs").headers["content-security-policy"]
    assert "https://cdn.jsdelivr.net" in docs and "script-src" in docs and "frame-ancestors 'none'" in docs
    assert c.get("/redoc").headers["content-security-policy"] == docs
    strict = c.get("/data").headers["content-security-policy"]
    assert strict == "default-src 'none'; frame-ancestors 'none'"  # real API endpoints stay locked down

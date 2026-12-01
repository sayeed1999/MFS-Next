import json
import logging
import os
import subprocess
import sys
from pathlib import Path

from fastapi.testclient import TestClient

from main import app


def _boom() -> None:
    raise RuntimeError("secret internal detail")


app.add_api_route("/test-boom", _boom, methods=["GET"])
client = TestClient(app, raise_server_exceptions=False)


def test_health_ok() -> None:
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_unknown_route_is_contract_404() -> None:
    res = client.get("/nope")
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "NOT_FOUND"
    assert res.json()["error"]["details"] == []


def test_unexpected_exception_is_500_without_traceback() -> None:
    res = client.get("/test-boom")
    assert res.status_code == 500
    assert res.json()["error"]["code"] == "INTERNAL_ERROR"
    assert "secret internal detail" not in res.text
    assert "Traceback" not in res.text
    assert res.headers["X-Request-ID"]


def test_request_id_header_and_one_log_line(caplog) -> None:
    caplog.set_level(logging.INFO, logger="assistant.request")
    res = client.get("/health", headers={"X-Request-ID": "rid-1"})
    assert res.headers["X-Request-ID"] == "rid-1"
    assert client.get("/nope").headers["X-Request-ID"]
    lines = [r for r in caplog.records if r.name == "assistant.request"]
    first = lines[0].fields
    assert first["request_id"] == "rid-1"
    assert {"method", "path", "status", "duration_ms"} <= set(first)
    assert len(lines) == 2
    json.dumps(first)


def test_missing_mfs_url_exits_with_config_error(tmp_path: Path) -> None:
    env = {k: v for k, v in os.environ.items() if k != "MFS_MCP_URL"}
    root = Path(__file__).resolve().parents[1]
    proc = subprocess.run(
        [sys.executable, "-c", "import main"],
        check=False,
        cwd=tmp_path,
        env={**env, "PYTHONPATH": str(root)},
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode != 0
    assert "MFS_MCP_URL" in proc.stderr

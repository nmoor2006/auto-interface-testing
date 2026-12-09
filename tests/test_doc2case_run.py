"""doc2case 第三步（本地一条龙）测试。"""

from __future__ import annotations

import json

from doc2case.run import main, run_cases


class FakeResponse:
    """伪造 requests.Response：只需 status_code / json() / text。"""

    def __init__(self, payload=None, text="", status_code=200):
        self._payload = payload or {}
        self.text = text
        self.status_code = status_code

    def json(self):
        return self._payload


def write_case(path, content):
    path.write_text(content, encoding="utf-8")


def test_run_cases_passed_and_failed(tmp_path, monkeypatch):
    write_case(
        tmp_path / "ok.yaml",
        "name: 正常\nsteps:\n- request:\n    method: GET\n    url: https://x/ok\n- response:\n    status_code: 200\n",
    )
    write_case(
        tmp_path / "bad.yaml",
        "name: 失败\nsteps:\n- request:\n    method: GET\n    url: https://x/bad\n- response:\n    status_code: 500\n",
    )
    monkeypatch.setattr("core.runner.send_request", lambda *a, **k: FakeResponse())

    results = run_cases(tmp_path, timeout=1)

    by_case = {r["case"]: r for r in results}
    assert by_case["ok.yaml"]["status"] == "passed"
    assert by_case["bad.yaml"]["status"] == "failed"
    assert by_case["bad.yaml"]["error"].startswith("AssertionError")


def test_run_cases_network_error_recorded(tmp_path, monkeypatch):
    write_case(
        tmp_path / "boom.yaml",
        "name: 异常\nsteps:\n- request:\n    method: GET\n    url: https://x/boom\n",
    )

    def boom(*args, **kwargs):
        raise ConnectionError("connection refused")

    monkeypatch.setattr("core.runner.send_request", boom)

    results = run_cases(tmp_path, timeout=1)

    assert results[0]["status"] == "error"
    assert "ConnectionError" in results[0]["error"]


def test_main_end_to_end(tmp_path, monkeypatch):
    doc = {
        "openapi": "3.0.3",
        "servers": [{"url": "https://api.example.com"}],
        "paths": {
            "/ping": {
                "get": {
                    "operationId": "ping",
                    "summary": "Ping",
                    "responses": {"200": {"description": "ok"}},
                }
            }
        },
    }
    doc_file = tmp_path / "doc.json"
    doc_file.write_text(json.dumps(doc), encoding="utf-8")
    summary = tmp_path / "summary.json"
    monkeypatch.setattr("core.runner.send_request", lambda *a, **k: FakeResponse())

    code = main([str(doc_file), "--out-dir", str(tmp_path / "cases"), "--summary", str(summary), "--keep"])

    assert code == 0
    results = json.loads(summary.read_text(encoding="utf-8"))
    assert results[0]["case"] == "ping.yaml"
    assert results[0]["status"] == "passed"
    assert (tmp_path / "cases" / "ping.yaml").exists()


def test_main_returns_nonzero_when_case_fails(tmp_path, monkeypatch):
    doc = {
        "openapi": "3.0.3",
        "servers": [{"url": "https://api.example.com"}],
        "paths": {
            "/ping": {
                "get": {
                    "operationId": "ping",
                    "responses": {"200": {"description": "ok"}},
                }
            }
        },
    }
    doc_file = tmp_path / "doc.json"
    doc_file.write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setattr("core.runner.send_request", lambda *a, **k: FakeResponse(status_code=500))

    code = main([str(doc_file), "--out-dir", str(tmp_path / "cases"), "--keep"])

    assert code == 1

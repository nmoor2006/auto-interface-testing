"""doc2case.generator 的单元测试（纯本地，不联网）。"""

import json

import yaml

from doc2case.auth import AuthConfig
from doc2case.generate import main
from doc2case.generator import build_request, build_response, default_value, generate_case, generate_cases


def make_interface(**overrides):
    interface = {
        "method": "GET",
        "path": "/pets",
        "operationId": "listPets",
        "summary": "列出宠物",
        "server_url": "",
        "parameters": [],
        "request_body": None,
        "responses": {
            "200": {
                "description": "成功",
                "content": [
                    {
                        "media_type": "application/json",
                        "schema": {
                            "type": "object",
                            "properties": {"id": {"type": "integer"}, "name": {"type": "string"}},
                            "required": ["id"],
                        },
                    }
                ],
            }
        },
    }
    interface.update(overrides)
    return interface


def test_default_value_prefers_example():
    assert default_value({"type": "string", "example": "abc"}) == "abc"


def test_default_value_enum_first():
    assert default_value({"type": "string", "enum": ["a", "b"]}) == "a"


def test_default_value_by_type():
    assert default_value({"type": "integer"}) == 1
    assert default_value({"type": "string"}) == "test"
    assert default_value({"type": "boolean"}) is True
    assert default_value({"type": "array", "items": {"type": "integer"}}) == [1]


def test_build_object_nested():
    schema = {"type": "object", "properties": {"profile": {"type": "object", "properties": {"age": {"type": "integer"}}}}}
    assert default_value(schema) == {"profile": {"age": 1}}


def test_build_request_replaces_path_parameter():
    interface = make_interface(
        path="/pets/{petId}",
        parameters=[{"name": "petId", "in": "path", "required": True, "type": "string", "example": None}],
    )
    request = build_request(interface)
    assert request is not None
    assert request["url"] == "/pets/1"


def test_build_request_query_required_and_optional_with_example():
    interface = make_interface(
        parameters=[
            {"name": "limit", "in": "query", "required": True, "type": "integer", "example": None},
            {"name": "status", "in": "query", "required": False, "type": "string", "example": None},
            {"name": "page", "in": "query", "required": False, "type": "integer", "example": 2},
        ]
    )
    request = build_request(interface)
    assert request is not None
    assert request["params"] == {"limit": 1, "page": 2}


def test_build_request_joins_server_url():
    interface = make_interface(server_url="https://api.example.com")
    request = build_request(interface)
    assert request is not None
    assert request["url"] == "https://api.example.com/pets"


def test_build_request_uses_enum_first():
    interface = make_interface(
        parameters=[
            {
                "name": "status",
                "in": "query",
                "required": True,
                "type": "string",
                "enum": ["available", "pending"],
                "example": None,
            }
        ]
    )
    request = build_request(interface)
    assert request is not None
    assert request["params"] == {"status": "available"}


def test_build_request_relative_server_with_base_url():
    interface = make_interface(server_url="/api/v3")
    request = build_request(interface, base_url="https://petstore3.swagger.io")
    assert request is not None
    assert request["url"] == "https://petstore3.swagger.io/api/v3/pets"


def test_build_request_relative_server_without_base_url_keeps_path():
    interface = make_interface(server_url="/api/v3")
    request = build_request(interface)
    assert request is not None
    assert request["url"] == "/pets"


def test_build_response_status_only():
    assert build_response(make_interface(), "status") == {"status_code": 200}


def test_build_response_fields_uses_required():
    response = build_response(make_interface(), "fields")
    assert response == {"status_code": 200, "json": {"id": 1}}


def test_build_response_array_skips_json():
    interface = make_interface(
        responses={
            "200": {
                "description": "ok",
                "content": [
                    {"media_type": "application/json", "schema": {"type": "array", "items": {"type": "object"}}}
                ],
            }
        }
    )
    assert build_response(interface, "fields") == {"status_code": 200}


def test_generate_case_includes_request_body():
    interface = make_interface(
        method="POST",
        request_body={
            "required": True,
            "content": [{"media_type": "application/json", "schema": {"type": "object", "properties": {"name": {"type": "string"}}}}],
        },
    )
    case, reason = generate_case(interface)
    assert reason == ""
    assert case is not None
    assert case["steps"][0]["request"]["json"] == {"name": "test"}


def test_generate_case_skips_multipart_body():
    interface = make_interface(
        request_body={"required": True, "content": [{"media_type": "multipart/form-data", "schema": {"type": "object"}}]}
    )
    case, reason = generate_case(interface)
    assert case is None
    assert "application/json" in reason


def test_generate_case_skips_head():
    case, reason = generate_case(make_interface(method="HEAD"))
    assert case is None
    assert reason


def test_generate_cases_filenames():
    cases, skipped = generate_cases(
        [
            make_interface(),
            make_interface(operationId=""),
            make_interface(path="/pets/{petId}", operationId="getPet"),
        ]
    )
    names = [item["filename"] for item in cases]
    assert names == ["listPets.yaml", "get-pets.yaml", "getPet.yaml"]


def test_cli_writes_yaml(tmp_path):
    source = tmp_path / "interfaces.json"
    source.write_text(json.dumps([make_interface()], ensure_ascii=False), encoding="utf-8")
    out_dir = tmp_path / "gen"

    assert main([str(source), "--out-dir", str(out_dir)]) == 0

    files = sorted(out_dir.glob("*.yaml"))
    assert len(files) == 1
    data = yaml.safe_load(files[0].read_text(encoding="utf-8"))
    assert data["name"] == "自动生成-列出宠物"
    assert data["steps"][0]["request"]["method"] == "GET"


def test_cli_does_not_overwrite_without_force(tmp_path):
    source = tmp_path / "interfaces.json"
    source.write_text(json.dumps([make_interface()], ensure_ascii=False), encoding="utf-8")
    out_dir = tmp_path / "gen"
    out_dir.mkdir()
    target = out_dir / "listPets.yaml"
    target.write_text("original", encoding="utf-8")

    assert main([str(source), "--out-dir", str(out_dir)]) == 0
    assert target.read_text(encoding="utf-8") == "original"

    assert main([str(source), "--out-dir", str(out_dir), "--force"]) == 0
    assert "自动生成" in target.read_text(encoding="utf-8")


def test_cli_dry_run_writes_nothing(tmp_path):
    source = tmp_path / "interfaces.json"
    source.write_text(json.dumps([make_interface()], ensure_ascii=False), encoding="utf-8")
    out_dir = tmp_path / "gen"

    assert main([str(source), "--out-dir", str(out_dir), "--dry-run"]) == 0
    assert not out_dir.exists()


BEARER = {"name": "bearerAuth", "type": "http", "in": "header", "header": "Authorization", "prefix": "Bearer "}


def test_secured_case_gets_login_setup_and_header():
    interface = make_interface(auth=[BEARER])
    config = AuthConfig(url="https://x/api/login", json={"u": "a"}, token_path="$.accessToken")

    case, reason = generate_case(interface, "status", None, config)

    assert reason == ""
    assert case["steps"][0]["request"]["headers"]["Authorization"] == "Bearer ${token}"
    assert case["setup"][0]["request"]["url"] == "https://x/api/login"
    assert case["setup"][2]["extract"]["token"]["expr"] == "$.accessToken"


def test_secured_case_without_config_adds_note_and_no_token():
    interface = make_interface(auth=[BEARER])

    case, _ = generate_case(interface, "status")

    assert "未提供 --login-url" in case["description"]
    assert "headers" not in case["steps"][0]["request"]
    assert "setup" not in case


def test_query_auth_injected():
    interface = make_interface(auth=[{"in": "query", "param": "api_key", "prefix": ""}])
    config = AuthConfig(url="https://x/login")

    case, _ = generate_case(interface, "status", None, config)

    assert case["steps"][0]["request"]["params"]["api_key"] == "${token}"


def test_public_interface_gets_no_setup_even_with_config():
    interface = make_interface()  # 未声明 security
    config = AuthConfig(url="https://x/login")

    case, _ = generate_case(interface, "status", None, config)

    assert "setup" not in case
    assert "headers" not in case["steps"][0]["request"]


def test_cli_accepts_login_options(tmp_path):
    source = tmp_path / "interfaces.json"
    source.write_text(json.dumps([make_interface(auth=[BEARER])], ensure_ascii=False), encoding="utf-8")
    out_dir = tmp_path / "gen"

    code = main(
        [
            str(source),
            "--out-dir",
            str(out_dir),
            "--assert-level",
            "status",
            "--login-url",
            "https://x/api/login",
            "--login-json",
            '{"u": "a"}',
            "--token-path",
            "$.accessToken",
        ]
    )

    assert code == 0
    data = yaml.safe_load((out_dir / "listPets.yaml").read_text(encoding="utf-8"))
    assert data["setup"][0]["request"]["url"] == "https://x/api/login"
    assert data["steps"][0]["request"]["headers"]["Authorization"] == "Bearer ${token}"

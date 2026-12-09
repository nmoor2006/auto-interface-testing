"""doc2case.openapi_parser 的单元测试（纯本地，不联网）。"""

import json

from doc2case.openapi_parser import _resolve_ref, load_openapi, parse_openapi

MINI = {
    "openapi": "3.0.3",
    "paths": {
        "/pets": {
            "get": {
                "summary": "列出宠物",
                "operationId": "listPets",
                "tags": ["pet"],
                "parameters": [
                    {"name": "limit", "in": "query", "schema": {"type": "integer", "example": 10}},
                ],
                "responses": {
                    "200": {
                        "description": "OK",
                        "content": {"application/json": {"schema": {"$ref": "#/components/schemas/Pet"}}},
                    }
                },
            },
            "post": {
                "summary": "创建宠物",
                "requestBody": {
                    "required": True,
                    "content": {"application/json": {"schema": {"$ref": "#/components/schemas/NewPet"}}},
                },
                "responses": {"201": {"description": "Created"}},
            },
        },
        "/pets/{petId}": {
            "parameters": [{"name": "petId", "in": "path", "required": True, "schema": {"type": "string"}}],
            "get": {"summary": "查询单个宠物"},
        },
    },
    "components": {
        "schemas": {
            "Pet": {"type": "object", "properties": {"id": {"type": "integer"}}},
            "NewPet": {"type": "object", "required": ["name"], "properties": {"name": {"type": "string"}}},
        }
    },
}


def test_parse_lists_all_operations():
    interfaces = parse_openapi(MINI)
    pairs = {(item["method"], item["path"]) for item in interfaces}
    assert ("GET", "/pets") in pairs
    assert ("POST", "/pets") in pairs
    assert ("GET", "/pets/{petId}") in pairs


def test_path_level_parameters_merged():
    interfaces = parse_openapi(MINI)
    get_pet = next(i for i in interfaces if i["method"] == "GET" and i["path"] == "/pets/{petId}")
    names = [p["name"] for p in get_pet["parameters"]]
    assert names == ["petId"]
    assert get_pet["parameters"][0]["required"] is True


def test_request_body_ref_resolved():
    interfaces = parse_openapi(MINI)
    post = next(i for i in interfaces if i["method"] == "POST")
    body = post["request_body"]
    assert body is not None
    assert body["required"] is True
    schema = body["content"][0]["schema"]
    assert schema["properties"]["name"]["type"] == "string"


def test_response_ref_resolved():
    interfaces = parse_openapi(MINI)
    get = next(i for i in interfaces if i["method"] == "GET" and i["path"] == "/pets")
    schema = get["responses"]["200"]["content"][0]["schema"]
    assert schema["properties"]["id"]["type"] == "integer"


def test_resolve_ref_returns_component():
    doc = {"components": {"schemas": {"Pet": {"type": "object"}}}}
    assert _resolve_ref(doc, "#/components/schemas/Pet") == {"type": "object"}


def test_parameter_enum_captured():
    doc = {
        "openapi": "3.0.3",
        "paths": {
            "/pets": {
                "get": {
                    "parameters": [
                        {"name": "status", "in": "query", "schema": {"type": "string", "enum": ["available", "pending"]}}
                    ],
                    "responses": {"200": {"description": "ok"}},
                }
            }
        },
    }
    interfaces = parse_openapi(doc)
    assert interfaces[0]["parameters"][0]["enum"] == ["available", "pending"]


def test_load_json_and_yaml(tmp_path):
    json_path = tmp_path / "a.json"
    json_path.write_text(json.dumps(MINI), encoding="utf-8")
    assert load_openapi(json_path)["openapi"] == "3.0.3"

    yaml_path = tmp_path / "b.yaml"
    yaml_path.write_text("openapi: 3.0.3\npaths: {}\n", encoding="utf-8")
    assert load_openapi(yaml_path)["openapi"] == "3.0.3"


def test_server_url_extracted():
    doc = {
        "openapi": "3.0.3",
        "servers": [{"url": "https://api.example.com/v1/"}],
        "paths": {"/pets": {"get": {"responses": {"200": {"description": "ok"}}}}},
    }
    interfaces = parse_openapi(doc)
    assert interfaces[0]["server_url"] == "https://api.example.com/v1"


SECURED_DOC = {
    "openapi": "3.0.3",
    "components": {
        "securitySchemes": {
            "bearerAuth": {"type": "http", "scheme": "bearer"},
            "apiKeyAuth": {"type": "apiKey", "in": "header", "name": "X-API-Key"},
            "queryKey": {"type": "apiKey", "in": "query", "name": "api_key"},
            "cookieAuth": {"type": "apiKey", "in": "cookie", "name": "session"},
        }
    },
    "security": [{"bearerAuth": []}],
    "paths": {
        "/me": {"get": {"responses": {"200": {"description": "ok"}}}},
        "/open": {"get": {"security": [], "responses": {"200": {"description": "ok"}}}},
        "/keyed": {"get": {"security": [{"apiKeyAuth": []}], "responses": {"200": {"description": "ok"}}}},
        "/query": {"get": {"security": [{"queryKey": []}], "responses": {"200": {"description": "ok"}}}},
        "/cookie": {"get": {"security": [{"cookieAuth": []}], "responses": {"200": {"description": "ok"}}}},
    },
}


def _by_path(doc, path):
    return {item["path"]: item for item in parse_openapi(doc)}[path]


def test_security_inherited_from_root():
    auth = _by_path(SECURED_DOC, "/me")["auth"]
    assert auth == [{"name": "bearerAuth", "type": "http", "in": "header", "header": "Authorization", "prefix": "Bearer "}]


def test_operation_security_empty_means_public():
    assert _by_path(SECURED_DOC, "/open")["auth"] == []


def test_api_key_header_scheme():
    auth = _by_path(SECURED_DOC, "/keyed")["auth"]
    assert auth[0]["in"] == "header"
    assert auth[0]["header"] == "X-API-Key"
    assert auth[0]["prefix"] == ""


def test_api_key_query_scheme():
    auth = _by_path(SECURED_DOC, "/query")["auth"]
    assert auth[0]["in"] == "query"
    assert auth[0]["param"] == "api_key"


def test_unsupported_scheme_ignored():
    assert _by_path(SECURED_DOC, "/cookie")["auth"] == []


def test_no_security_declared_means_empty():
    doc = {"openapi": "3.0.3", "paths": {"/ping": {"get": {"responses": {"200": {"description": "ok"}}}}}}
    assert parse_openapi(doc)[0]["auth"] == []

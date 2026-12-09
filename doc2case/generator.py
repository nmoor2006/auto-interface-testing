"""接口清单 → YAML 用例生成器（doc2case 第二步）。

输入：第一步 parse_openapi() 产出的接口清单（list[dict]）
输出：与 auto-interface-testing 框架兼容的 YAML 用例 dict（name / description / steps）
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from doc2case.auth import AuthConfig, apply_auth, build_login_setup

JSON_MEDIA_TYPE = "application/json"
DEFAULT_ASSERT_LEVEL = "fields"


def default_value(schema: dict[str, Any], depth: int = 0) -> Any:
    """按 JSON Schema 生成示例值：example > default > enum[0] > 按 type 的默认值。"""
    if "example" in schema:
        return schema["example"]
    if "default" in schema:
        return schema["default"]
    if schema.get("enum"):
        return schema["enum"][0]

    schema_type = schema.get("type", "object")
    if schema_type == "object":
        return _build_object(schema, depth + 1)
    if schema_type == "array":
        items = schema.get("items") or {}
        return [default_value(items, depth + 1)] if items else []
    if schema_type == "integer":
        return 1
    if schema_type == "number":
        return 1
    if schema_type == "boolean":
        return True
    return "test"


def _build_object(schema: dict[str, Any], depth: int = 0) -> dict[str, Any]:
    """按 properties 生成对象；depth 防止递归 schema 无限展开。"""
    if depth > 6:
        return {}
    properties = schema.get("properties") or {}
    return {name: default_value(prop, depth + 1) for name, prop in properties.items()}


def _json_schema(contents: list[dict[str, Any]] | None) -> dict[str, Any] | None:
    """从 content 列表里取第一个 application/json 的 schema。"""
    for item in contents or []:
        if item.get("media_type") == JSON_MEDIA_TYPE:
            return item.get("schema") or {}
    return None


def _success_status(responses: dict[str, Any] | None) -> str | None:
    """取第一个 2xx 状态码。"""
    for status in sorted((responses or {}).keys()):
        if str(status).startswith("2"):
            return str(status)
    return None


def build_request(interface: dict[str, Any], base_url: str | None = None) -> dict[str, Any] | None:
    """构造 request 步骤；返回 None 表示无法生成（如 OPTIONS/HEAD）。

    URL 规则：
    - server_url 是绝对地址（http 开头）→ 直接拼接；
    - server_url 是相对地址（如 /api/v3）且给了 base_url → base_url + server_url + path；
    - 否则只写 path，交给框架的 base_url 拼接。
    """
    method = str(interface.get("method", "GET")).upper()
    if method in ("OPTIONS", "HEAD"):
        return None

    path_values: dict[str, Any] = {}
    query: dict[str, Any] = {}
    headers: dict[str, Any] = {}
    for param in interface.get("parameters") or []:
        name = param.get("name")
        where = param.get("in")
        if not name or not where:
            continue
        if param.get("example") is not None:
            value = param["example"]
        elif param.get("enum"):
            value = param["enum"][0]
        elif where == "path":
            value = 1
        else:
            value = default_value({"type": param.get("type", "string")})

        if where == "path":
            path_values[name] = value
        elif where == "query":
            if param.get("required") or param.get("example") is not None:
                query[name] = value
        elif where == "header":
            if param.get("required") or param.get("example") is not None:
                headers[name] = value

    path = str(interface.get("path", ""))
    path = re.sub(r"\{([^}]+)\}", lambda m: str(path_values.get(m.group(1), 1)), path)
    server_url = str(interface.get("server_url") or "").rstrip("/")
    if server_url.startswith("http"):
        url = f"{server_url}{path}"
    elif base_url:
        url = f"{base_url.rstrip('/')}{server_url}{path}"
    else:
        url = path

    request: dict[str, Any] = {"method": method, "url": url}
    if query:
        request["params"] = query
    if headers:
        request["headers"] = headers

    body = interface.get("request_body")
    if body:
        schema = _json_schema(body.get("content"))
        if schema is not None:
            payload = default_value(schema)
            if payload not in ({}, []):
                request["json"] = payload
    return request


def build_response(interface: dict[str, Any], assert_level: str = DEFAULT_ASSERT_LEVEL) -> dict[str, Any] | None:
    """构造 response 步骤；返回 None 表示没有 2xx 响应。

    - assert_level=status：只断言状态码；
    - assert_level=fields：状态码 + 响应 schema 的 required 字段（没有 required 时取前 3 个）。
    """
    responses = interface.get("responses") or {}
    status = _success_status(responses)
    if status is None:
        return None

    expected: dict[str, Any] = {"status_code": int(status)}
    if assert_level == "fields":
        schema = _json_schema((responses.get(status) or {}).get("content"))
        if schema is not None and schema.get("type", "object") == "object":
            properties = schema.get("properties") or {}
            names = schema.get("required") or list(properties)[:3]
            if names:
                expected["json"] = {name: default_value(properties[name]) for name in names if name in properties}
    return expected


def generate_case(
    interface: dict[str, Any],
    assert_level: str = DEFAULT_ASSERT_LEVEL,
    base_url: str | None = None,
    auth_config: AuthConfig | None = None,
) -> tuple[dict[str, Any] | None, str]:
    """生成单条用例；返回 (case, "") 或 (None, 跳过原因)。"""
    method = str(interface.get("method", "")).upper()
    if method in ("OPTIONS", "HEAD"):
        return None, f"跳过 {method} 方法（没有业务响应体）"

    body = interface.get("request_body")
    if body:
        contents = body.get("content") or []
        if not any(item.get("media_type") == JSON_MEDIA_TYPE for item in contents):
            return None, "跳过：请求体不是 application/json"

    request = build_request(interface, base_url)
    if request is None:
        return None, "跳过：无法构造请求"

    auth = interface.get("auth") or []
    secured = bool(auth_config) and bool(auth)
    if secured:
        apply_auth(request, auth)

    response = build_response(interface, assert_level)
    if response is None:
        return None, "跳过：没有 2xx 响应"

    summary = str(interface.get("summary") or f"{method} {interface.get('path', '')}")
    operation_id = interface.get("operationId") or ""
    description = f"来源 OpenAPI：{method} {interface.get('path', '')}"
    if operation_id:
        description += f"（operationId={operation_id}）"
    if auth and not secured:
        description += "；需要鉴权（未提供 --login-url，用例未携带 token）"

    case: dict[str, Any] = {
        "name": f"自动生成-{summary}",
        "description": description,
        "steps": [{"request": request}, {"response": response}],
    }
    if secured:
        case["setup"] = build_login_setup(auth_config)
    return case, ""


def _filename(interface: dict[str, Any], used: set[str]) -> str:
    """生成文件名：operationId 优先，其次 method-path；重名自动加序号。"""
    operation_id = str(interface.get("operationId") or "")
    if operation_id:
        base = operation_id
    else:
        method = str(interface.get("method", "case")).lower()
        path = str(interface.get("path", "")).strip("/").replace("/", "-").replace("{", "").replace("}", "")
        base = f"{method}-{path}" if path else method

    base = re.sub(r"[^A-Za-z0-9_-]+", "-", base).strip("-") or "case"
    filename = f"{base}.yaml"
    index = 2
    while filename in used:
        filename = f"{base}-{index}.yaml"
        index += 1
    used.add(filename)
    return filename


def generate_cases(
    interfaces: list[dict[str, Any]], options: dict[str, Any] | None = None
) -> tuple[list[dict[str, Any]], list[tuple[str, str]]]:
    """批量生成：返回 (用例列表 [{filename, case}], 跳过列表 [(source, reason)])。"""
    assert_level = (options or {}).get("assert_level", DEFAULT_ASSERT_LEVEL)
    base_url = (options or {}).get("base_url")
    auth_config = (options or {}).get("auth")
    cases: list[dict[str, Any]] = []
    skipped: list[tuple[str, str]] = []
    used: set[str] = set()
    for interface in interfaces:
        source = f"{interface.get('method')} {interface.get('path')}"
        case, reason = generate_case(interface, assert_level, base_url, auth_config)
        if case is None:
            skipped.append((source, reason))
            continue
        cases.append({"filename": _filename(interface, used), "case": case})
    return cases, skipped


def write_cases(
    cases: list[dict[str, Any]],
    out_dir: Path,
    force: bool = False,
    dry_run: bool = False,
) -> tuple[list[Path], list[Path]]:
    """把生成结果写到目录；返回 (已写入路径, 跳过路径)。dry_run 时只返回预览路径、不落盘。"""
    if not dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    skipped: list[Path] = []
    for item in cases:
        target = out_dir / item["filename"]
        if target.exists() and not force:
            skipped.append(target)
            continue
        if not dry_run:
            target.write_text(yaml.safe_dump(item["case"], allow_unicode=True, sort_keys=False), encoding="utf-8")
        written.append(target)
    return written, skipped

"""OpenAPI 3.0 文档解析：把接口文档解析成统一的「接口清单」。

第一步只做解析（文档 → 接口清单），不生成用例、不执行请求。
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

# OpenAPI 3.0 支持的 HTTP 方法，按常见遍历顺序排列
HTTP_METHODS = ("get", "post", "put", "patch", "delete", "head", "options")


def load_openapi(path: str | Path) -> dict[str, Any]:
    """读取 OpenAPI 文档；JSON / YAML 自动识别。"""
    text = Path(path).read_text(encoding="utf-8")
    try:
        doc = json.loads(text)
    except json.JSONDecodeError:
        doc = yaml.safe_load(text)
    if not isinstance(doc, dict):
        raise ValueError(f"OpenAPI 文档格式不正确：{path}")
    return doc


def _resolve_ref(doc: dict[str, Any], ref: str) -> Any:
    """解析本地 $ref（形如 #/components/schemas/Pet）。"""
    if not ref.startswith("#/"):
        raise ValueError(f"暂不支持远程 $ref：{ref}")
    node: Any = doc
    for part in ref[2:].split("/"):
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node


def _resolve(obj: Any, doc: dict[str, Any]) -> Any:
    """递归解析对象中的本地 $ref。"""
    if isinstance(obj, dict):
        if "$ref" in obj:
            return _resolve(_resolve_ref(doc, obj["$ref"]), doc)
        return {k: _resolve(v, doc) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_resolve(item, doc) for item in obj]
    return obj


def _server_url(doc: dict[str, Any]) -> str:
    """取第一个 servers 的 url（作为生成用例时的 base_url）。"""
    servers = doc.get("servers") or []
    if isinstance(servers, list) and servers:
        url = servers[0].get("url", "")
        return str(url).rstrip("/") if url else ""
    return ""


def _extract_parameters(
    doc: dict[str, Any], path_item: dict[str, Any], operation: dict[str, Any]
) -> list[dict[str, Any]]:
    """合并 path 级与 operation 级的 parameters，并解析其中的 $ref。"""
    raw = list(path_item.get("parameters") or []) + list(operation.get("parameters") or [])
    result: list[dict[str, Any]] = []
    for param in raw:
        param = _resolve(param, doc)
        schema = _resolve(param.get("schema") or {}, doc)
        result.append(
            {
                "name": param.get("name"),
                "in": param.get("in"),
                "required": bool(param.get("required", False)),
                "type": schema.get("type", "string"),
                "enum": schema.get("enum") or [],
                "description": param.get("description", ""),
                "example": param.get("example", schema.get("example")),
            }
        )
    return result


def _extract_content(doc: dict[str, Any], content: dict[str, Any]) -> list[dict[str, Any]]:
    """把 content（媒体类型 → 媒体对象）拆成带 media_type 的列表。"""
    result: list[dict[str, Any]] = []
    for media_type, media in (content or {}).items():
        media = _resolve(media, doc)
        item: dict[str, Any] = {
            "media_type": media_type,
            "schema": _resolve(media.get("schema") or {}, doc),
        }
        if "example" in media:
            item["example"] = media["example"]
        elif "examples" in media:
            examples = _resolve(media["examples"], doc)
            item["example"] = next(iter(examples.values()), None)
        result.append(item)
    return result


def _extract_request_body(doc: dict[str, Any], operation: dict[str, Any]) -> dict[str, Any] | None:
    body = operation.get("requestBody")
    if not body:
        return None
    body = _resolve(body, doc)
    return {
        "required": bool(body.get("required", False)),
        "content": _extract_content(doc, body.get("content") or {}),
    }


def _extract_responses(doc: dict[str, Any], operation: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for status, response in (operation.get("responses") or {}).items():
        response = _resolve(response, doc)
        result[str(status)] = {
            "description": response.get("description", ""),
            "content": _extract_content(doc, response.get("content") or {}),
        }
    return result


def _security_schemes(doc: dict[str, Any]) -> dict[str, Any]:
    components = doc.get("components") or {}
    return components.get("securitySchemes") or {}


def _normalize_scheme(name: str, scheme: dict[str, Any]) -> dict[str, Any] | None:
    """把 securityScheme 归一化成「怎么携带 token」：header 或 query、前缀是什么。"""
    scheme_type = scheme.get("type")
    if scheme_type == "apiKey":
        where = scheme.get("in")
        if where == "header":
            return {"name": name, "type": "apiKey", "in": "header", "header": scheme.get("name", ""), "prefix": ""}
        if where == "query":
            return {"name": name, "type": "apiKey", "in": "query", "param": scheme.get("name", ""), "prefix": ""}
        return None
    if scheme_type == "http":
        if str(scheme.get("scheme", "")).lower() == "bearer":
            return {"name": name, "type": "http", "in": "header", "header": "Authorization", "prefix": "Bearer "}
        return {"name": name, "type": "http", "in": "header", "header": "Authorization", "prefix": ""}
    if scheme_type == "oauth2":
        return {"name": name, "type": "oauth2", "in": "header", "header": "Authorization", "prefix": "Bearer "}
    return None


def _extract_security(doc: dict[str, Any], operation: dict[str, Any]) -> list[dict[str, Any]]:
    """解析 security 声明：operation 级优先，其次文档级；空列表表示公开接口。"""
    requirements = operation.get("security", doc.get("security"))
    if requirements is None:
        return []
    schemes = _security_schemes(doc)
    specs: list[dict[str, Any]] = []
    for requirement in requirements:
        if not isinstance(requirement, dict):
            continue
        for scheme_name in requirement:
            scheme = _resolve(schemes.get(scheme_name) or {}, doc)
            spec = _normalize_scheme(str(scheme_name), scheme)
            if spec:
                specs.append(spec)
                break
    return specs


def parse_openapi(doc: dict[str, Any]) -> list[dict[str, Any]]:
    """把 OpenAPI 3.0 文档解析成接口清单。"""
    interfaces: list[dict[str, Any]] = []
    for path, path_item in (doc.get("paths") or {}).items():
        path_item = _resolve(path_item, doc)
        for method in HTTP_METHODS:
            operation = path_item.get(method)
            if not operation:
                continue
            interfaces.append(
                {
                    "method": method.upper(),
                    "path": path,
                    "server_url": _server_url(doc),
                    "operationId": operation.get("operationId", ""),
                    "summary": operation.get("summary", ""),
                    "description": operation.get("description", ""),
                    "tags": list(operation.get("tags") or []),
                    "deprecated": bool(operation.get("deprecated", False)),
                    "parameters": _extract_parameters(doc, path_item, operation),
                    "request_body": _extract_request_body(doc, operation),
                    "responses": _extract_responses(doc, operation),
                    "auth": _extract_security(doc, operation),
                }
            )
    return interfaces

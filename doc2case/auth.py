"""鉴权链路：识别接口的 security 声明，生成登录前置步骤，并把 token 注入请求。

OpenAPI 的 securitySchemes 只说明「token 怎么带」（header/query、前缀），
不说明「token 从哪来」；所以登录接口由使用者通过 AuthConfig 指定（CLI 的 --login-* 参数）。
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from typing import Any

TOKEN_VAR = "token"
TOKEN_PLACEHOLDER = "${" + TOKEN_VAR + "}"


@dataclass(frozen=True)
class AuthConfig:
    """登录配置：怎么拿 token（登录接口、请求体、从响应哪个字段取）。"""

    url: str
    method: str = "POST"
    params: dict[str, Any] | None = None
    json: dict[str, Any] | None = None
    headers: dict[str, str] | None = None
    token_path: str = "$.token"
    status_code: int = 200


def first_usable(auth: list[dict[str, Any]] | None) -> dict[str, Any] | None:
    """取第一个能自动携带的 scheme（header 或 query）。"""
    for spec in auth or []:
        if spec.get("in") in ("header", "query"):
            return spec
    return None


def apply_auth(request: dict[str, Any], auth: list[dict[str, Any]] | None) -> bool:
    """把 ${token} 注入请求；返回是否注入成功。"""
    spec = first_usable(auth)
    if spec is None:
        return False
    if spec["in"] == "header":
        headers = request.setdefault("headers", {})
        headers[spec["header"]] = f"{spec['prefix']}{TOKEN_PLACEHOLDER}"
    else:
        params = request.setdefault("params", {})
        params[spec["param"]] = TOKEN_PLACEHOLDER
    return True


def build_login_setup(config: AuthConfig | None) -> list[dict[str, Any]]:
    """生成登录前置步骤：登录 → 断言状态码 → 提取 token。"""
    if config is None:
        return []
    login: dict[str, Any] = {"method": config.method.upper(), "url": config.url}
    if config.params:
        login["params"] = dict(config.params)
    if config.json is not None:
        login["json"] = config.json
    if config.headers:
        login["headers"] = dict(config.headers)
    return [
        {"request": login},
        {"response": {"status_code": config.status_code}},
        {"extract": {TOKEN_VAR: {"type": "jsonpath", "expr": config.token_path}}},
    ]


def add_auth_arguments(parser: argparse.ArgumentParser) -> None:
    """generate / run 两个 CLI 共用的鉴权参数。"""
    parser.add_argument("--login-url", default=None, help="登录接口完整 URL；提供后为受保护接口生成登录前置步骤")
    parser.add_argument("--login-method", default="POST", help="登录请求方法（默认 POST）")
    parser.add_argument("--login-params", default=None, help="登录 URL 查询参数 JSON 字符串")
    parser.add_argument("--login-json", default=None, help="登录请求体 JSON 字符串")
    parser.add_argument("--login-headers", default=None, help="登录请求头 JSON 字符串")
    parser.add_argument("--login-status", type=int, default=200, help="登录成功期望状态码（默认 200）")
    parser.add_argument("--token-path", default="$.token", help="从登录响应提取 token 的 jsonpath（默认 $.token）")


def build_auth_config(args: argparse.Namespace) -> AuthConfig | None:
    """根据 --login-* 参数构造登录配置；没给 --login-url 则返回 None。"""
    if not args.login_url:
        return None
    return AuthConfig(
        url=args.login_url,
        method=args.login_method.upper(),
        params=json.loads(args.login_params) if args.login_params else None,
        json=json.loads(args.login_json) if args.login_json else None,
        headers=json.loads(args.login_headers) if args.login_headers else None,
        token_path=args.token_path,
        status_code=args.login_status,
    )

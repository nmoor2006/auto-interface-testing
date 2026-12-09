"""doc2case/auth.py 单测：token 注入与登录前置步骤生成。"""

from doc2case.auth import AuthConfig, apply_auth, build_login_setup, first_usable

HEADER_SPEC = {"in": "header", "header": "Authorization", "prefix": "Bearer "}
QUERY_SPEC = {"in": "query", "param": "api_key", "prefix": ""}


def test_first_usable_prefers_header_or_query():
    auth = [{"in": "cookie"}, {"in": "header", "header": "X-Key", "prefix": ""}]
    assert first_usable(auth)["header"] == "X-Key"


def test_first_usable_none_when_empty():
    assert first_usable([]) is None
    assert first_usable(None) is None


def test_apply_auth_header_with_prefix():
    request = {"method": "GET", "url": "/me"}
    assert apply_auth(request, [HEADER_SPEC]) is True
    assert request["headers"] == {"Authorization": "Bearer ${token}"}


def test_apply_auth_header_without_prefix():
    request = {}
    assert apply_auth(request, [{"in": "header", "header": "X-API-Key", "prefix": ""}]) is True
    assert request["headers"] == {"X-API-Key": "${token}"}


def test_apply_auth_query():
    request = {"method": "GET"}
    assert apply_auth(request, [QUERY_SPEC]) is True
    assert request["params"] == {"api_key": "${token}"}


def test_apply_auth_unsupported_returns_false():
    request = {}
    assert apply_auth(request, [{"in": "cookie"}]) is False
    assert request == {}


def test_build_login_setup_structure():
    config = AuthConfig(
        url="https://x/api/login",
        method="post",
        json={"u": "a"},
        token_path="$.accessToken",
        status_code=201,
    )
    setup = build_login_setup(config)

    assert setup[0]["request"]["method"] == "POST"
    assert setup[0]["request"]["url"] == "https://x/api/login"
    assert setup[0]["request"]["json"] == {"u": "a"}
    assert setup[1]["response"]["status_code"] == 201
    assert setup[2]["extract"]["token"] == {"type": "jsonpath", "expr": "$.accessToken"}


def test_build_login_setup_with_query_params():
    config = AuthConfig(url="https://x/api/login", method="GET", params={"u": "a"})
    setup = build_login_setup(config)
    assert setup[0]["request"]["params"] == {"u": "a"}
    assert setup[1]["response"]["status_code"] == 200


def test_build_login_setup_none_returns_empty():
    assert build_login_setup(None) == []

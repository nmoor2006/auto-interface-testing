"""电商领域客户端单测：离线运行，用伪造 Session 验证，不联网。"""

import pytest

from domains.ecommerce.client import EcommerceClient, EcommerceError


class FakeResp:
    def __init__(self, payload: dict):
        self._payload = payload
        self.status_code = 200

    def raise_for_status(self) -> None:
        return None

    def json(self) -> dict:
        return self._payload


class FakeSession:
    """伪造 Session：记录调用、返回预设响应，不真正联网。"""

    def __init__(self) -> None:
        self.calls: list[dict] = []
        self.closed = False
        self.response = FakeResp({"code": 0, "msg": "success", "data": {}})

    def request(self, method: str, url: str, **kwargs):
        self.calls.append({"method": method, "url": url, "kwargs": kwargs})
        return self.response

    def close(self) -> None:
        self.closed = True


@pytest.fixture
def session() -> FakeSession:
    return FakeSession()


@pytest.fixture
def client(session: FakeSession) -> EcommerceClient:
    return EcommerceClient("http://116.62.63.211", session=session)


def test_call_builds_url_and_service_param(client, session):
    client.categories()
    call = session.calls[0]
    assert call["url"] == "http://116.62.63.211/shop/api.php"
    assert call["kwargs"]["params"] == {"s": "goods/category"}


def test_login_posts_json_body(client, session):
    session.response = FakeResp({"code": 0, "msg": "登录成功", "data": {"body_html": ""}})
    client.login("beifan_1105", "beifan_1105")
    call = session.calls[0]
    assert call["method"] == "POST"
    assert call["kwargs"]["json"] == {"accounts": "beifan_1105", "pwd": "beifan_1105", "type": "username"}


def test_result_ok_and_data(client, session):
    session.response = FakeResp({"code": 0, "msg": "success", "data": {"category": [{"name": "数码办公"}]}})
    r = client.categories()
    assert r.ok is True
    assert r.data["category"][0]["name"] == "数码办公"


def test_business_error_raises(client, session):
    session.response = FakeResp({"code": -4, "msg": "密码错误", "data": ""})
    with pytest.raises(EcommerceError) as exc:
        client.login("beifan_1105", "wrong")
    assert exc.value.code == -4
    assert exc.value.service == "user/login"


def test_search_filters_none_params(client, session):
    client.search(keyword="手机")
    assert session.calls[0]["kwargs"]["params"] == {"s": "search/index", "wd": "手机"}


def test_close_closes_session(client, session):
    client.close()
    assert session.closed is True
